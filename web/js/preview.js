// preview.js — le sous-onglet « Aperçu » de l'onglet « IHM » : la page de la vue, jouée sans compiler.
//
// À droite, la vraie page de la vue, dans un cadre à la taille de sa fenêtre : celle que le programme servirait, avec le
// modèle et les textes tels qu'ils sont dans l'éditeur, enregistrés ou non. L'outil la sert à une autre adresse de la
// boucle locale (src/server.cpp, « L'aperçu d'une vue web ») : elle s'y charge comme dans la fenêtre du programme, et le
// navigateur la tient à l'écart de l'éditeur — ni sa page, ni son jeton, ni son API. Le cadre ne lui laisse ouvrir ni
// fenêtre ni boîte du navigateur, ni naviguer hors de lui. Cette adresse est un autre site que celui de l'éditeur
// (127.0.0.2 et les suivantes, une par aperçu) : le navigateur donne à la page un processus à elle, et un script qui y
// tourne sans fin ne fige qu'elle. On le voit ici à ce que son pont ne donne plus signe de vie, et le journal le dit.
//
// À gauche, le programme simulé (simulation.js), puisqu'il n'y en a pas de vrai : ses indicateurs se règlent ici, ou
// varient tout seuls ; ses commandes montrent ce que la page a réglé ; le journal dit ce que la page a demandé et ce
// qu'elle a à redire (une erreur de son script, un fichier qui ne se charge pas). Chaque variable y a l'élément d'une
// face-avant, à l'envers : un indicateur du programme est ici une commande.
//
// Ce que la page demande à son programme — /hello, /state, /set — arrive par le pont placé en tête de son filaire.js
// (previewbridge.js), en messages du cadre : on n'y répond qu'à ce cadre, à cette adresse, pour cet aperçu.

import { h, put } from './util.js';
import { ask } from './ask.js';
import { on, overridesFor, reportError } from './store.js';
import { api } from './api.js';
import { createElement, stylesFor, onPanel, shownText } from './elements.js';
import { toWire, fromWire, initialOf } from './sheet.js';
import { isEditable, isImage } from './types.js';
import { newProgram, answer } from './simulation.js';
import { sampleDisk } from './files.js';

const TICK_MS = 50;      // l'horloge du programme simulé : vingt tours par seconde
const LOG_MAX = 200;     // les lignes que garde le journal
const STALE_MS = 400;    // après un changement de la vue, le temps de le laisser finir avant de relancer
const SILENT_MS = 4000;  // le pont de la page donne signe de vie chaque seconde : sans rien pendant ce temps, elle ne répond plus
// Ce que le cadre laisse à la page : ses scripts, son adresse à elle (sans quoi ses modules ne se chargeraient pas), et ses
// formulaires — dans la fenêtre du programme, le script d'une page reçoit leur « submit », et la boîte des fichiers est l'un d'eux.
const SANDBOX = 'allow-scripts allow-same-origin allow-forms';

let ui = null;           // ce qui est construit une fois
let ctx = null;          // ce que l'onglet sait de la vue : { variables(page), fields(page), ranges(page), coded(page) }
let wanted = null;       // la page dont on veut l'aperçu ; rien : le sous-onglet n'est pas montré
let live = null;         // l'aperçu en cours : { page, key, origin, frame, program, timer, rows, made, size, … }
let asked = 0;           // le rang de la dernière demande : la réponse d'une plus ancienne est laissée
let pending = null;      // la relance qui attend que la vue ait fini de changer
let animating = true;    // « Les indicateurs varient » : réglé une fois pour toutes les vues

// Ce que le programme simulé tient la place de : un diagramme ; dans un projet textuel, le code.
const simulated = (page) => (ctx.coded(page) ? 'programme' : 'diagramme');

// Remplace ce qu'un nœud contient (put, lui, ajoute).
const fill = (node, ...children) => {
  node.replaceChildren();
  return put(node, ...children);
};

// ------------------------------------------------------------------------------------------------------------------
// Le journal
// ------------------------------------------------------------------------------------------------------------------

let lastSet = null;      // la dernière ligne d'un réglage : { id, line, count } — une glissière qu'on tire n'en écrit qu'une

