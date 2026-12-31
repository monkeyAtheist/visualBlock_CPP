// simulation.js — le programme simulé de l'aperçu d'une vue web.
//
// Le sous-onglet « Aperçu » de l'onglet « Vue web » (preview.js) montre la vraie page de la vue, sans compiler le
// programme : ce module tient la place de celui-ci. Il garde la valeur de chaque variable liée, telle qu'elle voyage, et
// répond à la page comme le runtime (resources/panel_transport.cpp, resources/fl_panel.h) : le bonjour ; l'état — ce qui
// a changé depuis la version que la page connaît, les écritures tracées, la fin du diagramme — ; le réglage d'une
// commande, refusé comme le programme le refuserait, et le bouton armé qui revient à faux une fois lu.
//
// Le « diagramme » est ce que l'éditeur en fait : une valeur écrite dans le panneau de l'aperçu (write), ou une valeur
// qui varie toute seule (animate), pour voir la page vivre. Il n'a pas d'horloge à lui : qui s'en sert appelle tick()
// à intervalles réguliers, et c'est là que le diagramme simulé lit ses commandes, écrit ce qui varie, et rend leur état
// aux pages qui l'attendent.
//
// Les fenêtres de la vue, en plus de celle du programme, ont chacune leur emplacement, « #Reglages.shown », comme dans le
// programme (Popup, resources/fl_panel.h) : la page l'écrit en ouvrant ou en fermant, l'éditeur aussi (write), et refermer
// l'une referme celles qui en dépendent.
//
// Sans DOM ni réseau, et sans rien importer : tests/editeur.test.mjs l'essaie sous Node.

const TRAIL = 1024;        // les écritures gardées d'office pour une variable tracée (kTrail)
const TRAIL_MAX = 65536;   // au plus (kTrailMax)
const POLL_MS = 5000;      // l'attente d'un changement, au plus (kIhmPollMs)
const GAP_MS = 30;         // entre deux états rendus : trente par seconde au plus (kMinGapMs)
const LOOP_MS = 100;       // le tour du diagramme simulé : il lit ses commandes dix fois par seconde

const INTEGER = /^[iu](8|16|32|64)$/;
const isInteger = (v) => (typeof v === 'number' && Number.isInteger(v)) || (typeof v === 'string' && /^-?\d+$/.test(v));
const isNumber = (v) => typeof v === 'number' || v === 'NaN' || v === 'Infinity' || v === '-Infinity';
const round3 = (x) => Math.round(x * 1000) / 1000;

// La valeur d'une forme quand rien ne la donne : celle d'une variable sans valeur initiale.
export function zeroOf(shape) {
  if (shape === 'b') return false;
  if (shape === 'n' || shape === 'g') return 0;
  if (shape === 's') return '';
  if (shape === 'c') return [0, 0];
  if (shape === 'm') return [];
  if (shape === 'i') return { w: 320, h: 240, v: 1 };   // la mire de l'aperçu (previewbridge.js)
  if (!shape || typeof shape !== 'object') return null;
  if (shape.t) return [];
  if (shape.d) return {};
  if (Array.isArray(shape.e)) return shape.e.length ? shape.e[0][1] : 0;
  if (Array.isArray(shape.o)) return Object.fromEntries(shape.o.map(([id, , f]) => [id, zeroOf(f)]));
  return null;
}

