// files.js — les fichiers du disque dans une IHM : le petit dossier au bout d'un champ de texte, qui en fait choisir un, et
// l'explorateur de fichiers.
//
// Une page de navigateur ne lit pas le disque : c'est ce qui la sert qui le fait — le programme lui-même (/files, /places et
// /browse, resources/panel_transport.h), ou Filaire dans l'éditeur. Qui dessine les éléments leur donne donc « disk » :
//
//   disk.places()                   -> { places: [{ id, path }], sep, here, box } : d'où partir ; here, le dossier courant du
//                                      programme ; box, ce système a sa boîte « Ouvrir »
//   disk.list(chemin, { stamp })    -> { ok, path, parent, top, file, dirs, files, truncated, stamp } ; { ok, same: true } si rien
//                                      n'a changé depuis ce « stamp » ; ou { ok: false, error }. Vide : l'ordinateur.
//   disk.pick(demande)              -> ce qu'on a choisi dans la boîte du système : { path }, sans « path » si on l'a refermée,
//                                      { none: true } si elle ne s'ouvre pas
//
// Deux parties, comme tree.js. La première ne touche pas à la page — ce qu'un champ fait choisir, ce qu'on voit d'un dossier,
// les étapes d'un chemin — : tests/editeur.test.mjs l'essaie sous Node. La seconde dessine l'explorateur (createFiles).
//
// Comme elements.js, il fait partie de la page d'un programme à IHM : il n'importe rien du reste de l'éditeur, que
// filebrowser.js, qui ne connaît lui-même que util.js.

import { h, clamp } from './util.js';
import { lineHeight } from './table.js';
import { browseFiles, startOf, crumbsOf, joinPath, baseName, parentOf, relativeTo, isAbsolute, matcher, icon, sizeText, dateText } from './filebrowser.js';

// ------------------------------------------------------------------------------------------------------------------
// Ce qu'on fait choisir
// ------------------------------------------------------------------------------------------------------------------

// Ce que dit le petit dossier, et le titre de la boîte, selon ce qu'on y choisit.
export const WISH_TITLES = {
  open: 'Choisir un fichier',
  save: 'Choisir un fichier à écrire',
  folder: 'Choisir un dossier',
  any: 'Choisir un fichier ou un dossier',
};
export const WISH_TIPS = {
  open: 'Parcourir le disque pour choisir un fichier',
  save: 'Parcourir le disque pour choisir où écrire le fichier',
  folder: 'Parcourir le disque pour choisir un dossier',
  any: 'Parcourir le disque pour choisir un fichier ou un dossier',
};

// Les sortes de fichiers que dit un réglage (« files ») : « *.csv;*.txt », ou avec leur nom, « Mesures|*.csv;*.txt|Images|*.png ».
// Rend [{ name, patterns }] ; sans nom, une sorte porte celui de ses motifs. Comme kindsOf (resources/disk_transport.cpp).
export function kindsOf(text) {
  const parts = String(text ?? '').split('|').map((part) => part.trim());
  const out = [];
  for (let k = 0; k < parts.length; k += 2) {
    const alone = k + 1 >= parts.length;
    const patterns = (alone ? parts[k] : parts[k + 1]).split(';').map((p) => p.trim()).filter(Boolean);
    if (patterns.length) out.push({ name: (alone ? '' : parts[k]) || patterns.join(';'), patterns });
  }
  return out;
}

// Ce nom de fichier est-il de l'une de ces sortes ? Sans sorte, tous conviennent.
export function kindsTest(kinds) {
  return kinds.length ? matcher(kinds.flatMap((k) => k.patterns)) : () => true;
}

// Ce qu'attend de sa valeur, dans le diagramme, la variable telle que le programme la dit (vue.json, panel.json) : un chemin du
// disque, ou rien.
export const pathOfVariable = (v) => (v && typeof v.path === 'string' && v.path in WISH_TITLES ? { kind: v.path, files: Array.isArray(v.files) ? v.files : [] } : null);