function log(level, text, id = null) {
  if (!ui) return;
  if (id && lastSet && lastSet.id === id && lastSet.line === ui.log.lastElementChild) {
    lastSet.count++;
    lastSet.line.textContent = `${text}  (${lastSet.count} réglages)`;
  } else {
    const line = h('li', { class: level }, text);
    ui.log.append(line);
    lastSet = id ? { id, line, count: 1 } : null;
    while (ui.log.childElementCount > LOG_MAX) ui.log.firstElementChild.remove();
  }
  ui.log.scrollTop = ui.log.scrollHeight;
}

// Ce que vaut une variable, à lire dans le journal.
function valueText(row, wire) {
  try {
    const text = shownText(row.type, fromWire(row.type, wire, row.fields));
    if (text) return text.length > 80 ? text.slice(0, 80) + '…' : text;
  } catch { /* ce que la page a envoyé ne se lit pas comme une valeur de ce type : tel quel */ }
  const raw = JSON.stringify(wire);
  return raw.length > 80 ? raw.slice(0, 80) + '…' : raw;
}

// ------------------------------------------------------------------------------------------------------------------
// Le programme simulé, dans son panneau
// ------------------------------------------------------------------------------------------------------------------

// La ligne d'une variable : l'élément d'une face-avant, à l'envers — ce que le programme écrit se règle ici, ce que la
// page règle s'y lit.
function rowOf(now, v, known, fields) {
  const type = known?.type || v.type;
  const mine = !v.control;   // un indicateur du programme : c'est ici qu'on l'écrit
  if (!onPanel(type)) return { v, type, fields, handle: null, root: h('div', { class: 'vp-row' }, h('span', { class: 'vd-note' }, `${v.name} : ce type ne se montre pas ici.`)) };
  // Un booléen qu'on règle ici commute : un bouton s'armerait, et rien ne le lirait. Ce qui ne s'écrit pas dans un champ,
  // comme un tableau de clusters, se règle dans un tableur.
  const forms = stylesFor(type, mine, fields).map(([form]) => form);
  const style = mine && type === 'bool' ? 'switch' : mine && !isEditable(type) && forms.includes('table') ? 'table' : forms[0];
  const handle = createElement({ type, control: mine, style, props: known?.base ? { base: known.base } : {}, name: v.name }, {
    fields, compact: true,
    onInput: (message) => {
      if (!('value' in message) || live !== now) return;
      vary(now, v.id, false);
      now.program.write(v.id, toWire(type, message.value, fields));
    },
  });
  handle.set(fromWire(type, now.program.read(v.id), fields), false);
  const box = mine && v.varies ? h('input', {
    type: 'checkbox', dataset: { key: 'vp-vary', var: v.id }, onchange: (e) => vary(now, v.id, e.target.checked),
  }) : null;
  const root = h('div', { class: 'vp-row', dataset: { var: v.id, name: v.name, role: v.control ? 'control' : 'indicator' } }, handle.root,
    box ? h('label', { class: 'vp-vary', title: 'Le programme simulé fait varier cette valeur toute seule ; la régler ici l\'arrête' }, box, 'varie') : null);
  return { v, type, fields, handle, root, box };
}

// Fait varier une variable toute seule, ou cesse.
function vary(now, id, yes) {
  const row = now.rows.get(id);
  const varying = now.program.animate(id, yes);
  if (row?.box) row.box.checked = varying;
}

// La ligne d'une fenêtre de la vue, en plus de la sienne : le diagramme l'ouvre ou la ferme ; ici, un interrupteur.
function windowRow(now, w) {
  const handle = createElement({ type: 'bool', control: true, style: 'switch', props: {}, name: w.title }, {
    fields: () => [], compact: true,
    onInput: (message) => 'value' in message && live === now && now.program.write(w.id, message.value === true),
  });
  handle.set(w.shown, false);
  return { w, handle, root: h('div', { class: 'vp-row', dataset: { window: w.name } }, handle.root) };
}

