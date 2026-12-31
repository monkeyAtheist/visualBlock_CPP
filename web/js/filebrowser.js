// filebrowser.js — le navigateur de fichiers : parcourir le disque pour choisir un fichier à ouvrir, un fichier à
// écrire, un dossier.
//
// Une page de navigateur ne sait ni lister les dossiers de la machine ni rendre le chemin d'un fichier choisi : c'est
// le programme qui la sert qui lit le disque, et cette boîte qui le montre. Elle se tient comme l'explorateur d'un
// système : des emplacements à gauche (le Bureau, les Documents, les lecteurs, les dossiers récents), le chemin en fil
// d'Ariane, le contenu du dossier avec dates et tailles, que l'on trie par ses en-têtes. Un clic sélectionne, un
// double-clic ouvre un dossier ou prend un fichier ; les flèches, Entrée, Retour arrière et la frappe d'un nom font de
// même au clavier.
//
// Ce module ne connaît ni l'éditeur ni le serveur : on lui donne « disk », trois fonctions qui interrogent celui qui lit
// le disque, et ce que la boîte doit faire choisir. Il n'importe que util.js.
//
//   disk.list(chemin, { marks, hidden })  -> { ok, path, parent, dirs, files, isProject, isWorkspace, projects,
//                                              truncated, file } ou { ok: false, error }
//   disk.places()                         -> { places: [{ id, path }], sep }
//   disk.mkdir(chemin, nom)               -> { path, name }, ou lève une erreur dont le message dit pourquoi ; sans elle, la
//                                              boîte ne crée pas de dossier, et ne montre pas ce que le système cache

import { h, s, wheelSideways } from './util.js';

const STORE = 'filaire.files';
const RECENT_MAX = 6;

const PLACE_NAMES = { workspace: 'Workspace', project: 'Projet', home: 'Dossier personnel', desktop: 'Bureau', documents: 'Documents', downloads: 'Téléchargements' };