// Ce qu'un champ de texte fait choisir sur le disque : { kind, files }, ou rien — il n'a pas de petit dossier. props : ses
// réglages ; path : ce qu'attend le diagramme ({ kind, files : ['Images|*.png'] }), s'il attend un chemin. Le champ de plusieurs
// lignes n'est pas un chemin. Comme ihmPicksFiles (src/view.cpp).
export function wishOf(props = {}, path = null) {
  if (props.lines > 1 || props.browse === 'none') return null;
  const kind = props.browse in WISH_TITLES ? props.browse : path?.kind;
  if (!(kind in WISH_TITLES)) return null;
  return { kind, files: kind === 'folder' ? '' : String(props.files || (path?.files || []).join('|')) };
}

// Fait choisir ce chemin, pour un champ qui vaut « value » : par la boîte du système, devant la fenêtre ; à défaut, par celle de
// la page (filebrowser.js). Rend le chemin choisi, ou null.
export async function choosePath(disk, wish, value) {
  const info = await disk.places();
  const title = WISH_TITLES[wish.kind];
  if (info.box) {
    const said = await disk.pick({ kind: wish.kind, files: wish.files, title, value: String(value ?? '') });
    if (!said.none) return said.path ?? null;
  }
  const from = await startOf(disk, value, info.here, info.sep);
  const held = document.activeElement;
  const picked = await browseFiles(disk, { title, mode: wish.kind, filters: kindsOf(wish.files), start: from.start, name: from.name, purpose: 'ihm', fallback: info.here });
  // Refermée, le clavier revient d'où elle l'avait pris : le petit dossier, dans sa fenêtre.
  if (held?.isConnected && document.activeElement === document.body) held.focus({ preventScroll: true });
  return picked ? picked.path : null;
}