function renderSide(now) {
  const rows = [...now.rows.values()];
  const section = (title, list, empty) => [h('div', { class: 'pal-sub' }, title), h('div', { class: 'vp-rows' }, list.length ? list.map((r) => r.root) : h('p', { class: 'vd-note' }, empty))];
  fill(ui.rows,
    section('Indicateurs : le programme les écrit', rows.filter((r) => !r.v.control), `La vue ${ctx.coded(now.page) ? 'n\'a' : 'ne lie'} aucun indicateur.`),
    section('Commandes : la page les règle', rows.filter((r) => r.v.control), `La vue ${ctx.coded(now.page) ? 'n\'a' : 'ne lie'} aucune commande.`),
    now.windows.size ? section('Fenêtres : ouvertes ou fermées', [...now.windows.values()], '') : null);
  ui.finish.disabled = false;
  ui.varying.checked = animating;
}

// ------------------------------------------------------------------------------------------------------------------
// La fenêtre de la page
// ------------------------------------------------------------------------------------------------------------------

function sizeWindow(now, w, hh) {
  now.shown = { w: Math.max(120, Math.round(w)), h: Math.max(80, Math.round(hh)) };
  ui.window.style.width = now.shown.w + 'px';
  ui.window.style.height = now.shown.h + 'px';
  const same = now.shown.w === now.size.w && now.shown.h === now.size.h;
  ui.tag.title = same ? 'La taille que la vue donne à sa fenêtre. Tirez le coin de la page pour en essayer une autre.' : '';
  fill(ui.tag, same ? `${now.size.w} × ${now.size.h}`
    : [`${now.shown.w} × ${now.shown.h}, pour essai ; la vue demande ${now.size.w} × ${now.size.h}. `,
      h('button', { type: 'button', class: 'mini', dataset: { key: 'vp-size' }, onclick: () => live === now && sizeWindow(now, now.size.w, now.size.h) }, 'Y revenir')]);
}

// Le coin de la fenêtre : on le tire pour voir la page à une autre taille. Le pointeur est gardé : au-dessus du cadre,
// c'est la page qui recevrait ses mouvements.
function dragCorner(e) {
  const now = live;
  if (!now || e.button !== 0) return;
  e.preventDefault();
  const from = { x: e.clientX, y: e.clientY, w: now.shown.w, h: now.shown.h };
  const grip = e.currentTarget;
  grip.setPointerCapture(e.pointerId);
  ui.window.classList.add('sizing');
  const move = (m) => live === now && sizeWindow(now, from.w + m.clientX - from.x, from.h + m.clientY - from.y);
  const end = () => {
    grip.removeEventListener('pointermove', move);
    ui.window.classList.remove('sizing');
  };
  grip.addEventListener('pointermove', move);
  grip.addEventListener('pointerup', end, { once: true });
  grip.addEventListener('pointercancel', end, { once: true });
}

// ------------------------------------------------------------------------------------------------------------------
// Lancer, arrêter, relancer
// ------------------------------------------------------------------------------------------------------------------

// Ce que l'aperçu montre : il n'est relancé que si cela change. Chaque fichier du dossier y compte par ce qu'il contient
// — le texte qu'on en a dans l'éditeur, enregistré ou non ; à défaut, sa taille —, et un texte qui n'est pas encore un
// fichier, dès qu'on y a écrit. Enregistrer ne change donc rien à ce qui est montré, et ne relance rien.
function madeOf(page) {
  const files = new Map(page.files.map((f) => [f.path, { size: f.size }]));
  for (const e of page.texts.values()) {
    const file = files.get(e.name);
    if (e.loaded && (file || e.text !== e.saved)) files.set(e.name, { size: file?.size, text: e.text, saved: e.text === e.saved });
  }
  return { files, rest: JSON.stringify([page.project, page.model, ctx.variables(page).map((v) => [v.id, v.name, v.type, v.role, v.default])]) };
}

// Montre-t-il la même chose ? Un texte que l'éditeur n'avait pas encore lu au lancement, et qu'il vient de lire sur le
// disque — la feuille de style, que le canevas demande en s'ouvrant —, n'est pas un changement : le fichier a la taille
// qu'il avait, et la page le montre déjà.
function sameMade(was, now) {
  return was.rest === now.rest && was.files.size === now.files.size && [...now.files].every(([name, b]) => {
    const a = was.files.get(name);
    if (!a) return false;
    if (a.text !== undefined && b.text !== undefined) return a.text === b.text;
    return a.size === b.size && a.saved !== false && b.saved !== false;
  });
}