// Des dessins au trait, sur 16 × 16 : rien d'une police, rien d'une marque.
const ICONS = {
  folder: 'M1.5 3.5h4.3l1.5 1.8h7.2v7.2h-13z',
  project: 'M1.5 3.5h4.3l1.5 1.8h7.2v7.2h-13zM5.5 7.5h5v3h-5z',
  workspace: 'M1.5 3.5h4.3l1.5 1.8h7.2v7.2h-13zM4.5 8h3v2.5h4',
  file: 'M3.5 1.5h6l3 3v10h-9zM9.5 1.5v3h3',
  root: 'M1.5 9.5h13v4h-13zM3 9.5l1.5-6h7l1.5 6M11.5 11.5h1',
  home: 'M2 8l6-5.5l6 5.5M3.5 7v6.5h9v-6.5',
  desktop: 'M1.5 2.5h13v8h-13zM5.5 13.5h5M8 10.5v3',
  documents: 'M3.5 1.5h6l3 3v10h-9zM9.5 1.5v3h3M5.5 8h5M5.5 10.5h5',
  downloads: 'M8 2v8M4.5 6.5l3.5 3.5l3.5-3.5M2.5 13.5h11',
  recent: 'M8 2.2a5.8 5.8 0 1 0 0.01 0zM8 4.6v3.7l2.4 1.5',
  back: 'M13 8H3M7 4L3 8l4 4',
  forward: 'M3 8h10M9 4l4 4l-4 4',
  up: 'M8 13V3M4 7l4-4l4 4',
  refresh: 'M13 8a5 5 0 1 1-1.5-3.5M13 3v3h-3',
  edit: 'M3 13l1-3l7-7l2 2l-7 7z',
  newFolder: 'M1.5 3.5h4.3l1.5 1.8h7.2v7.2h-13zM8 7.2v4M6 9.2h4',
};
// Remplace le contenu d'un élément. Ce qui est nul n'y entre pas : replaceChildren l'écrirait en toutes lettres.
const fill = (el, ...children) => el.replaceChildren(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
export const icon = (name) => s('svg', { class: 'fb-ic', viewBox: '0 0 16 16', width: 16, height: 16, 'aria-hidden': 'true' }, s('path', { d: ICONS[name] || ICONS.folder }));

// --- Chemins : le séparateur est celui de la machine dont on parcourt le disque -------------------------------------

export const baseName = (path) => String(path).split(/[\\/]/).filter(Boolean).pop() || String(path);
export const joinPath = (dir, name, sep) => (dir.endsWith(sep) ? dir + name : dir + sep + name);
export const isAbsolute = (text, sep) => (sep === '\\' ? /^([A-Za-z]:[\\/]|\\\\)/.test(text) : text.startsWith('/'));

// Les étapes d'un chemin, de la racine au dossier : [{ name, path }]. « C:\Users\moi » donne C:, Users, moi ; un partage
// du réseau (\\serveur\partage) tient lieu de lecteur.
export function crumbsOf(path, sep) {
  const out = [];
  let head = '';
  let rest = path;
  if (sep === '\\') {
    const m = /^(\\\\[^\\]+\\[^\\]+|[A-Za-z]:)\\?/.exec(path);
    if (m) {
      head = m[1].length === 2 ? m[1] + '\\' : m[1];
      rest = path.slice(m[0].length);
      out.push({ name: m[1], path: head });
    }
  } else if (path.startsWith('/')) {
    head = '/';
    rest = path.slice(1);
    out.push({ name: '/', path: '/' });
  }
  let at = head;
  for (const part of rest.split(sep).filter(Boolean)) {
    at = at ? joinPath(at, part, sep) : part;
    out.push({ name: part, path: at });
  }
  return out;
}

// Le chemin de « path » vu depuis le dossier « base », ou null s'il n'est pas dedans : « mesures\essai.csv ». Sous
// Windows, la casse ne compte pas.
export function relativeTo(path, base, sep) {
  const fold = (t) => (sep === '\\' ? t.toLowerCase() : t);
  const root = base.endsWith(sep) ? base : base + sep;
  if (fold(path) === fold(base)) return '.';
  return fold(path).startsWith(fold(root)) ? path.slice(root.length) : null;
}

// Le dossier qui contient ce chemin : « C:\mesures\essai.csv » -> « C:\mesures », « C:\essai.csv » -> « C:\ » ; rien
// pour un nom seul, ni pour une racine. Sous Windows, « / » sépare aussi.
export function parentOf(path, sep) {
  const text = String(path);
  const cut = Math.max(text.lastIndexOf('/'), text.lastIndexOf(sep));
  if (cut < 0 || cut === text.length - 1) return '';
  const head = text.slice(0, cut);
  if (sep !== '\\') return head || '/';
  if (/^[A-Za-z]:$/.test(head)) return head + sep;           // le lecteur lui-même
  return /^\\\\[^\\/]*$/.test(head) || !head ? '' : head;        // « \\serveur » seul n'est pas un dossier
}

// Un chemin tapé ou collé dans la barre : sans les guillemets que l'explorateur met autour d'un chemin copié, et un
// lecteur seul (« D: ») est sa racine — Windows y verrait le dossier courant de ce lecteur.
export function typedPath(text, sep) {
  const path = String(text ?? '').trim().replace(/^"(.*)"$/, '$1').trim();
  return sep === '\\' && /^[A-Za-z]:$/.test(path) ? path + sep : path;
}

// D'où partir pour une valeur déjà écrite : { start, name }. Le fichier ou le dossier qu'elle désigne, s'il existe (un
// chemin relatif se lit depuis « base ») ; sinon son dossier, et le nom qu'elle donne — un fichier à écrire n'existe
// pas encore. Rien si elle ne mène nulle part. disk : celui qui lit le disque (voir plus haut).
export async function startOf(disk, value, base, sep) {
  const text = String(value ?? '').trim();
  if (!text || text.includes('\n')) return {};
  const full = isAbsolute(text, sep) ? text : (base ? joinPath(base, text, sep) : '');
  if (!full) return {};
  const lists = async (path) => {
    try {
      return await disk.list(path, { marks: false, hidden: true });
    } catch {
      return null;
    }
  };
  if ((await lists(full))?.ok) return { start: full };
  const parent = parentOf(full, sep);
  const around = parent ? await lists(parent) : null;
  return around?.ok && !around.file ? { start: parent, name: baseName(full) } : {};
}

// --- Ce qui s'écrit dans la liste -------------------------------------------------------------------------------------

const normalize = (str) => String(str).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const collator = new Intl.Collator('fr', { numeric: true, sensitivity: 'base' });

export function sizeText(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return n === 1 ? '1 octet' : `${n} octets`;
  const units = ['Ko', 'Mo', 'Go', 'To'];
  let v = n / 1024;
  let k = 0;
  while (v >= 1024 && k < units.length - 1) {
    v /= 1024;
    k++;
  }
  return `${v.toLocaleString('fr-FR', { maximumFractionDigits: v < 10 ? 1 : 0 })}\u00a0${units[k]}`;
}

export function dateText(seconds) {
  if (!seconds) return '';
  return new Date(seconds * 1000).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function typeText(entry) {
  if (entry.dir) return entry.project ? 'Projet Filaire' : entry.workspace ? 'Workspace Filaire' : 'Dossier';
  if (/\.vi\.json$/i.test(entry.name)) return 'VI Filaire';
  const dot = entry.name.lastIndexOf('.');
  return dot > 0 && dot < entry.name.length - 1 ? `Fichier ${entry.name.slice(dot + 1).toUpperCase()}` : 'Fichier';
}

// Un filtre de fichiers : { name, patterns: ['*.png', '*.jpg'] }. « * » vaut pour une suite de caractères, « ? » pour un
// seul ; la casse ne compte pas ; « *.* » prend tout, comme sous Windows.
const ALL_FILES = { name: 'Tous les fichiers', patterns: ['*.*'] };
export function matcher(patterns) {
  const tests = patterns.map((p) => (p === '*.*' ? '*' : p))
    .map((p) => new RegExp('^' + p.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.') + '$', 'i'));
  return (name) => tests.some((t) => t.test(name));
}
// Une sorte sans nom porte celui de ses motifs : il ne se dit pas deux fois.
const filterLabel = (f) => (f.name === f.patterns.join(';') ? f.name : `${f.name} (${f.patterns.join(';')})`);
// L'extension qu'un filtre donne à un nom saisi sans la sienne : celle de son premier motif, s'il en dit une (« *.png »).
const filterExtension = (f) => /^\*\.([A-Za-z0-9_-]+)$/.exec(f?.patterns?.[0] || '')?.[1] || '';

// --- Ce que la boîte retient d'une fois sur l'autre -------------------------------------------------------------------

function remembered() {
  try {
    const m = JSON.parse(localStorage.getItem(STORE) || '{}');
    return m && typeof m === 'object' ? m : {};
  } catch {
    return {};
  }
}

function remember(change) {
  const m = remembered();
  change(m);
  try {
    localStorage.setItem(STORE, JSON.stringify(m));
  } catch { /* stockage refusé : rien n'est retenu */ }
}

// ------------------------------------------------------------------------------------------------------------------
// La boîte. opts :
//   title, subtitle  son titre, et ce pour quoi l'on choisit (« pour l'entrée « chemin » de « Lire un fichier texte » ») ;
//   mode             'open' (un fichier qui existe), 'save' (un fichier à écrire : un nom dans un dossier), 'folder'
//                    (un dossier) ou 'any' (un fichier ou un dossier, qu'il existe ou non) ;
//   okLabel          le libellé du bouton qui valide ;
//   start            d'où partir : un dossier, ou un fichier (son dossier s'ouvre, et il est sélectionné) ;
//   purpose          sous quel nom retenir le dernier dossier parcouru : on en repart quand « start » ne dit rien ;
//   fallback         d'où partir à défaut de l'un et de l'autre — sinon, du dossier qui contient le workspace ;
//   filters          [{ name, patterns }] : les sortes de fichiers proposées ; « Tous les fichiers » s'y ajoute ;
//   name             le nom proposé d'un fichier à écrire ;
//   marks            reconnaître, parmi les dossiers, les projets et les workspaces de Filaire ;
//   places           [{ id, name, path }] : des emplacements de plus, en tête ;
//   create           { label, validate(nom, dossier) } — avec le mode 'folder' : on choisit où créer un dossier, et son nom ;
//   accepts(dossier) avec le mode 'folder' : ce dossier sélectionné peut-il être le choix ? Sinon le bouton l'ouvre ;
//   note(choix)      une ligne qui dit ce que vaut le choix du moment ; check(choix) : un refus, ou rien ;
//   extra(redraw)    des commandes de plus, au pied de la boîte.
// Un choix : { path, dir, name, isDir, exists, info } — info : ce que l'on sait du dossier choisi (project, workspace,
// isProject, isWorkspace, projects). Rend le choix validé, ou null si la boîte est refermée.
// ------------------------------------------------------------------------------------------------------------------

export function browseFiles(disk, opts) {
  const mode = opts.mode || 'open';
  const folderMode = mode === 'folder';
  const creating = folderMode && !!opts.create;
  const named = !folderMode;   // un champ porte le nom du fichier
  const filters = folderMode ? [] : [...(opts.filters || []), ALL_FILES];
  const memory = remembered();

  let sep = '/';
  let places = [];
  let listing = null;
  let entries = [];           // le dossier montré : ses dossiers puis ses fichiers
  let shown = [];             // ce qui en est affiché, trié
  let selected = null;        // le nom de l'entrée sélectionnée
  let sort = memory.sort && ['name', 'mtime', 'type', 'size'].includes(memory.sort.key) ? { key: memory.sort.key, asc: memory.sort.asc !== false } : { key: 'name', asc: true };
  let hidden = !!memory.hidden;
  let filterIndex = 0;
  let query = '';
  let loads = 0;
  let closed = false;
  let typed = '';             // ce qui vient d'être tapé dans la liste, pour y sauter à un nom
  let typedAt = 0;
  let newFolder = false;      // la ligne de saisie d'un nouveau dossier est ouverte
  const rowOf = new Map();    // nom -> la ligne qui le montre
  let marked = null;          // la ligne qui porte la sélection
  const back = [];
  const forward = [];

  return new Promise((resolve) => {
    // --- Le squelette, bâti une fois ; chaque partie se redessine ensuite seule. ---
    const tool = (key, name, title, action) => h('button', { type: 'button', class: 'fb-tool', 'data-key': key, title, 'aria-label': title, onclick: action }, icon(name));
    const btnBack = tool('fb-back', 'back', 'Dossier précédent (Alt+←)', () => step(back, forward));
    const btnForward = tool('fb-forward', 'forward', 'Dossier suivant (Alt+→)', () => step(forward, back));
    const btnUp = tool('fb-up', 'up', 'Dossier parent (Alt+↑ ; Retour arrière dans la liste)', () => up());
    const btnRefresh = tool('fb-refresh', 'refresh', 'Relire le dossier (F5)', () => reload());
    // Un chemin plus long que sa barre en montre la fin, et défile de côté comme la rangée des onglets : à la molette,
    // au pavé tactile, au clavier. Son bord gauche s'estompe quand le début est hors de vue (showClip).
    const crumbs = h('div', {
      class: 'fb-crumbs', role: 'navigation', 'aria-label': 'Chemin du dossier',
      onclick: (e) => e.target === crumbs && editPath(),
      onscroll: () => showClip(),
    });
    wheelSideways(crumbs);
    const showClip = () => crumbs.classList.toggle('clipped', crumbs.scrollLeft > 1);
    const pathInput = h('input', {
      type: 'text', class: 'field fb-path-input', hidden: true, spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Chemin du dossier',
      onkeydown: (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();     // Entrée ouvre le chemin saisi : elle ne valide pas la boîte
          e.stopPropagation();
          openTyped(pathInput.value);
        }
      },
      onblur: () => showPath(false),
    });
    const btnEdit = tool('fb-edit-path', 'edit', 'Saisir ou coller un chemin (Ctrl+L)', () => editPath());
    const queryInput = h('input', {
      type: 'search', class: 'field fb-query', placeholder: 'Filtrer ce dossier', 'aria-label': 'Filtrer ce dossier', spellcheck: 'false', autocomplete: 'off',
      oninput: () => {
        query = queryInput.value;
        drawList();
        drawFoot();
      },
      onkeydown: (e) => {
        // Entrée ne valide pas la boîte : elle passe à la liste, sur ce que le filtre a gardé.
        if (e.key !== 'Enter' && e.key !== 'ArrowDown') return;
        e.preventDefault();
        e.stopPropagation();
        list.focus();
        if (!chosenEntry()) moveSelection(0, 0);
      },
    });
    const placesEl = h('nav', { class: 'fb-places scroll', 'aria-label': 'Emplacements' });
    const cols = h('div', { class: 'fb-cols' });
    const list = h('div', {
      class: 'fb-list', role: 'listbox', tabindex: '0', 'aria-label': 'Contenu du dossier',
      // Un clic dans le vide de la liste ne garde rien de sélectionné : le choix redevient le dossier montré.
      onclick: (e) => e.target === list && select(null),
    });
    const pane = h('div', { class: 'fb-pane scroll' }, cols, list);
    const nameInput = h('input', {
      type: 'text', class: 'field fb-name-input', spellcheck: 'false', autocomplete: 'off', 'data-key': 'fb-name',
      oninput: () => {
        // Un nom saisi n'est plus l'entrée sélectionnée, sauf s'il en désigne une — le nom d'un dossier à créer n'en
        // désigne aucune.
        const hit = creating ? null : shown.find((e) => e.name === nameInput.value.trim() && selectable(e));
        selected = hit ? hit.name : null;
        fail('');   // ce qui était refusé n'est plus ce qui est saisi
        markSelection();
        drawFoot(true);
      },
    });
    const filterSelect = h('select', {
      class: 'field fb-filter', 'aria-label': 'Sorte de fichiers', 'data-key': 'fb-filter',
      onchange: () => {
        filterIndex = Number(filterSelect.value) || 0;
        drawList();
        drawFoot();
      },
    }, filters.map((f, k) => h('option', { value: String(k) }, filterLabel(f))));
    const nameLine = h('div', { class: 'fb-line' });
    const chosenLine = h('div', { class: 'fb-chosen' });
    const note = h('p', { class: 'dialog-text fb-note' });
    const errorEl = h('div', { class: 'field-error fb-error', role: 'alert' });
    const extraEl = h('div', { class: 'fb-extra' });
    const hiddenBox = h('input', {
      type: 'checkbox', 'data-key': 'fb-hidden',
      onkeydown: (e) => e.key === 'Enter' && e.preventDefault(),   // Entrée sur une case validerait la boîte
      onchange: () => {
        hidden = hiddenBox.checked;
        remember((m) => {
          m.hidden = hidden;
        });
        reload();
      },
    });
    hiddenBox.checked = hidden;
    const btnNew = h('button', { type: 'button', class: 'btn fb-new', 'data-key': 'fb-new-folder', title: 'Créer un dossier dans le dossier montré (Ctrl+Maj+N)', onclick: () => askNewFolder() },
      icon('newFolder'), h('span', {}, 'Nouveau dossier'));
    const btnHere = h('button', { type: 'button', class: 'btn', 'data-key': 'fb-here', hidden: mode !== 'any', onclick: () => accept(true) }, 'Choisir ce dossier');
    const btnOk = h('button', { type: 'submit', class: 'btn primary', 'data-key': 'fb-ok' }, opts.okLabel || 'Choisir');
    const form = h('form', { class: 'dialog fb', role: 'dialog', 'aria-modal': 'true', 'aria-label': opts.title },
      h('div', { class: 'fb-head' }, h('h3', {}, opts.title), opts.subtitle ? h('span', { class: 'fb-sub' }, opts.subtitle) : null),
      h('div', { class: 'fb-bar' }, btnBack, btnForward, btnUp, btnRefresh,
        h('div', { class: 'fb-path' }, crumbs, pathInput, btnEdit),
        queryInput),
      h('div', { class: 'fb-main' }, placesEl, pane),
      h('div', { class: 'fb-foot' },
        nameLine, chosenLine, note, extraEl, errorEl,
        h('div', { class: 'dialog-actions' },
          disk.mkdir ? btnNew : null,
          disk.mkdir ? h('label', { class: 'fb-check', title: 'Montrer aussi les fichiers et les dossiers que le système cache' }, hiddenBox, h('span', {}, 'Éléments cachés')) : null,
          h('span', { class: 'fb-spacer' }),
          h('button', { type: 'button', class: 'btn', 'data-key': 'fb-cancel', onclick: () => done(null) }, 'Annuler'),
          btnHere, btnOk)));
    const backdrop = h('div', { class: 'backdrop' }, form);

    const done = (value) => {
      if (closed) return;
      closed = true;
      backdrop.remove();
      document.removeEventListener('keydown', onKey, true);
      document.removeEventListener('focusin', onFocus);
      resolve(value);
    };

    // --- Aller d'un dossier à l'autre ---

    const fail = (message) => {
      errorEl.textContent = message || '';
    };

    // Ouvre un dossier. select : l'entrée à y sélectionner ; keep : ne rien changer à l'historique (précédent, suivant).
    async function go(path, { select = null, keep = false } = {}) {
      const ticket = ++loads;
      form.classList.add('busy');
      let next;
      try {
        next = await disk.list(path, { marks: !!opts.marks, hidden });
      } catch (err) {
        next = { ok: false, error: err.message };
      }
      if (ticket !== loads || closed) return false;
      form.classList.remove('busy');
      if (!next.ok) {
        fail(next.error);
        return false;
      }
      if (!keep && listing && listing.path !== next.path) {
        back.push(listing.path);
        forward.length = 0;
      }
      const moved = !listing || listing.path !== next.path;
      listing = next;
      entries = [...next.dirs.map((d) => ({ ...d, dir: true })), ...(next.files || []).map((f) => ({ ...f, dir: false }))];
      if (moved) {
        query = '';
        queryInput.value = '';
        newFolder = false;
        typed = '';
      }
      // Le chemin d'un fichier : son dossier, et lui sélectionné — ou son nom proposé, pour un fichier à écrire.
      const wanted = select ?? next.file ?? null;
      selected = null;
      if (wanted && mode === 'save' && !select) nameInput.value = wanted;
      else if (wanted) selected = wanted;
      if (selected && !entries.some((e) => e.name === selected && selectable(e))) selected = null;
      if (selected && named && mode !== 'save' && !entryOf(selected).dir) nameInput.value = selected;
      fail('');
      showPath(false);
      draw();
      if (moved && !selected) pane.scrollTop = 0;
      return true;
    }

    const reload = () => listing && go(listing.path, { select: selected, keep: true });
    // Remonter laisse sélectionné le dossier d'où l'on vient, pour s'y retrouver — sauf quand on choisit un dossier :
    // ce qui est sélectionné serait le choix, alors que l'on vient d'en sortir.
    const up = () => listing?.parent && go(listing.parent, { select: folderMode ? null : baseName(listing.path) });

    async function step(from, to) {
      if (!from.length || !listing) return;
      const here = listing.path;
      const target = from.pop();
      if (await go(target, { keep: true })) to.push(here);
      else from.push(target);
      drawBar();
    }

    // Un chemin saisi : un dossier s'ouvre, un fichier est montré dans le sien.
    async function openTyped(text) {
      const path = typedPath(text, sep);
      if (!path) return;
      if (await go(path)) list.focus();
      else editPath(path);
    }

    function showPath(editing) {
      pathInput.hidden = !editing;
      crumbs.hidden = editing;
    }

    function editPath(text) {
      if (!listing) return;
      showPath(true);
      pathInput.value = text ?? listing.path;
      pathInput.focus();
      pathInput.select();
    }

    // --- Le dessin ---

    const selectable = (e) => (folderMode ? e.dir : true);
    const entryOf = (name) => entries.find((e) => e.name === name) || null;
    const chosenEntry = () => (selected ? entryOf(selected) : null);

    function visible() {
      const q = normalize(query.trim());
      const fits = folderMode || !filters.length ? () => true : matcher(filters[filterIndex].patterns);
      const kept = entries.filter((e) => (!q || normalize(e.name).includes(q)) && (e.dir || fits(e.name)));
      const by = {
        name: (a, b) => collator.compare(a.name, b.name),
        mtime: (a, b) => (a.mtime || 0) - (b.mtime || 0),
        type: (a, b) => collator.compare(typeText(a), typeText(b)),
        size: (a, b) => (a.size || 0) - (b.size || 0),
      }[sort.key];
      // Les dossiers d'abord, quel que soit le tri ; à égalité, le nom décide.
      return kept.sort((a, b) => (a.dir !== b.dir ? (a.dir ? -1 : 1) : (sort.asc ? 1 : -1) * by(a, b) || collator.compare(a.name, b.name)));
    }

    function drawBar() {
      btnBack.disabled = !back.length;
      btnForward.disabled = !forward.length;
      btnUp.disabled = !listing?.parent;
      const steps = listing ? crumbsOf(listing.path, sep) : [];
      fill(crumbs, steps.map((c, k) => [
        k ? h('span', { class: 'fb-crumb-sep', 'aria-hidden': 'true' }, '›') : null,
        h('button', {
          type: 'button', class: 'fb-crumb' + (k === steps.length - 1 ? ' here' : ''), dataset: { path: c.path }, title: c.path,
          onclick: () => (k === steps.length - 1 ? editPath() : go(c.path, { select: folderMode ? null : steps[k + 1].name })),
        }, c.name),
      ]));
      crumbs.scrollLeft = crumbs.scrollWidth;   // un long chemin montre sa fin : là où l'on est
      showClip();
    }

    function drawPlaces() {
      const here = listing?.path;
      const row = (p, kind) => h('button', {
        type: 'button', class: 'fb-place' + (p.path === here ? ' here' : ''), dataset: { id: p.id, path: p.path }, title: p.path,
        onclick: () => go(p.path).then((ok) => ok && list.focus()),
      }, icon(kind), h('span', { class: 'fb-place-name' }, p.name));
      const known = places.filter((p) => p.id !== 'root');
      const taken = new Set(known.map((p) => p.path));
      const recent = (remembered().recent || []).filter((p) => typeof p === 'string' && !taken.has(p)).slice(0, RECENT_MAX);
      const roots = places.filter((p) => p.id === 'root');
      fill(placesEl,
        h('div', { class: 'fb-places-title' }, 'Emplacements'),
        known.map((p) => row(p, ICONS[p.id] ? p.id : 'folder')),
        recent.length ? h('div', { class: 'fb-places-title' }, 'Dossiers récents') : null,
        recent.map((p) => row({ id: 'recent', name: baseName(p), path: p }, 'recent')),
        roots.length ? h('div', { class: 'fb-places-title' }, sep === '\\' ? 'Ce PC' : 'Ordinateur') : null,
        roots.map((p) => row(p, 'root')));
    }

    function drawCols() {
      const col = (key, label, cls) => h('button', {
        type: 'button', class: 'fb-col ' + cls + (sort.key === key ? ' sorted' : ''), dataset: { sort: key },
        'aria-sort': sort.key === key ? (sort.asc ? 'ascending' : 'descending') : null,
        title: `Trier par ${label.toLowerCase()}`,
        onclick: () => {
          sort = { key, asc: sort.key === key ? !sort.asc : key === 'name' || key === 'type' };
          remember((m) => {
            m.sort = sort;
          });
          drawCols();
          drawList();
        },
      }, label, sort.key === key ? h('span', { class: 'fb-arrow', 'aria-hidden': 'true' }, sort.asc ? '▲' : '▼') : null);
      fill(cols, col('name', 'Nom', 'fb-c-name'), col('mtime', 'Modifié le', 'fb-c-date'), col('type', 'Type', 'fb-c-type'), col('size', 'Taille', 'fb-c-size'));
    }

    function drawList() {
      shown = visible();
      rowOf.clear();
      marked = null;
      const rows = shown.map((e) => h('div', {
        class: 'fb-row ' + (e.dir ? 'dir' : 'file') + (selectable(e) ? '' : ' dim') + (e.project || e.workspace ? ' known' : '') + (e.hidden ? ' hid' : ''),
        role: 'option', 'aria-selected': 'false', dataset: { name: e.name, kind: e.dir ? 'dir' : 'file' },
        title: e.name,
        onclick: (ev) => selectable(e) && select((ev.ctrlKey || ev.metaKey) && selected === e.name ? null : e.name),
        ondblclick: () => activate(e),
      },
      h('span', { class: 'fb-c-name' }, icon(e.dir ? (e.project ? 'project' : e.workspace ? 'workspace' : 'folder') : 'file'),
        h('span', { class: 'fb-name' }, e.name),
        e.project ? h('span', { class: 'fb-tag' }, 'projet') : e.workspace ? h('span', { class: 'fb-tag' }, 'workspace') : null),
      h('span', { class: 'fb-c-date' }, dateText(e.mtime)),
      h('span', { class: 'fb-c-type' }, typeText(e)),
      h('span', { class: 'fb-c-size' }, e.dir ? '' : sizeText(e.size))));
      const empty = !entries.length ? 'Ce dossier est vide.'
        : !shown.length ? (query.trim() ? `Rien ne contient « ${query.trim()} » dans ce dossier.` : 'Aucun fichier de cette sorte dans ce dossier.') : '';
      shown.forEach((e, k) => rowOf.set(e.name, rows[k]));
      fill(list,
        newFolder ? newFolderRow() : null,
        rows,
        empty ? h('div', { class: 'empty-note fb-empty' }, empty) : null,
        listing?.truncated ? h('div', { class: 'empty-note fb-empty' }, 'Liste tronquée : ce dossier est trop grand. Saisissez le chemin de ce que vous cherchez (Ctrl+L).') : null);
      markSelection();
    }

    function markSelection() {
      const row = selected === null ? null : rowOf.get(selected) || null;
      if (marked && marked !== row) {
        marked.classList.remove('selected');
        marked.setAttribute('aria-selected', 'false');
      }
      marked = row;
      if (!row) return;
      row.classList.add('selected');
      row.setAttribute('aria-selected', 'true');
      row.scrollIntoView({ block: 'nearest' });
    }

    // Ce que la boîte rendrait si l'on validait maintenant. asFolder : le dossier, dans le mode « un fichier ou un dossier ».
    function choice(asFolder = false) {
      if (!listing) return null;
      const entry = chosenEntry();
      const dirInfo = (e) => (e ? { project: !!e.project, workspace: !!e.workspace } : {
        isProject: !!listing.isProject, isWorkspace: !!listing.isWorkspace, projects: listing.projects || 0, project: !!listing.isProject, workspace: !!listing.isWorkspace,
      });
      if (creating) {
        const name = nameInput.value.trim();
        return { path: name ? joinPath(listing.path, name, sep) : '', dir: listing.path, name, isDir: true, exists: !!entryOf(name), info: {} };
      }
      if (folderMode || asFolder) {
        // Un dossier sélectionné que le bouton ouvrirait n'est pas le choix : c'est encore le dossier montré.
        const e = entry?.dir && (asFolder || !opensFolder()) ? entry : null;
        return { path: e ? joinPath(listing.path, e.name, sep) : listing.path, dir: listing.path, name: e ? e.name : '', isDir: true, exists: true, info: dirInfo(e) };
      }
      let name = nameInput.value.trim();
      if (entry && !entry.dir && (mode === 'open' || !name)) name = entry.name;
      if (!name) return { path: '', dir: listing.path, name: '', isDir: false, exists: false, info: {} };
      if (mode !== 'open' && !entryOf(name)) {
        // Un nom saisi sans extension prend celle de la sorte de fichiers choisie.
        const ext = filterExtension(filters[filterIndex]);
        if (ext && !/\.[^.\\/]+$/.test(name)) name += '.' + ext;
      }
      const hit = entryOf(name);
      return { path: joinPath(listing.path, name, sep), dir: listing.path, name, isDir: !!hit?.dir, exists: !!hit, info: {} };
    }

    // Le bouton qui valide ouvre d'abord le dossier sélectionné quand ce dossier n'est pas, lui, ce qu'on choisit :
    // toujours pour un fichier, et pour un dossier quand on y cherche autre chose (un projet à importer).
    function opensFolder() {
      const entry = chosenEntry();
      if (!entry?.dir) return false;
      if (!folderMode || creating) return true;
      return opts.accepts ? !opts.accepts({ ...entry, path: joinPath(listing.path, entry.name, sep) }) : false;
    }

    // typing : seul ce qui dépend du nom saisi est redessiné, sans toucher au champ.
    function drawFoot(typing = false) {
      const now = choice();
      if (!typing) {
        if (named) {
          const label = mode === 'any' ? 'Nom' : 'Nom du fichier';
          nameInput.setAttribute('aria-label', label);
          fill(nameLine, h('span', { class: 'fb-label' }, label), nameInput, filterSelect);
          nameLine.hidden = false;
          filterSelect.hidden = filters.length < 2;
          filterSelect.value = String(filterIndex);
        } else if (creating) {
          nameInput.setAttribute('aria-label', opts.create.label);
          fill(nameLine, h('span', { class: 'fb-label' }, opts.create.label), nameInput);
          nameLine.hidden = false;
        } else {
          nameLine.hidden = true;
        }
        // Les commandes de plus : la même, d'un dessin à l'autre, reste en place et garde le focus.
        const more = opts.extra?.(() => drawFoot()) ?? null;
        if (!(more && extraEl.childNodes.length === 1 && extraEl.firstChild === more)) fill(extraEl, more);
      }
      chosenLine.hidden = !(folderMode && !creating);
      if (!chosenLine.hidden) fill(chosenLine, h('span', { class: 'fb-label' }, 'Dossier choisi'), h('span', { class: 'fb-chosen-path' }, now?.path || ''));
      const text = now ? opts.note?.(now) : '';
      note.textContent = text || '';
      note.hidden = !text;
      const opens = opensFolder();
      btnOk.textContent = opens ? 'Ouvrir le dossier' : (opts.okLabel || 'Choisir');
      btnOk.classList.toggle('opens', opens);
      if (mode === 'any') btnHere.textContent = chosenEntry()?.dir ? `Choisir « ${selected} »` : 'Choisir ce dossier';
    }

    function draw() {
      drawBar();
      drawPlaces();
      drawCols();
      drawList();
      drawFoot();
    }

    // --- Sélectionner, ouvrir, valider ---

    function select(name) {
      selected = name;
      const entry = entryOf(name);
      // Le nom d'un fichier sélectionné s'écrit dans le champ ; un dossier n'y change rien.
      if (entry && !entry.dir && named) nameInput.value = name;
      fail('');
      markSelection();
      drawFoot();
    }

    function activate(entry) {
      if (entry.dir) {
        go(joinPath(listing.path, entry.name, sep)).then((ok) => ok && list.focus());
      } else if (!folderMode) {
        select(entry.name);
        accept(false);
      }
    }

    async function accept(asFolder) {
      if (!listing) return;
      fail('');
      // Un chemin saisi dans le champ du nom : on y va, et ce qui reste à dire se dit là-bas.
      const typedName = named ? nameInput.value.trim() : '';
      if (!asFolder && typedName && (isAbsolute(typedName, sep) || /[\\/]/.test(typedName)) && !chosenEntry()) {
        const target = isAbsolute(typedName, sep) ? typedName : joinPath(listing.path, typedName, sep);
        const probe = await disk.list(target, { marks: !!opts.marks, hidden }).catch(() => ({ ok: false }));
        if (closed) return;
        if (probe.ok) {
          // Un dossier : on l'ouvre. Un fichier : son dossier s'ouvre, lui est pris.
          nameInput.value = '';
          if ((await go(target)) && probe.file) await accept(false);
          return;
        }
        if (mode === 'open') {
          fail(`Introuvable : ${target}`);
          return;
        }
        // Un fichier à écrire dans un autre dossier : ce dossier doit exister.
        const parent = parentOf(target, sep);
        if (!parent || !(await go(parent))) return;
        nameInput.value = baseName(target);
        await accept(false);
        return;
      }
      if (!asFolder && opensFolder()) {
        await go(joinPath(listing.path, chosenEntry().name, sep));
        list.focus();
        return;
      }
      const now = choice(asFolder);
      if (creating) {
        const refusal = opts.create.validate?.(now.name, listing);
        if (refusal) {
          fail(refusal);
          nameInput.focus();
          return;
        }
      } else if (!folderMode && !asFolder) {
        if (!now.name) {
          fail(mode === 'open' ? 'Choisissez un fichier dans la liste, ou saisissez son nom.' : 'Saisissez le nom du fichier.');
          nameInput.focus();
          return;
        }
        if (now.isDir) {   // le nom saisi est celui d'un dossier : on l'ouvre
          nameInput.value = '';
          await go(now.path);
          return;
        }
        if (mode === 'open' && !now.exists) {
          // La liste peut dater, être tronquée, ou taire un fichier caché : c'est le disque qui tranche.
          const probe = await disk.list(now.path, { marks: false, hidden: true }).catch(() => ({ ok: false }));
          if (closed) return;
          if (probe.ok && !probe.file) {   // un dossier de ce nom
            nameInput.value = '';
            await go(now.path);
            return;
          }
          if (!probe.ok) {
            fail(`« ${now.name} » n'existe pas dans ce dossier.`);
            nameInput.focus();
            return;
          }
          now.exists = true;
        }
        if (/[<>:"|?*]/.test(now.name)) {
          fail('Caractères interdits dans un nom de fichier : < > : " | ? *');
          nameInput.focus();
          return;
        }
      }
      const refusal = opts.check?.(now);
      if (refusal) {
        fail(refusal);
        return;
      }
      // Ce que la boîte retient : parmi les dossiers récents, celui où l'on a choisi (ou le dossier choisi) ; et, pour
      // cet usage, d'où repartir — pour un dossier choisi, de celui qui le contient : on l'y retrouve.
      const picksFolder = now.isDir && !creating;
      const recent = picksFolder ? now.path : now.dir;
      const again = picksFolder && !now.name ? listing.parent || listing.path : now.dir;
      remember((m) => {
        m.recent = [recent, ...(Array.isArray(m.recent) ? m.recent : []).filter((p) => p !== recent)].slice(0, RECENT_MAX + 6);
        if (opts.purpose) m.last = { ...(m.last || {}), [opts.purpose]: again };
      });
      done(now);
    }

    // --- Nouveau dossier : une ligne de saisie en tête de liste ---

    function newFolderRow() {
      const input = h('input', { type: 'text', class: 'field fb-new-input', value: 'Nouveau dossier', spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Nom du nouveau dossier', 'data-key': 'fb-new-name' });
      const cancel = () => {
        if (!newFolder) return;
        newFolder = false;
        drawList();
      };
      const create = async () => {
        const name = input.value.trim();
        if (!name) return cancel();
        try {
          const made = await disk.mkdir(listing.path, name);
          newFolder = false;
          fail('');
          await go(listing.path, { select: made.name, keep: true });
          list.focus();
        } catch (err) {
          fail(err.message);
          input.focus();
        }
        return undefined;
      };
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          e.stopPropagation();
          create();
        }
      });
      return h('div', { class: 'fb-row dir fb-new-row' },
        h('span', { class: 'fb-c-name' }, icon('newFolder'), input,
          h('button', { type: 'button', class: 'mini', 'data-key': 'fb-new-create', onclick: create }, 'Créer'),
          h('button', { type: 'button', class: 'mini', 'data-key': 'fb-new-cancel', onclick: cancel }, 'Annuler')));
    }

    function askNewFolder() {
      if (!listing) return;
      newFolder = true;
      drawList();
      pane.scrollTop = 0;
      const input = list.querySelector('.fb-new-input');
      input.focus();
      input.select();
    }

    // --- Le clavier ---

    function moveSelection(delta, absolute = null) {
      const rows = shown.filter(selectable);
      if (!rows.length) return;
      const at = rows.findIndex((e) => e.name === selected);
      const next = absolute !== null ? absolute : at < 0 ? (delta > 0 ? 0 : rows.length - 1) : Math.max(0, Math.min(rows.length - 1, at + delta));
      select(rows[Math.max(0, Math.min(rows.length - 1, next))].name);
    }

    function listKey(e) {
      const mod = e.ctrlKey || e.metaKey || e.altKey;
      const letter = e.key.length === 1 && !mod && e.key !== ' ';
      if (!letter) typed = '';   // toute autre touche clôt la frappe d'un nom
      if (e.key === 'ArrowDown' && !mod) moveSelection(1);
      else if (e.key === 'ArrowUp' && !mod) moveSelection(-1);
      else if (e.key === 'PageDown') moveSelection(10);
      else if (e.key === 'PageUp') moveSelection(-10);
      else if (e.key === 'Home') moveSelection(0, 0);
      else if (e.key === 'End') moveSelection(0, shown.length);
      else if (e.key === 'Backspace' && !mod) up();
      else if (e.key === 'Enter') {
        const entry = chosenEntry();
        if (entry) activate(entry);
        else accept(false);
      } else if (letter) {
        // Taper le début d'un nom y saute ; une pause, et l'on repart d'une lettre.
        const now = Date.now();
        typed = now - typedAt > 800 ? e.key : typed + e.key;
        typedAt = now;
        const hit = shown.find((x) => selectable(x) && normalize(x.name).startsWith(normalize(typed)));
        if (hit) select(hit.name);
      } else return;
      e.preventDefault();
      e.stopPropagation();
    }
    list.addEventListener('keydown', (e) => {
      if (e.target === list) listKey(e);   // la saisie d'un nouveau dossier garde ses touches
    });

    // Dans la page d'un programme, une popup du diagramme s'ouvre par-dessus la boîte : le clavier est à elle tant qu'on n'y a pas
    // répondu. Dans l'éditeur, la sienne reste dans la face-avant, dessous.
    const covered = () => !!document.querySelector('body > .prog-back, dialog.filaire-boite[open]');

    // Les raccourcis de la boîte passent avant ceux de l'éditeur (F5 n'y exécute pas le projet).
    function onKey(e) {
      if (covered()) return;
      const mod = e.ctrlKey || e.metaKey;
      const key = e.key.toLowerCase();
      let used = true;
      if (e.key === 'Escape') {
        if (!pathInput.hidden) {
          showPath(false);
          list.focus();
        } else if (newFolder) {
          newFolder = false;
          drawList();
          list.focus();
        } else {
          done(null);
        }
      } else if (e.key === 'F5') reload();
      else if (e.altKey && e.key === 'ArrowUp') up();
      else if (e.altKey && e.key === 'ArrowLeft') step(back, forward);
      else if (e.altKey && e.key === 'ArrowRight') step(forward, back);
      else if ((mod && key === 'l') || e.key === 'F4') editPath();
      else if (mod && e.shiftKey && key === 'n' && disk.mkdir) askNewFolder();
      else used = false;
      if (used) {
        e.preventDefault();
        e.stopPropagation();
      } else if (!form.contains(document.activeElement) && e.key !== 'Tab') {
        // Un clic sur un texte de la boîte a laissé le clavier sans champ : il revient à la liste.
        list.focus();
        listKey(e);
      }
    }

    // Le clavier ne sort pas de la boîte : derrière elle, il écrirait dans l'éditeur.
    function onFocus(e) {
      if (!closed && !backdrop.contains(e.target) && !covered()) list.focus();
    }

    form.addEventListener('submit', (e) => {
      e.preventDefault();
      accept(false);
    });
    backdrop.addEventListener('pointerdown', (e) => {
      if (e.target === backdrop) done(null);
    });
    document.addEventListener('keydown', onKey, true);
    document.addEventListener('focusin', onFocus);
    (document.getElementById('overlays') || document.body).append(backdrop);
    if (named && opts.name) nameInput.value = opts.name;

    // --- L'ouverture : les emplacements, puis le premier dossier qui s'ouvre parmi ceux d'où partir ---
    (async () => {
      try {
        const info = await disk.places();
        sep = info.sep || '/';
        const rootName = (path) => (sep === '\\' ? path.replace(/\\$/, '') : 'Racine du disque');
        places = [...(opts.places || []), ...info.places.map((p) => ({ ...p, name: p.id === 'root' ? rootName(p.path) : PLACE_NAMES[p.id] || baseName(p.path) }))];
      } catch (err) {
        fail(err.message);
      }
      if (closed) return;
      // D'où partir : ce qu'on demande, le dernier dossier parcouru pour cet usage, puis ce que le serveur propose.
      const starts = [...new Set([opts.start, opts.purpose ? memory.last?.[opts.purpose] : null, opts.fallback].filter(Boolean)), ''];
      for (const path of starts) {
        if (await go(path, { keep: true })) break;
        if (closed) return;
      }
      fail('');
      if (!listing) fail('Impossible de lire le disque.');
      (mode === 'save' || creating ? nameInput : list).focus();
      if (mode === 'save' || creating) nameInput.select();
    })();
  });
}