// Pourquoi le programme refuserait cette valeur, telle qu'elle voyage, pour une variable de cette forme ; rien si elle
// convient. Les mots sont ceux du runtime (panel_get, fl_panel.h). type : celui de la variable, qui dit si un nombre doit
// être entier.
export function refusal(shape, v, type = '') {
  if (shape === 'b') return typeof v === 'boolean' ? '' : 'un booléen est attendu';
  if (shape === 'n') {
    if (INTEGER.test(type)) return isInteger(v) ? '' : 'un entier est attendu';
    return isNumber(v) ? '' : 'un nombre est attendu';
  }
  if (shape === 'g') return isInteger(v) ? '' : 'un entier est attendu';
  if (shape === 's') return typeof v === 'string' || (v && typeof v === 'object' && typeof v.hex === 'string') ? '' : 'un texte est attendu';
  if (shape === 'c') {
    if (Array.isArray(v) ? v.length === 2 && isNumber(v[0]) && isNumber(v[1]) : isNumber(v)) return '';
    return 'un complexe est attendu : [réel, imaginaire]';
  }
  if (shape === 'm') {
    if (!Array.isArray(v) || !v.every(Array.isArray)) return 'une matrice est attendue : ses rangées';
    if (v.some((row) => row.length !== v[0].length)) return 'une matrice est attendue : des rangées de même longueur';
    return v.flat().every(isNumber) ? '' : 'un nombre est attendu';
  }
  if (shape === 'i') return 'une image ne se règle pas depuis une page';
  if (shape === 'a') return 'un son ne se règle pas depuis une page';
  if (!shape || typeof shape !== 'object') return '';
  if (shape.t) {
    if (!Array.isArray(v)) return 'un tableau est attendu';
    return v.map((x) => refusal(shape.t, x)).find(Boolean) || '';
  }
  if (shape.d) {
    if (!v || typeof v !== 'object' || Array.isArray(v)) return 'un dictionnaire est attendu';
    return Object.values(v).map((x) => refusal(shape.d, x)).find(Boolean) || '';
  }
  if (Array.isArray(shape.e)) return isInteger(v) ? '' : 'un entier est attendu';
  if (Array.isArray(shape.o)) {
    if (!v || typeof v !== 'object' || Array.isArray(v)) return 'un cluster est attendu';
    for (const [id, , f] of shape.o) {
      const why = id in v ? refusal(f, v[id]) : '';
      if (why) return why;
    }
  }
  return '';
}

// Une valeur qui varie toute seule, pour voir la page vivre : ce que vaut une variable de cette forme à l'instant t, en
// secondes. k décale chaque variable des autres ; [lo, hi] : entre quoi va un nombre. Rien : cette forme ne varie pas
// (un texte, un cluster, une matrice, un dictionnaire gardent leur valeur).
export function wave(shape, type, t, k = 0, [lo, hi] = [0, 10]) {
  const phase = k * 0.9;
  if (shape === 'b') return Math.floor((t + phase) / 1.5) % 2 === 1;
  if (shape === 'n') {
    const x = lo + (hi - lo) * (0.5 + 0.5 * Math.sin((2 * Math.PI * t) / 6 + phase));
    return INTEGER.test(type) ? Math.round(x) : round3(x);
  }
  if (shape === 'g') return Math.floor(t);
  if (shape === 'c') return [round3(Math.cos(t + phase)), round3(Math.sin(t + phase))];
  if (!shape || typeof shape !== 'object') return undefined;
  if (Array.isArray(shape.e)) return shape.e.length ? shape.e[Math.floor((t + phase) / 2) % shape.e.length][1] : undefined;
  // Un tableau de nombres : une période et demie d'une sinusoïde qui avance, de quoi tracer un graphe.
  if (shape.t === 'n') return Array.from({ length: 64 }, (_, i) => round3(lo + (hi - lo) * (0.5 + 0.5 * Math.sin((3 * Math.PI * i) / 63 + 2 * t + phase))));
  // Un tableau de complexes : une figure qui tourne, pour un graphe XY.
  if (shape.t === 'c') {
    return Array.from({ length: 64 }, (_, i) => {
      const a = (2 * Math.PI * i) / 63;
      return [round3(Math.cos(a)), round3(Math.sin(2 * a + t + phase))];
    });
  }
  return undefined;
}

// Cette forme varie-t-elle toute seule ?
export const varies = (shape, type = '') => wave(shape, type, 0) !== undefined;

const failure = (why) => ({ ok: false, error: why });
// L'emplacement qui dit si une fenêtre est ouverte.
const shownOf = (name) => `#${name}.shown`;

function parsed(body) {
  try {
    const m = typeof body === 'string' ? JSON.parse(body) : body;
    return m && typeof m === 'object' && !Array.isArray(m) ? m : null;
  } catch {
    return null;
  }
}

// Ce qu'une écriture laisse dans une trace : un nombre ; vrai vaut 1.
const sampled = (wire) => (typeof wire === 'boolean' ? Number(wire) : typeof wire === 'number' ? wire : Number(wire));
const traceable = (shape) => shape === 'b' || shape === 'n' || shape === 'g';