function stop() {
  clearTimeout(pending);
  pending = null;
  asked++;
  // Le journal est celui de la page montrée : il part avec elle, sans attendre que la suivante soit prête.
  ui.log.replaceChildren();
  lastSet = null;
  if (!live) return;
  clearInterval(live.timer);
  live.program.dispose();
  live.frame.remove();
  live = null;
}

async function start(page) {
  stop();
  const rank = asked;
  const made = madeOf(page);
  fill(ui.note, 'Préparation de l\'aperçu…');
  ui.note.hidden = false;
  ui.note.classList.remove('error');
  ui.errors.hidden = true;
  ui.window.hidden = true;
  ui.tag.hidden = true;
  ui.finish.textContent = `Finir le ${simulated(page)}`;
  ui.finish.title = `Le programme simulé finit, comme un ${simulated(page)} arrivé au bout : la page le montre, ses commandes ne sont plus lues`;
  const texts = {};
  for (const e of page.texts.values()) if (e.loaded && e.text !== e.saved) texts[e.name] = e.text;
  let res;
  try {
    res = await api.viewPreview(page.project, overridesFor(page.project), page.model, texts);
  } catch (err) {
    if (rank !== asked) return;
    fill(ui.note, `L'aperçu ne se prépare pas : ${err.message}`);
    ui.note.classList.add('error');
    return;
  }
  if (rank !== asked || wanted !== page) return;

  const fields = ctx.fields(page);
  const known = new Map(ctx.variables(page).map((v) => [v.id, v]));
  const ranges = ctx.ranges(page);
  const screens = Array.isArray(res.vue.screens) ? res.vue.screens.length : 0;
  // Les variables qui disent l'onglet montré par des onglets, chacune avec le nombre de ses onglets (une vue dessinée :
  // une page écrite à la main dit ses onglets elle-même, et l'aperçu ne les connaît pas).
  const paged = new Map((Array.isArray(res.vue.items) ? res.vue.items : []).filter((it) => it && it.kind === 'tabs' && typeof it.var === 'string' && Array.isArray(it.pages))
    .map((it) => [it.var, it.pages.length]));
  const program = newProgram(res.vue, {
    initial: (v) => {
      const type = known.get(v.id)?.type || v.type;
      if (isImage(type)) return undefined;   // celle du programme simulé : une mire (simulation.js)
      try {
        return toWire(type, initialOf({ default: known.has(v.id) ? known.get(v.id).default : v.default }, type, fields), fields);
      } catch {
        return undefined;
      }
    },
    // La variable qui dit l'écran montré, si elle varie, parcourt les écrans : un rang, de 0 au dernier. Celle qui dit
    // l'onglet montré, ses onglets.
    range: (v) => (v.id === res.vue.screen && screens > 0 ? [0, screens - 1] : paged.get(v.id) > 0 ? [0, paged.get(v.id) - 1] : ranges.get(v.id)),
  });
  const frame = h('iframe', { class: 'vp-frame', title: 'Aperçu de la vue', dataset: { key: 'vp-frame' } });
  frame.setAttribute('sandbox', SANDBOX);
  const now = {
    page, key: String(res.key), origin: String(res.origin), frame, program, timer: 0, rows: new Map(), windows: new Map(), made,
    size: { w: res.vue.w > 0 ? res.vue.w : 640, h: res.vue.h > 0 ? res.vue.h : 480 }, shown: null,
    // Ce qu'on sait de la page : son pont a parlé, et elle n'est pas partie ; depuis combien de tours d'horloge il se
    // tait ; si le journal a dit qu'elle ne répond plus.
    linked: false, quiet: 0, silent: false,
  };
  live = now;
  for (const v of program.variables()) now.rows.set(v.id, rowOf(now, v, known.get(v.id), fields));
  for (const w of program.windows()) now.windows.set(w.id, windowRow(now, w));
  // Ce qui varie tout seul, d'office : les indicateurs, sauf ceux qui disent l'écran ou l'onglet montré — la fenêtre en
  // changerait sans cesse ; leur case « varie » reste là pour le voir faire.
  now.steady = new Set([typeof res.vue.screen === 'string' ? res.vue.screen : '', ...paged.keys()]);
  for (const v of program.variables()) if (!v.control && animating && !now.steady.has(v.id)) vary(now, v.id, true);
  program.listen((e) => {
    const row = e.id ? now.rows.get(e.id) : null;
    if (row?.handle) row.handle.set(fromWire(row.type, program.read(e.id), fields), false);
    const popup = e.id ? now.windows.get(e.id) : null;
    if (popup) popup.handle.set(program.read(e.id) === true, false);
    if (e.cause === 'page' && popup) {
      log('info', `Fenêtre « ${popup.w.title} » : ${program.read(e.id) === true ? 'ouverte' : 'fermée'}`);
    } else if (e.cause === 'page' && row) {
      if (e.release) log('info', `« ${row.v.name} » : relâché`);
      else if (e.held) log('info', `« ${row.v.name} » : tenu`);
      else if (e.latch) log('info', `« ${row.v.name} » : appuyé`);
      else log('info', `« ${row.v.name} » ← ${valueText(row, program.read(e.id))}`, e.id);
      // La commande d'arrêt de la vue passe à vrai : c'est ce qu'un diagramme attend pour finir, et le simulé finit.
      if (e.id === res.vue.stop && !e.release && program.read(e.id) === true && !program.done) {
        log('info', `« ${row.v.name} » est la commande d'arrêt de la vue : le diagramme simulé finit, comme celui qui la lit.`);
        program.finish(0);
      }
    } else if (e.cause === 'refused') {
      log('warn', `Réglage refusé${row ? ` de « ${row.v.name} »` : ''} : ${e.error}`);
    } else if (e.cause === 'hello') {
      log('info', 'La page s\'est présentée au programme.');
    } else if (e.cause === 'done') {
      log('info', `Le ${simulated(page)} simulé a fini : la page le sait, ses commandes ne sont plus lues.`
        + (res.vue.end === 'close' ? ' La fenêtre du programme se fermerait ici.' : ''));
      ui.finish.disabled = true;
    }
  });
  now.timer = setInterval(() => {
    program.tick();
    watch(now);
  }, TICK_MS);

  renderSide(now);
  const problems = [...(res.errors || [])];
  fill(ui.errors, problems.length ? [h('strong', {}, problems.length > 1 ? 'La vue a des erreurs : ' : 'La vue a une erreur : '), problems.join(' ')] : null);
  ui.errors.hidden = !problems.length;
  ui.note.hidden = true;
  ui.window.hidden = false;
  ui.tag.hidden = false;
  ui.window.prepend(frame);
  sizeWindow(now, now.size.w, now.size.h);
  frame.src = String(res.url);
}