// Le disque tel que le programme le montre à sa page. ask(adresse, demande) : lui parle, et rend sa réponse.
export function programDisk(ask) {
  let info = null;
  return {
    places: () => (info ||= ask('/places', {}).then((said) => {
      if (!said.ok) throw new Error(said.error || 'le programme ne lit pas le disque');
      return said;
    }).catch((err) => {
      info = null;
      throw err;
    })),
    list: (path, { stamp = '' } = {}) => ask('/files', { path, stamp }),
    async pick(wish) {
      const opened = await ask('/browse', wish);
      if (!opened.ok) {
        if (opened.none) return { none: true };
        throw new Error(opened.error);
      }
      for (;;) {
        const said = await ask('/browse', { ticket: opened.ticket });
        if (said.none) return { none: true };
        if (!said.ok) throw new Error(said.error);
        if (said.done) return { path: said.path };
      }
    },
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Ce qu'on voit d'un dossier
// ------------------------------------------------------------------------------------------------------------------

const collator = new Intl.Collator('fr', { numeric: true, sensitivity: 'base' });
const byName = (a, b) => collator.compare(a.name, b.name) || (a.name < b.name ? -1 : 1);

// Ses lignes : ses dossiers, puis ses fichiers de ces sortes, chacun dans l'ordre des noms. folders : on y choisit un dossier,
// et ses fichiers ne se montrent pas.
export function rowsOf(listing, kinds, folders) {
  const fits = kindsTest(kinds);
  const dirs = (listing?.dirs || []).map((d) => ({ ...d, dir: true }));
  const files = folders ? [] : (listing?.files || []).filter((f) => fits(f.name));
  return [...dirs.sort(byName), ...files.map((f) => ({ ...f, dir: false })).sort(byName)];
}

// Le chemin d'une ligne de ce dossier ; l'ordinateur n'en a pas, et un lecteur y est le sien : « C: » est « C:\ ».
export const pathIn = (folder, name, sep) => (folder ? joinPath(folder, name, sep) : /[\\/]$/.test(name) ? name : name + sep);

// Les étapes du chemin d'un dossier : [{ name, path }], de la plus haute où l'on peut aller jusqu'à lui. home : le dossier dont on
// ne sort pas, s'il y en a un ; sinon, sous Windows, l'ordinateur les précède toutes.
export function stepsOf(path, sep, home = '') {
  const steps = path ? crumbsOf(path, sep) : [];
  if (home) return [{ name: baseName(home), path: home }, ...steps.filter((x) => { const rel = relativeTo(x.path, home, sep); return rel !== null && rel !== '.'; })];
  return sep === '\\' ? [{ name: 'Ce PC', path: '' }, ...steps] : steps;
}

// Un chemin complet, ses « . » et ses « .. » suivis, sans séparateur à la fin : ce que vaut, pour l'explorateur, celui que le
// diagramme écrit.
export function straightPath(path, sep) {
  const [top, ...rest] = crumbsOf(sep === '\\' ? path.replace(/\//g, sep) : path, sep);
  const names = [];
  for (const { name } of rest) {
    if (name === '..') names.pop();
    else if (name !== '.') names.push(name);
  }
  return names.reduce((at, name) => joinPath(at, name, sep), top?.path || '');
}

// Ce que la largeur laisse voir à droite des noms : la taille d'un fichier, puis sa date. room : la largeur, en largeurs de lettre.
export const columnsFor = (room) => ({ size: room >= 17, date: room >= 25 });

// La ligne, à partir de « from » et en revenant au début, dont le nom commence par ces lettres ; -1 : aucune.
const plain = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
export function rowStarting(rows, from, letters) {
  const wanted = plain(letters);
  for (let k = 0; k < rows.length; k++) {
    const at = (Math.max(0, from) + k) % rows.length;
    if (plain(rows[at].name).startsWith(wanted)) return at;
  }
  return -1;
}

// ------------------------------------------------------------------------------------------------------------------
// Le dessin de l'explorateur
// ------------------------------------------------------------------------------------------------------------------

// Un disque d'exemple, pour ce qui montre une IHM sans son programme : la feuille où on la dessine, l'aperçu d'une vue. On y voit
// à quoi ressemblera l'explorateur, et l'on s'y promène. props : les réglages de cet explorateur, quand on les a : une sorte de
// fichiers dont le disque n'a pas d'exemple en reçoit un. Un dossier qu'il n'a pas y ressemble à celui de départ.
export function sampleDisk(props = {}) {
  const sep = '\\';
  const here = 'C:\\Mesures';
  const inside = ['Archives', 'Réglages'];
  const at = 1798466700;   // le 28 décembre 2026, à 14 h 05 (temps universel)
  const files = [['essai 1.csv', 18432], ['essai 2.csv', 21504], ['essai 10.csv', 1258291], ['notes.txt', 940], ['schéma.png', 84992]].map(([name, size], k) => ({ name, size, mtime: at + k * 3660 }));
  const kinds = kindsOf(props.files);
  if (kinds.length && !files.some((f) => kindsTest(kinds)(f.name))) files.push({ name: 'exemple' + kinds[0].patterns[0].replace(/[*?]/g, ''), size: 4096, mtime: at });
  const full = (path) => straightPath(isAbsolute(path, sep) ? path : joinPath(here, path, sep), sep);
  return {
    places: async () => ({ ok: true, places: [{ id: 'root', path: 'C:' + sep }], sep, here, box: false }),
    async list(asked, { stamp = '' } = {}) {
      const said = String(asked ?? '').trim();
      if (stamp === 'exemple') return { ok: true, same: true };
      if (!said) return { ok: true, path: '', parent: '', top: true, dirs: [{ name: 'C:', mtime: 0 }], files: [], truncated: false, stamp: 'exemple' };
      const path = full(said);
      // Un nom qui a une extension est celui d'un fichier : c'est son dossier qu'on voit.
      const file = /\.[^\\.]+$/.test(path) ? baseName(path) : '';
      const folder = file ? parentOf(path, sep) : path;
      const top = folder === 'C:' + sep;
      const dirs = top ? ['Mesures'] : inside.includes(baseName(folder)) ? [] : inside;
      return {
        ok: true, path: folder, parent: parentOf(folder, sep), top: false, ...(file ? { file } : {}),
        dirs: dirs.map((name) => ({ name, mtime: at })), files: top ? [] : files, truncated: false, stamp: 'exemple',
      };
    },
  };
}

let explorers = 0;     // pour que l'identifiant d'une ligne soit le seul de sa page
const AGAIN = 2000;    // le dossier qu'on voit est relu toutes les deux secondes…
const LATER = 10000;   // … et plus rarement quand il ne se lit pas
const TYPING = 700;    // au-delà de ce silence, une lettre commence une autre recherche (comme tree.js)

// Le corps d'un explorateur. spec et env : ceux de createElement (elements.js) ; env.disk : de quoi lire le disque — sans lui,
// un dossier d'exemple. env.view garde, d'un dessin au suivant, le dossier où l'on est. Rend { set, get }.
//
// Une seule balise y prend le clavier, la liste ; une ligne y a le repère. Un clic choisit — la valeur est alors le chemin
// complet de ce fichier, ou de ce dossier (« pick ») — ; un double clic, Entrée ouvrent un dossier ; Retour arrière remonte.
// Le chemin que le diagramme écrit y mène : son dossier s'ouvre, et sa ligne est celle qu'on voit choisie.
export function createFiles(spec, env, body, root) {
  const { props } = spec;
  const uid = `fx${++explorers}`;
  const disk = env.disk || sampleDisk(props);
  const kept = env.view ? (env.view[env.disk ? 'files' : 'sample'] ||= {}) : {};   // { path, cursor, top } ; le disque d'exemple a les siens
  const lineH = lineHeight(props);
  const letter = props.size >= 6 && props.size <= 400 ? props.size : 13;
  const kinds = kindsOf(props.files);
  const folders = props.pick === 'folder';
  const free = props.above !== false;
  const top = String(props.root || '').trim() || '.';   // le dossier de départ, tel qu'on le règle
  let info = null;           // ce que dit le disque : { sep, here }
  let home = null;           // le dossier de départ, tel que le disque le nomme
  let listing = null;        // le dossier qu'on voit
  let said = '';             // ce qu'il contenait à la dernière lecture
  let trouble = '';          // pourquoi il ne se lit pas
  let rows = [];
  let value = '';
  let followed = '';         // la valeur à laquelle l'explorateur est déjà allé
  let named = '';            // le chemin complet de ce qu'elle nomme : sa ligne est celle qu'on voit choisie
  let asks = 0;              // la dernière demande faite au disque : une réponse plus ancienne ne compte plus
  let timer = 0;
  const drawn = new Map();   // rang d'une ligne -> sa balise
  let typed = { letters: '', at: 0 };

  root.classList.add('fe-tall');
  const up = h('button', { class: 'fx-up', type: 'button', tabindex: '-1', title: 'Dossier parent (Retour arrière)', 'aria-label': 'Dossier parent', onclick: () => rise() }, icon('up'));
  const steps = h('div', { class: 'fx-steps', role: 'navigation', 'aria-label': 'Chemin du dossier' });
  const lines = h('div', { class: 'fx-rows', role: 'none' });
  const list = h('div', { class: 'fx-list', role: 'listbox', tabindex: '0', 'aria-label': props.label || spec.name }, lines);
  const box = h('div', { class: 'fe-list fe-files', style: `--fx-h: ${lineH}px` }, h('div', { class: 'fx-bar' }, up, steps), list);
  body.append(box);

  const sep = () => info?.sep || '\\';
  // Sous Windows, la casse d'un chemin ne compte pas, et « / » y sépare aussi.
  const fold = (path) => (sep() === '\\' ? String(path).replace(/\//g, '\\').toLowerCase() : String(path));
  const same = (a, b) => fold(a) === fold(b);
  const inside = (path) => free || (home !== null && !!path && relativeTo(fold(path), fold(home), sep()) !== null);
  const canRise = () => !!listing && !listing.top && listing.path !== '' && (free ? !!listing.parent || sep() === '\\' : home !== null && !same(listing.path, home));
  const rowOf = (name) => rows.findIndex((r) => r.name === name);
  const chosenRow = () => rows.findIndex((r) => named !== '' && r.dir === folders && same(pathIn(listing.path, r.name, sep()), named));

  // --- Le disque ---

  // Va dans un dossier. name : la ligne où mettre le repère ; led : ce que la valeur y nomme. Rend vrai s'il se lit.
  async function go(path, name = null, led = '') {
    const ask = ++asks;
    box.classList.add('fx-busy');
    let next;
    try {
      next = await disk.list(path, {});
    } catch (err) {
      next = { ok: false, error: err.message };
    }
    if (ask !== asks) return false;
    box.classList.remove('fx-busy');
    if (next.ok) {
      if (led) named = pathIn(next.path, led, sep());       // le disque peut nommer ce dossier autrement : « Mesures. » est « Mesures » sous Windows
      take(next, name, true);
    } else {
      trouble = next.error || 'Ce dossier ne se lit pas.';
      // On reste où l'on était ; sans rien encore à montrer, on dit pourquoi, au bout du chemin demandé.
      if (!listing) listing = { path, parent: '', top: false, dirs: [], files: [], lost: true };
      show();
    }
    wake(next.ok ? AGAIN : LATER);
    return !!next.ok;
  }

  // Ce que contient à présent le dossier qu'on voit.
  function take(next, name, moved) {
    listing = next;
    said = JSON.stringify([next.dirs, next.files]);
    trouble = '';
    kept.path = next.path;
    rows = rowsOf(next, kinds, folders);
    if (moved) {
      kept.cursor = name ?? rows[chosenRow()]?.name;
      kept.top = 0;
    }
    show();
    if (moved) {
      list.scrollTop = 0;
      reveal(rowOf(kept.cursor));
    }
  }

  // Relit le dossier qu'on voit, tant qu'on le voit : un fichier que le programme vient d'écrire y paraît.
  function wake(delay) {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      if (!list.isConnected || env.disk !== disk) return;   // refait, ou retiré ; la feuille d'un éditeur ne relit rien
      if (!list.clientHeight || document.hidden || !listing) {
        wake(AGAIN);
        return;
      }
      const ask = asks;
      const { lost } = listing;                             // le dossier de départ ne se lisait pas : le programme a pu le créer
      let next = null;
      try {
        next = await disk.list(lost ? top : listing.path, { stamp: listing.stamp || '' });
      } catch { /* le programme n'est plus là, ou ne répond pas : ce qu'on voit reste */ }
      if (ask !== asks) return;                             // on est allé ailleurs : c'est de là qu'on relira
      if (next?.ok && lost) {
        home = next.path;
        take(next, null, true);
        follow();
      } else if (next?.ok && !next.same) {
        if (JSON.stringify([next.dirs, next.files]) !== said) take(next, null, false);
        else listing.stamp = next.stamp;
      }
      wake(next?.ok ? AGAIN : LATER);
    }, delay);
  }

  // Le premier dossier : celui qu'on voyait avant d'être refait, celui de la valeur, sinon celui de départ.
  async function start() {
    try {
      info = await disk.places();
      const first = await disk.list(top, {});
      home = first.ok ? first.path : null;
      if (followed) await follow();
      else if (kept.path !== undefined && inside(kept.path)) await go(kept.path, kept.cursor);
      if (listing && !listing.lost) return;
      if (first.ok) {
        asks++;
        take(first, null, true);
        wake(AGAIN);
      } else {
        trouble = first.error || 'Ce dossier ne se lit pas.';
        listing = { path: top === '.' ? '' : top, parent: '', top: false, dirs: [], files: [], lost: true };
        show();
        wake(LATER);
      }
    } catch (err) {
      trouble = err.message || 'Le disque ne se lit pas.';
      show();
    }
  }

  // Va où mène la valeur : le dossier qui la contient. Un chemin qui ne mène nulle part, ou hors du dossier dont on ne sort pas,
  // laisse l'explorateur où il est.
  async function follow() {
    const base = value ? straightPath(isAbsolute(value, sep()) ? value : joinPath(info.here, value, sep()), sep()) : '';
    named = base;
    if (!base) return;
    const parent = parentOf(base, sep());
    const to = parent && inside(parent) ? parent : folders && inside(base) ? base : null;
    if (to === null) return;
    if (listing && !listing.lost && same(listing.path, to)) {
      paint();
      reveal(chosenRow());
      return;
    }
    const held = { listing, trouble };
    if (!await go(to, null, to === parent ? baseName(base) : '') && held.listing) ({ listing, trouble } = held);
    show();
  }

  // --- Ce qu'on voit ---

  function show() {
    const at = listing?.path || '';
    up.disabled = !canRise();
    const path = listing ? stepsOf(at, sep(), free ? '' : home || '') : [];
    steps.replaceChildren(...path.flatMap((x, k) => [
      ...(k ? [h('span', { class: 'fx-sep', 'aria-hidden': 'true' }, '›')] : []),
      h('button', { class: 'fx-step' + (k === path.length - 1 ? ' here' : ''), type: 'button', tabindex: '-1', title: x.path || x.name, dataset: { path: x.path }, onclick: () => go(x.path, path[k + 1]?.name) }, x.name)]));
    steps.scrollLeft = steps.scrollWidth;                   // un long chemin montre sa fin
    box.dataset.folder = at;
    for (const line of drawn.values()) line.remove();
    drawn.clear();
    lines.style.height = rows.length * lineH + 'px';
    list.querySelector(':scope > .fe-note')?.remove();
    const note = trouble || (listing?.truncated ? 'Ce dossier est trop grand : tous ses fichiers ne sont pas là.' : rows.length || !listing ? ''
      : folders ? 'aucun dossier' : kinds.length && listing.files?.length ? 'aucun fichier de cette sorte' : 'dossier vide');
    if (note) list.append(h('div', { class: 'fe-note' + (trouble ? ' fx-trouble' : '') }, note));
    paint();
  }

  function drawLine(k, chosen, columns) {
    const r = rows[k];
    let line = drawn.get(k);
    if (!line) {
      line = h('div', { class: 'fx-row' + (r.dir ? ' dir' : ''), role: 'option', id: `${uid}-${k}`, dataset: { row: k, name: r.name }, style: `top: ${k * lineH}px` },
        icon(r.dir ? (listing.path ? 'folder' : 'root') : 'file'), h('span', { class: 'fx-name' }, r.name));
      drawn.set(k, line);
      lines.append(line);
    }
    for (const [name, on, text] of [['fx-date', columns.date, r.mtime ? dateText(r.mtime) : ''], ['fx-size', columns.size, r.dir ? '' : sizeText(r.size)]]) {
      const cell = line.querySelector('.' + name);
      if (on && !cell) line.append(h('span', { class: name }, text));
      else if (!on && cell) cell.remove();
    }
    // La date d'abord : elle a pu venir après la taille.
    const [date, size] = [line.querySelector('.fx-date'), line.querySelector('.fx-size')];
    if (date && size && date.nextSibling !== size) line.append(size);
    line.classList.toggle('on', k === chosen);
    line.classList.toggle('cur', r.name === kept.cursor);
    line.setAttribute('aria-selected', String(k === chosen));
  }

  // Dessine les lignes sous la fenêtre de la liste, et deux de plus de chaque côté.
  function paint() {
    const tall = list.clientHeight;
    if (!tall || !listing) return;
    const columns = props.details === false ? { size: false, date: false } : columnsFor(list.clientWidth / letter);
    const first = Math.max(0, Math.floor(list.scrollTop / lineH) - 2);
    const last = Math.min(rows.length - 1, Math.ceil((list.scrollTop + tall) / lineH) + 1);
    for (const [k, line] of drawn) {
      if (k >= first && k <= last) continue;
      line.remove();
      drawn.delete(k);
    }
    const chosen = chosenRow();
    for (let k = first; k <= last; k++) drawLine(k, chosen, columns);
    const at = rowOf(kept.cursor);
    if (at >= first && at <= last) list.setAttribute('aria-activedescendant', `${uid}-${at}`);
    else list.removeAttribute('aria-activedescendant');
  }

  // Fait défiler jusqu'à ce qu'on voie une ligne.
  function reveal(k) {
    if (k < 0 || !list.clientHeight) return;
    if (k * lineH < list.scrollTop) list.scrollTop = k * lineH;
    else if ((k + 1) * lineH > list.scrollTop + list.clientHeight) list.scrollTop = (k + 1) * lineH - list.clientHeight;
  }

  // --- Ce qu'on y fait ---

  // Le repère va sur cette ligne, et la valeur en prend le chemin si c'est ce qu'on choisit.
  function choose(k) {
    const r = rows[k];
    if (!r) return;
    kept.cursor = r.name;
    reveal(k);
    const path = pathIn(listing.path, r.name, sep());
    if (r.dir === folders && path !== value) {
      value = path;
      followed = path;
      named = path;
      paint();
      env.onInput?.({ value });
      return;
    }
    paint();
  }
  const enter = (k) => rows[k]?.dir && go(pathIn(listing.path, rows[k].name, sep()));
  const rise = () => canRise() && go(listing.parent, stepsOf(listing.path, sep()).at(-1)?.name);

  const rowAt = (target) => {
    const line = target instanceof Element ? target.closest('.fx-row') : null;
    return line ? Number(line.dataset.row) : -1;
  };
  list.addEventListener('click', (e) => choose(rowAt(e.target)));
  list.addEventListener('dblclick', (e) => enter(rowAt(e.target)));
  // Un nom coupé se lit en entier au passage de la souris.
  list.addEventListener('pointerover', (e) => {
    const name = e.target instanceof Element ? e.target.closest('.fx-row')?.querySelector('.fx-name') : null;
    if (!name) return;
    if (name.scrollWidth > name.clientWidth) name.title = name.textContent;
    else name.removeAttribute('title');
  });
  list.addEventListener('scroll', () => {
    kept.top = list.scrollTop;
    paint();
  });
  list.addEventListener('keydown', (e) => {
    if (e.key === 'Backspace' || (e.altKey && e.key === 'ArrowUp')) rise();
    else if (e.ctrlKey || e.metaKey || e.altKey) return;
    else {
      const at = rowOf(kept.cursor);
      const page = Math.max(1, Math.floor(list.clientHeight / lineH) - 1);
      const to = (k) => choose(clamp(k, 0, rows.length - 1));
      if (e.key === 'ArrowDown') to(at + 1);
      else if (e.key === 'ArrowUp') to(at < 0 ? 0 : at - 1);
      else if (e.key === 'PageDown') to(at + page);
      else if (e.key === 'PageUp') to(at - page);
      else if (e.key === 'Home') to(0);
      else if (e.key === 'End') to(rows.length - 1);
      else if (e.key === 'Enter') enter(at);
      else if (e.key.length === 1) {
        // Des lettres : la ligne dont le nom commence par elles. La même lettre, redite, va à la suivante.
        const fresh = Date.now() - typed.at > TYPING;
        const letters = fresh || typed.letters === e.key ? e.key : typed.letters + e.key;
        typed = { letters, at: Date.now() };
        const found = rowStarting(rows, letters.length === 1 ? at + 1 : at, letters);
        if (found >= 0) choose(found);
      } else return;
    }
    e.preventDefault();
    e.stopPropagation();
  });
  // Le clavier arrive sur la liste : le repère est sur la ligne choisie, si on la voit, sinon sur la première.
  list.addEventListener('focus', () => {
    if (!listing || !rows.length || rowOf(kept.cursor) >= 0) return;
    kept.cursor = rows[Math.max(0, chosenRow())].name;
    paint();
  });

  let placed = false;
  new ResizeObserver(() => {
    if (!placed && list.clientHeight) {
      placed = true;
      steps.scrollLeft = steps.scrollWidth;
      if (kept.top) list.scrollTop = kept.top;
      else reveal(chosenRow());
      if (listing) wake(AGAIN);
    }
    paint();
  }).observe(list);

  const started = start();
  return {
    set(v) {
      value = typeof v === 'string' ? v : '';
      if (value === followed) return;
      followed = value;
      named = '';
      paint();
      started.then(() => value === followed && follow());
    },
    get: () => value,
  };
}