// Le programme simulé d'une vue. vue : ce que la page sait d'elle (vue.json). o : { initial(v) — la valeur de départ d'une
// variable, telle qu'elle voyage ; rien : celle de sa forme —, range(v) — entre quoi varie un nombre : [bas, haut] ; ou
// 'clock', l'instant que montre une horloge : c'est l'heure qu'il est —, now() — l'heure, en millisecondes }.
export function newProgram(vue, o = {}) {
  const now = o.now || (() => Date.now());
  const started = now();
  const slots = new Map();
  const listeners = new Set();
  const waiting = [];          // les pages qui attendent leur état : { since, until, resolve }
  let version = 0;
  let done = false;
  let code = 0;
  let error = '';
  let closing = false;
  let stopped = false;
  let lastState = -Infinity;   // l'instant du dernier état rendu
  let lastLoop = started;      // celui du dernier tour du diagramme simulé

  for (const v of Array.isArray(vue?.variables) ? vue.variables : []) {
    if (!v || typeof v.id !== 'string' || slots.has(v.id)) continue;
    const initial = o.initial ? o.initial(v) : undefined;
    slots.set(v.id, {
      id: v.id, name: String(v.name ?? v.id), control: v.role === 'control', everyone: v.scope === 'global', type: String(v.type ?? ''), shape: v.shape,
      wire: initial === undefined ? zeroOf(v.shape) : initial, changed: ++version, latch: false, held: false, read: false,
      trail: null, capacity: 0, total: 0, animated: false, rank: slots.size, range: o.range ? o.range(v) : undefined,
    });
  }

  // Ses fenêtres. Le programme n'en dit rien à la page tant qu'elles n'ont pas été ouvertes, ou fermées, une fois.
  const popups = (Array.isArray(vue?.items) ? vue.items : []).filter((it) => it?.kind === 'popup' && typeof it.id === 'string' && !slots.has(shownOf(it.id)));
  for (const it of popups) {
    slots.set(shownOf(it.id), {
      id: shownOf(it.id), name: `Ouverte de la fenêtre « ${it.id} »`, window: it.id, title: String(it.text || it.id), control: true, everyone: false,
      type: 'bool', shape: 'b', wire: it.shown === true, changed: it.shown === true ? ++version : 0, latch: false, held: false, read: false,
      trail: null, capacity: 0, total: 0, animated: false, rank: slots.size,
      with: popups.filter((other) => other.parent === it.id).map((other) => shownOf(other.id)),
    });
  }

  const told = (event) => {
    for (const f of [...listeners]) f(event);
  };

  // Ce qui a changé depuis la version « since », comme la page le lit (collect, panel_transport.cpp).
  function collect(since) {
    const upto = version;
    const values = {};
    const trails = {};
    for (const slot of slots.values()) {
      if (slot.trail) {
        const from = slot.trail.findIndex((s) => s.version > since);
        const part = from < 0 ? [] : slot.trail.slice(from).filter((s) => s.version <= upto);
        if (part.length) trails[slot.id] = { at: slot.total - slot.trail.length + from, p: part.flatMap((s) => [s.t, Number.isFinite(s.v) ? s.v : null]) };
      }
      if (slot.changed > since) values[slot.id] = slot.wire;
    }
    const out = { version: upto, done, code, values };
    if (Object.keys(trails).length) out.trails = trails;
    if (error) out.error = error;
    if (closing) out.closing = true;
    return out;
  }

  // Rend leur état aux pages qui l'attendent : dès qu'il a changé pour elles, ou leur attente passée ; jamais plus de
  // trente par seconde.
  function settle() {
    const t = now();
    for (let k = 0; k < waiting.length;) {
      const w = waiting[k];
      if ((version > w.since || t >= w.until) && t - lastState >= GAP_MS) {
        waiting.splice(k, 1);
        lastState = t;
        w.resolve(collect(w.since));
      } else {
        k++;
      }
    }
  }

  // Une écriture du diagramme : la page la verra. Une valeur qui ne change pas ne lui est pas renvoyée, sauf si elle est
  // tracée : chaque écriture est alors un point de son graphe déroulant (stamp, fl_panel.h).
  function write(id, wire) {
    const slot = slots.get(id);
    if (!slot || stopped) return false;
    if (slot.trail) {
      slot.changed = ++version;
      slot.trail.push({ version: slot.changed, t: (now() - started) / 1000, v: sampled(wire) });
      if (slot.trail.length > slot.capacity) slot.trail.shift();
      slot.total++;
    } else if (JSON.stringify(wire) !== JSON.stringify(slot.wire)) {
      slot.changed = ++version;
    }
    slot.wire = wire;
    slot.latch = false;   // une écriture du diagramme défait l'armement
    slot.held = false;
    slot.read = false;
    told({ id, cause: 'program' });
    if (slot.window && wire === false) closeWith(slot);
    return true;
  }
  // Une fenêtre fermée ferme celles qui en dépendent.
  function closeWith(slot) {
    for (const id of slot.with) if (slots.get(id)?.wire) write(id, false);
  }

  return {
    // La page se présente, et dit ce qu'elle trace : { page, traced: { identifiant: longueur } }.
    hello(body) {
      const m = parsed(body);
      if (!m) return failure('la demande n\'est pas un objet JSON');
      if (typeof m.page !== 'string' || !m.page) return failure('la page ne dit pas qui elle est');
      for (const [id, wanted] of Object.entries(m.traced && typeof m.traced === 'object' ? m.traced : {})) {
        const slot = slots.get(id);
        if (!slot || !traceable(slot.shape)) continue;
        const asked = Math.floor(Number(wanted)) || 0;
        const capacity = asked <= 0 ? TRAIL : Math.min(asked, TRAIL_MAX);
        if (slot.trail && slot.capacity === capacity) continue;   // déjà tracée ainsi (la page se recharge) : sa trace reste
        slot.trail = [];
        slot.capacity = capacity;
        slot.total = 0;
      }
      told({ cause: 'hello' });
      return { ok: true };
    },

    // L'état : une promesse, tenue quand quelque chose a changé depuis « since », ou l'attente passée. Rien, si le
    // programme simulé est arrêté entre-temps.
    state(since) {
      return new Promise((resolve) => {
        if (stopped) {
          resolve(null);
          return;
        }
        waiting.push({ since: Number(since) || 0, until: now() + POLL_MS, resolve });
        settle();
      });
    },

    // Le réglage d'une commande par la page : { id, value, latch, held }, ou { id, release: true } (set, panel_transport.cpp).
    set(body) {
      const m = parsed(body);
      if (!m) return failure('la demande n\'est pas un objet JSON');
      if (typeof m.id !== 'string') return failure('la demande ne dit pas quelle commande régler');
      const slot = slots.get(m.id);
      if (!slot) return failure('cette commande n\'existe pas, ou n\'existe plus');
      const refuse = (why) => {
        told({ id: slot.id, cause: 'refused', error: why, value: m.value });
        return failure(why);
      };
      if (!slot.control) return refuse(`« ${slot.name} » est un indicateur : il ne se règle pas`);
      if (m.release === true) {
        slot.held = false;
        if (slot.shape === 'b' && slot.latch && slot.read) {
          slot.wire = false;
          slot.latch = false;
          slot.changed = ++version;
        }
        slot.read = false;
        told({ id: slot.id, cause: 'page', release: true });
        return { ok: true, version: slot.changed };
      }
      if (!('value' in m)) return refuse('la demande ne donne pas de valeur');
      if (slot.everyone && m.latch === true) {
        return refuse(`« ${slot.name} » est une variable globale : un bouton ne s'y arme pas, plusieurs VI la lisent. Il commute : réglez-la à vrai, puis à faux`);
      }
      const why = refusal(slot.shape, m.value, slot.type);
      if (why) return refuse(why);
      slot.wire = m.value;
      if (slot.shape === 'b') {
        slot.latch = m.latch === true && m.value === true;
        slot.held = slot.latch && m.held === true;
        slot.read = false;
      }
      slot.changed = ++version;
      told({ id: slot.id, cause: 'page', latch: slot.latch, held: slot.held });
      if (slot.window && m.value === false) closeWith(slot);
      return { ok: true, version: slot.changed };
    },

    // La réponse à une boîte de dialogue, l'au revoir : le programme simulé n'ouvre pas de boîte, et ne s'arrête pas
    // quand la page s'en va.
    answer: () => ({ ok: true }),
    bye() {
      told({ cause: 'bye' });
      return { ok: true };
    },

    write,

    // Un tour d'horloge : le diagramme simulé lit ses commandes — un bouton armé revient à faux, sauf s'il est encore
    // tenu —, écrit ce qui varie tout seul, et les pages qui attendent leur état le reçoivent.
    tick() {
      if (stopped) return;
      const t = now();
      if (!done && t - lastLoop >= LOOP_MS) {
        lastLoop = t;
        for (const slot of slots.values()) {
          if (!(slot.control && slot.shape === 'b' && slot.latch && slot.wire === true)) continue;
          if (slot.held) {
            slot.read = true;
            continue;
          }
          slot.wire = false;
          slot.latch = false;
          slot.changed = ++version;
          told({ id: slot.id, cause: 'read' });
        }
      }
      if (!done) {
        for (const slot of slots.values()) {
          if (!slot.animated) continue;
          const wire = slot.range === 'clock' ? (INTEGER.test(slot.type) ? Math.floor(t / 1000) : round3(t / 1000))
            : wave(slot.shape, slot.type, (t - started) / 1000, slot.rank, slot.range);
          if (wire !== undefined) write(slot.id, wire);
        }
      }
      settle();
    },

    // Le diagramme finit : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues. Sur une
    // erreur, la fenêtre reste ; sinon elle se ferme si la vue le demande (« end »).
    finish(exit = 0, why = '') {
      if (done || stopped) return;
      done = true;
      code = Number(exit) || 0;
      error = String(why || '');
      closing = !error && vue?.end === 'close';
      version++;
      told({ cause: 'done' });
      settle();
    },

    // Arrêté : plus rien n'est rendu aux pages, et celles qui attendaient ne reçoivent rien.
    dispose() {
      stopped = true;
      for (const w of waiting.splice(0)) w.resolve(null);
      listeners.clear();
    },

    read: (id) => slots.get(id)?.wire,
    // Les variables liées : { id, name, control, global, type, shape, animated, varies (elle sait varier), traced }.
    variables: () => [...slots.values()].filter((s) => !s.window).map((s) => ({
      id: s.id, name: s.name, control: s.control, global: s.everyone, type: s.type, shape: s.shape, animated: s.animated, varies: varies(s.shape, s.type), traced: !!s.trail,
    })),
    // Les fenêtres de la vue : { id (celui de leur emplacement, pour write), name, title, shown (ouverte) }.
    windows: () => [...slots.values()].filter((s) => s.window).map((s) => ({ id: s.id, name: s.window, title: s.title, shown: s.wire === true })),
    // Fait varier une variable toute seule, ou cesse : elle garde alors sa dernière valeur.
    animate(id, on) {
      const slot = slots.get(id);
      if (slot) slot.animated = !!on && varies(slot.shape, slot.type);
      return !!slot?.animated;
    },
    // f({ id, cause, … }) à chaque événement : « page » (la page a réglé une commande : latch, held, ou release),
    // « refused » (un réglage refusé : error, value), « read » (le diagramme a lu un bouton armé), « program » (une
    // écriture du diagramme), « hello », « bye », « done ». Rend de quoi cesser d'écouter.
    listen(f) {
      listeners.add(f);
      return () => listeners.delete(f);
    },
    get done() {
      return done;
    },
    get version() {
      return version;
    },
  };
}

// Répond à ce que la page demande au programme : « hello », « state », « set », « answer », « bye », avec la chaîne de
// requête et le corps de la demande. Rend { status, text } ; rien, si le programme est arrêté avant d'avoir répondu.
export async function answer(program, what, query, body) {
  if (what === 'state') {
    let since = 0;
    for (const part of String(query || '').replace(/^\?/, '').split('&')) {
      if (part.startsWith('since=')) since = Number(part.slice(6)) || 0;
    }
    const state = await program.state(since);
    return state ? { status: 200, text: JSON.stringify(state) } : null;
  }
  if (what === 'hello' || what === 'set' || what === 'answer' || what === 'bye') return { status: 200, text: JSON.stringify(program[what](body)) };
  return { status: 404, text: JSON.stringify({ error: 'introuvable : /' + what }) };
}