// La page ne répond plus ? Son pont donne signe de vie chaque seconde. S'il se tait, c'est qu'un script de la page ne
// rend pas la main — une boucle sans fin, le plus souvent. Elle a son processus à elle : l'éditeur, lui, répond, et
// peut le dire. Le silence se compte en tours de l'horloge d'ici, non en secondes : quand c'est l'éditeur qui a été
// retenu, ou la machine endormie, les tours n'ont pas passé non plus, et rien n'est dit à tort. Fenêtre cachée, on ne
// compte pas : le navigateur y ralentit toutes les horloges. Une page sans filaire.js n'a pas de pont, et n'est pas
// surveillée.
function watch(now) {
  if (!now.linked || now.silent) return;
  if (document.visibilityState !== 'visible') now.quiet = 0;
  if (++now.quiet * TICK_MS < SILENT_MS) return;
  now.silent = true;
  log('warn', 'La page ne répond plus : un de ses scripts tourne peut-être sans fin. L\'éditeur n\'en souffre pas. Corrigez le script, puis revenez à l\'aperçu ; « Relancer » recharge la page telle qu\'elle est.');
}

// Le pont de la page vient de parler ; « gone » : elle s'en va d'elle-même, rechargée ou partie ailleurs.
function heard(now, what) {
  now.quiet = 0;
  now.linked = what !== 'gone';
  if (now.silent) {
    now.silent = false;
    log('info', 'La page répond de nouveau.');
  }
}

// Ce que la page demande du disque (files.js). Le programme simulé n'en a pas, et l'aperçu ne montre pas à une page celui de la
// machine : elle parcourt un disque d'exemple, dans la boîte de la page — celle de Windows ne s'ouvre que devant un programme.
const disk = sampleDisk();
const DISK = {
  places: () => disk.places(),
  files: ({ path = '', stamp = '' }) => disk.list(path, { stamp }),
  browse: () => ({ ok: false, none: true }),
};
const askedOf = (body) => {
  let asked = null;
  try {
    asked = JSON.parse(body);
  } catch { /* la demande n'est pas du JSON : elle ne dit rien */ }
  return asked && typeof asked === 'object' ? asked : {};
};
async function readDisk(now, what, body) {
  if (what === 'places') log('info', 'La page parcourt le disque : ici, un disque d\'exemple. Le programme montrera celui du poste.');
  return { status: 200, text: JSON.stringify(await DISK[what](askedOf(body))) };
}

// La page d'un cadre web (webframe.js) : l'outil la donne, d'une adresse à elle, comme le programme — un fichier de la vue, tel
// que l'aperçu le sert, ou du dossier du projet ; du HTML. Le reste du disque ne se montre pas à une page de l'aperçu.
async function openFrame(now, body) {
  const { frame, path, text, stamp } = askedOf(body);
  const wish = { frame: String(frame ?? ''), preview: now.key, ...(typeof text === 'string' ? { text } : { path: String(path ?? ''), stamp: String(stamp ?? '') }) };
  const res = await api.frame(now.page.project, wish).catch((err) => ({ ok: false, error: err.message }));
  return { status: 200, text: JSON.stringify(res) };
}

// Les messages du cadre : ce que la page demande à son programme, ce qu'elle a à redire. Rien n'y est cru sur parole : on
// ne répond qu'au cadre de l'aperçu en cours, à l'adresse d'où l'outil le sert, et pour la clé qu'il lui a donnée.
function onMessage(e) {
  const now = live;
  if (!now || e.source !== now.frame.contentWindow || e.origin !== now.origin) return;
  const m = e.data;
  if (!m || typeof m !== 'object' || m.filaire !== 'apercu' || m.key !== now.key || typeof m.what !== 'string') return;
  heard(now, m.what);
  if (m.what === 'alive' || m.what === 'gone') return;
  if (m.what === 'said') {
    log(m.level === 'warn' ? 'warn' : 'error', String(m.text ?? '').slice(0, 2000));
    return;
  }
  if (m.what === 'key') {
    // Ctrl+S, tapé pendant que la page a le clavier : elle ne commande rien à l'éditeur, qui dit comment faire.
    if (m.text === 'Ctrl+S') log('info', 'Ctrl+S : le clavier est à la page de l\'aperçu. Pour enregistrer la vue, cliquez d\'abord dans l\'éditeur, ou passez par son bouton « Enregistrer ».');
    return;
  }
  const id = Number(m.id) || 0;
  const body = String(m.body ?? '').slice(0, 4 << 20);
  (m.what in DISK ? readDisk(now, m.what, body) : m.what === 'frame' ? openFrame(now, body) : answer(now.program, m.what, String(m.query ?? '').slice(0, 2000), body)).then((res) => {
    if (!res || !id || live !== now) return;
    now.frame.contentWindow?.postMessage({ filaire: 'apercu', key: now.key, id, status: res.status, text: res.text }, now.origin);
  }).catch(reportError);
}

// La vue a changé pendant qu'on la regarde : l'aperçu repart, une fois le changement fini — s'il change ce qu'il montre.
function stale(page) {
  if (!wanted || wanted !== page) return;
  clearTimeout(pending);
  pending = setTimeout(() => {
    pending = null;
    if (wanted !== page) return;
    const made = madeOf(page);
    if (live && sameMade(live.made, made)) live.made = made;   // les textes lus depuis : le prochain changement s'y compare
    else start(page);
  }, STALE_MS);
}

// ------------------------------------------------------------------------------------------------------------------
// Pour l'onglet (designer.js)
// ------------------------------------------------------------------------------------------------------------------

// Ce qui est construit une fois. context : ce que l'onglet sait d'une vue — variables(page), fields(page), ranges(page) ; coded(page) :
// elle est celle d'un projet textuel.
export function buildPreview(context) {
  ctx = context;
  const button = (key, label, title, action) => h('button', { type: 'button', class: 'btn', dataset: { key }, title, onclick: action }, label);
  const finish = button('vp-finish', '', '', () => live?.program.finish(0));   // ce qu'il finit se dit quand on sait quelle vue c'est (start)
  const varying = h('input', {
    type: 'checkbox', dataset: { key: 'vp-vary-all' },
    onchange: (e) => {
      animating = e.target.checked;
      if (!live) return;
      for (const v of live.program.variables()) if (!v.control && !live.steady.has(v.id)) vary(live, v.id, animating);
    },
  });
  const rows = h('div', {});
  const logList = h('ol', { class: 'vp-log', dataset: { key: 'vp-log' }, 'aria-label': 'Ce que la page a demandé au programme, et ce qu\'elle a à redire' });
  // Le journal garde sa place au bas du volet, quel que soit le nombre des variables : c'est là que la page dit ce qui cloche.
  const side = h('div', { class: 'vp-side' },
    h('div', { class: 'vp-top' },
      h('div', { class: 'vp-head' },
        h('div', { class: 'vp-title' }, h('h2', {}, 'Programme simulé'),
          ask('La page est jouée sans compiler : il n\'y a pas de programme. Ses indicateurs se règlent ici ; ses commandes montrent ce que la page a réglé.', { label: 'Programme simulé' })),
        button('vp-restart', 'Relancer', 'Recharger la page de la vue, telle qu\'elle est dans l\'éditeur, devant un programme simulé neuf', () => wanted && start(wanted)),
        finish,
        h('label', { class: 'vp-vary', title: 'Chaque indicateur qui s\'y prête varie tout seul : un nombre oscille, un booléen bascule, un tableau de nombres ondule' }, varying, 'Les indicateurs varient')),
      rows),
    h('div', { class: 'vp-journal' },
      h('div', { class: 'pal-sub' }, 'Journal de la page'),
      logList));
  const note = h('p', { class: 'page-empty vp-note' });
  const errors = h('p', { class: 'vp-errors', dataset: { key: 'vp-errors' }, hidden: true });
  const grip = h('span', { class: 'face-zone-grip se vp-grip', title: 'Faire glisser pour essayer une autre taille de fenêtre ; celle de la vue se règle dans sa fiche' });
  grip.addEventListener('pointerdown', dragCorner);
  const win = h('div', { class: 'vp-window', hidden: true }, grip);
  const tag = h('div', { class: 'vp-tag', dataset: { key: 'vp-tag' }, hidden: true });
  const stage = h('div', { class: 'vp-stage' }, errors, note, win, tag);
  ui = { root: h('div', { class: 'vd-preview', hidden: true }, side, stage), rows, log: logList, note, errors, window: win, tag, finish, varying };
  window.addEventListener('message', onMessage);
  // Ce qui change ce que l'aperçu montre : le modèle, un texte de la vue, les variables du VI principal.
  on('view', (page) => stale(page));
  on('view-text', ({ page }) => stale(page));
  on('view-text-edited', ({ page }) => stale(page));
  on('analysis', (project) => wanted && wanted.project === project && stale(wanted));
  return ui.root;
}

// Le sous-onglet est montré pour cette vue : son aperçu est lancé s'il ne l'est pas déjà.
export function showPreview(page) {
  if (wanted === page) return;
  wanted = page;
  start(page);
}

// Il ne l'est plus : la page s'en va, le programme simulé s'arrête.
export function hidePreview() {
  if (!wanted) return;
  wanted = null;
  stop();
  ui.window.hidden = true;
  ui.tag.hidden = true;
}

// Relance l'aperçu montré (le menu « Exécution »). Faux s'il n'y en a pas.
export function restartPreview() {
  if (!wanted) return false;
  start(wanted);
  return true;
}
