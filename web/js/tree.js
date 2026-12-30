// tree.js — l'arbre d'une feuille : des branches, chacune avec les siennes, qu'on ouvre et qu'on referme, et dont une est
// choisie.
//
// Il montre un texte : le nom de la branche choisie. Une commande : on la choisit dans l'arbre, et le diagramme lit son
// nom. Un indicateur : c'est le diagramme qui la nomme, et l'arbre s'ouvre jusqu'à elle ; on ne fait qu'y ouvrir et
// refermer des branches. Ses branches viennent de sa fiche (« nodes » : un nom et un titre chacune, et ses propres
// branches), ou en marche d'un tableau de textes (« more »), une branche par texte, dont il est le chemin : « Moteur/Vitesse »
// est la branche « Vitesse » de la branche « Moteur ».
//
// Deux parties, comme table.js. La première ne touche pas à la page : ce que sont les branches, les lignes qu'on en voit
// — tests/editeur.test.mjs l'essaie sous Node. La seconde les dessine (createTree), et ne dessine que les lignes qu'on voit.
//
// Comme elements.js, il fait partie de la page d'un programme à IHM : il n'importe rien du reste de l'éditeur.

import { h, clamp } from './util.js';
import { lineHeight } from './table.js';

// ------------------------------------------------------------------------------------------------------------------
// Ses branches
// ------------------------------------------------------------------------------------------------------------------

// Ce qu'une fiche dessine au plus : tant de branches en tout, sur tant d'étages (kMaxTreeLines et kMaxTreeDepth,
// src/view.cpp). Un tableau de textes n'a pas de limite.
export const TREE_LINES = 500;
export const TREE_DEPTH = 8;
// Ce qui sépare, dans un texte, une branche de celle qui la contient, quand la fiche ne dit rien (« sep »).
export const SEPARATOR = '/';
// Les étages que donne un chemin au plus : un texte qui n'en est pas un — des milliers de « / » — ne fait qu'une branche.
export const PATH_DEPTH = 64;

// Les branches dessinées d'un arbre (« nodes »), telles que le cœur les garde (readTrees, src/view.cpp) : celles qui ont
// un nom, chacun une fois dans l'arbre — la première venue, en lisant de haut en bas —, chacune avec les siennes
// (« items »). Celles d'un étage de trop n'en sont pas.
export function branchesOf(item) {
  const seen = new Set();
  const read = (list, depth) => {
    const out = [];
    for (const b of Array.isArray(list) ? list : []) {
      if (!b || typeof b !== 'object' || typeof b.id !== 'string' || !b.id || seen.has(b.id)) continue;
      seen.add(b.id);
      out.push({ ...b, items: depth < TREE_DEPTH ? read(b.items, depth + 1) : [] });
    }
    return out;
  };
  return read(item?.nodes, 1);
}

// Ce qu'on lit d'une branche : son titre, à défaut son nom.
export const branchTitle = (b) => (typeof b?.title === 'string' && b.title.trim() ? b.title.trim() : b?.id || '');

// Les morceaux d'un chemin : les blancs autour d'un morceau n'en sont pas, un morceau vide n'est pas une branche. Trop
// long, il garde sa fin entière dans son dernier morceau.
function partsOf(text, sep) {
  const parts = String(text ?? '').split(sep).map((part) => part.trim()).filter(Boolean);
  return parts.length > PATH_DEPTH ? [...parts.slice(0, PATH_DEPTH - 1), parts.slice(PATH_DEPTH - 1).join(sep)] : parts;
}

// Les branches que donne un tableau de textes, un chemin par branche. Le nom d'une branche est son texte, tel que le
// tableau l'écrit : c'est celui que le diagramme reçoit. Celle qu'aucun texte ne nomme et qui en contient une a son chemin
// pour nom. Les branches d'une même branche sont dans l'ordre où le tableau les nomme d'abord ; un texte redit ne compte
// qu'une fois.
export function branchesFrom(texts, sep) {
  const cut = typeof sep === 'string' && sep ? sep : SEPARATOR;
  const top = { items: [] };
  const known = new Map();   // le chemin, morceau par morceau -> sa branche
  for (const text of Array.isArray(texts) ? texts : []) {
    const parts = partsOf(text, cut);
    let parent = top;
    let path = '';
    parts.forEach((title, k) => {
      path += '\n' + title;
      let b = known.get(path);
      if (!b) {
        b = { id: parts.slice(0, k + 1).join(cut), title, items: [], said: false };
        known.set(path, b);
        parent.items.push(b);
      }
      if (k === parts.length - 1 && !b.said) Object.assign(b, { id: String(text), said: true });
      parent = b;
    });
  }
  return top.items;
}

// Le chemin d'une branche depuis le haut de l'arbre, elle comprise : les branches à ouvrir pour la voir. id : son nom ;
// vide : aucune branche ne le porte.
export function chainTo(branches, id) {
  if (typeof id !== 'string' || !id) return [];
  for (const b of branches) {
    if (b.id === id) return [b];
    const below = chainTo(b.items, id);
    if (below.length) return [b, ...below];
  }
  return [];
}

// Les lignes qu'on voit d'un arbre, dans l'ordre : ses branches du haut, et celles de chaque branche ouverte
// (isOpen(branche)). Chacune : { b, level (son étage, à partir de 1), parent (le rang de la ligne qui la contient, ou −1),
// rank et count (la quantième de ses voisines, et combien elles sont), open }.
export function shownLines(branches, isOpen) {
  const out = [];
  const walk = (list, level, parent) => {
    list.forEach((b, k) => {
      const open = b.items.length > 0 && isOpen(b);
      const at = out.push({ b, level, parent, rank: k + 1, count: list.length, open }) - 1;
      if (open) walk(b.items, level + 1, at);
    });
  };
  walk(branches, 1, -1);
  return out;
}

// La ligne que cherche une frappe : la première, à partir de la ligne « from » et en rond, dont le titre commence par ces
// lettres — sans regarder ni les accents ni les majuscules ; −1 : aucune.
export function lineStarting(lines, from, letters) {
  const plain = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const wanted = plain(letters);
  for (let k = 0; k < lines.length; k++) {
    const at = (Math.max(0, from) + k) % lines.length;
    if (plain(branchTitle(lines[at].b)).startsWith(wanted)) return at;
  }
  return -1;
}

// ------------------------------------------------------------------------------------------------------------------
// Le dessin
// ------------------------------------------------------------------------------------------------------------------

let trees = 0;       // pour que l'identifiant d'une ligne soit le seul de sa page : les lecteurs d'écran suivent la ligne par là
const STEP = 16;     // le décalage d'un étage, en pixels
const TYPING = 700;  // au-delà de ce silence, en millisecondes, une lettre commence une autre recherche

// Le corps d'un arbre. spec et env : ceux de createElement (elements.js) ; env.more() dit la variable qui donne ses
// branches, s'il en a une. Rend { set, get, follows, mark } ; env.view garde, d'un dessin au suivant, les branches qu'on a
// ouvertes ou refermées, et le défilement.
//
// Une seule balise y prend le clavier, l'arbre : la touche Tab le passe d'un pas. Une ligne y a le repère du clavier ;
// dans une commande, y mener le repère choisit sa branche, comme dans une liste déroulante — sauf une branche grisée.
export function createTree(spec, env, body, root) {
  const { control, props } = spec;
  const uid = `fn${++trees}`;
  const lineH = lineHeight(props);
  const kept = env.view ? (env.view.tree ||= {}) : {};
  const turned = (kept.turned ||= new Map());   // les branches qu'on a ouvertes ou refermées : nom -> ouverte ?
  let value = '';                 // le nom de la branche choisie
  let branches = [];
  let given = false;              // une variable les donne
  let lines = [];                 // les lignes qu'on voit (shownLines)
  let revealed = null;            // la valeur jusqu'à laquelle l'arbre s'est ouvert
  let marked = null;              // dans un éditeur, la branche que règle sa fiche (mark)
  let way = new Set();            // et celles qui la contiennent
  const drawn = new Map();        // nom d'une branche -> sa ligne
  let typed = { letters: '', at: 0 };

  root.classList.add('fe-tall');
  const rows = h('div', { class: 'fn-lines', role: 'none' });
  const tree = h('div', { class: 'fe-list fe-tree', role: 'tree', tabindex: '0', 'aria-label': props.label || spec.name, 'aria-readonly': control ? null : 'true', style: `--fn-h: ${lineH}px` }, rows);
  body.append(tree);

  const isOpen = (b) => way.has(b.id) || (turned.get(b.id) ?? (props.unfolded === true || b.open === true));
  const lineOf = (id) => lines.findIndex((x) => x.b.id === id);

  function drawLine(k) {
    const { b, level, rank, count, open } = lines[k];
    let line = drawn.get(b.id);
    if (!line) {
      line = h('div', { class: 'fn-line', role: 'treeitem', id: `${uid}-${k}` }, h('span', { class: 'fn-mark' }), h('span', { class: 'fn-title' }));
      drawn.set(b.id, line);
      rows.append(line);
    }
    const has = b.items.length > 0;
    line.className = 'fn-line' + (has ? ' fn-branch' : '') + (open ? ' open' : '') + (b.dimmed === true ? ' fn-dimmed' : '') + (b.id === value ? ' on' : '') + (b.id === kept.at ? ' cur' : '')
      + (b.id === marked ? ' picked' : '');
    Object.assign(line.style, { top: k * lineH + 'px', paddingLeft: 4 + (level - 1) * STEP + 'px' });
    line.dataset.line = k;
    line.dataset.branch = b.id;
    line.id = `${uid}-${k}`;
    for (const [name, x] of [['aria-level', level], ['aria-posinset', rank], ['aria-setsize', count], ['aria-selected', b.id === value]]) line.setAttribute(name, String(x));
    if (has) line.setAttribute('aria-expanded', String(open));
    else line.removeAttribute('aria-expanded');
    if (b.dimmed === true) line.setAttribute('aria-disabled', 'true');
    else line.removeAttribute('aria-disabled');
    const title = branchTitle(b);
    if (line.lastElementChild.textContent !== title) line.lastElementChild.textContent = title;
  }

  // Redessine ce qu'on voit : les lignes sous la fenêtre de l'arbre, et deux de plus de chaque côté.
  function paint() {
    const tall = tree.clientHeight;
    if (!tall) return;                   // pas encore sur la page, ou dans un onglet caché
    const first = Math.max(0, Math.floor(tree.scrollTop / lineH) - 2);
    const last = Math.min(lines.length - 1, Math.ceil((tree.scrollTop + tall) / lineH) + 1);
    const seen = new Set();
    for (let k = first; k <= last; k++) seen.add(lines[k].b.id);
    for (const [id, line] of drawn) {
      if (seen.has(id)) continue;
      line.remove();
      drawn.delete(id);
    }
    for (let k = first; k <= last; k++) drawLine(k);
    const at = lineOf(kept.at);
    if (at >= first && at <= last) tree.setAttribute('aria-activedescendant', `${uid}-${at}`);
    else tree.removeAttribute('aria-activedescendant');
  }

  function unfold() {
    lines = shownLines(branches, isOpen);
    rows.style.height = lines.length * lineH + 'px';
    tree.querySelector(':scope > .fe-note')?.remove();
    if (!lines.length) tree.append(h('div', { class: 'fe-note' }, 'aucune branche'));
  }

  // Fait défiler jusqu'à ce qu'on voie une ligne.
  function show(k) {
    if (k < 0 || !tree.clientHeight) return;
    if (k * lineH < tree.scrollTop) tree.scrollTop = k * lineH;
    else if ((k + 1) * lineH > tree.scrollTop + tree.clientHeight) tree.scrollTop = (k + 1) * lineH - tree.clientHeight;
  }

  // La branche que nomme la valeur devient visible : l'arbre s'ouvre jusqu'à elle, une fois par valeur — on peut ensuite la
  // refermer. Rend vrai s'il s'est ouvert.
  function reveal() {
    if (revealed === value) return false;
    const chain = chainTo(branches, value);
    if (!chain.length) {
      revealed = null;                   // ses branches ne sont pas encore là : elles peuvent venir
      return false;
    }
    revealed = value;
    kept.at = value;
    for (const b of chain.slice(0, -1)) {
      if (!isOpen(b)) turned.set(b.id, true);
    }
    return true;
  }

  function refresh() {
    const from = env.more ? env.more()[0] : null;
    given = !!from;
    branches = given ? branchesFrom(from.value, props.sep) : branchesOf(props);
    const found = reveal();
    unfold();
    if (lineOf(kept.at) < 0) kept.at = lineOf(value) < 0 ? undefined : value;      // sa branche n'est plus là : il va sur la branche choisie
    if (found) show(lineOf(value));
    paint();
  }

  // Choisit la branche d'une ligne : le repère y va, et une commande la prend — sauf grisée.
  function choose(k) {
    if (!lines[k]) return;
    const { b } = lines[k];
    kept.at = b.id;
    show(k);
    if (control && b.dimmed !== true && b.id !== value) {
      value = b.id;
      revealed = value;
      paint();
      env.onInput?.({ value });
      return;
    }
    paint();
  }

  // Ouvre ou referme la branche d'une ligne. Le repère était dans ce qu'on referme : il vient sur elle.
  function turn(k, open = !lines[k]?.open) {
    const line = lines[k];
    if (!line || !line.b.items.length || line.open === open) return;
    turned.set(line.b.id, open);
    if (!open && chainTo(line.b.items, kept.at).length) kept.at = line.b.id;
    unfold();
    paint();
    tell(open ? 'open' : 'fold', [line]);
  }
  // Le programme l'apprend : « branche ouverte », « branche refermée », et leur nom, celui qu'elles donnent à la valeur.
  const tell = (event, some) => { if (some.length) env.onGesture?.(event, some.map(({ b }) => [-1, -1, b.id])); };

  // --- La souris ---

  const lineAt = (target) => {
    const line = target instanceof Element ? target.closest('.fn-line') : null;
    return line ? Number(line.dataset.line) : -1;
  };
  tree.addEventListener('click', (e) => {
    const k = lineAt(e.target);
    if (k < 0) return;
    if (e.target.closest('.fn-mark') && lines[k].b.items.length) turn(k);
    else choose(k);
  });
  tree.addEventListener('dblclick', (e) => {
    if (!e.target.closest?.('.fn-mark')) turn(lineAt(e.target));
  });
  // Une ligne plus étroite que son titre le dit en entier au passage de la souris.
  tree.addEventListener('pointerover', (e) => {
    const title = e.target instanceof Element ? e.target.closest('.fn-line')?.lastElementChild : null;
    if (!title) return;
    const cut = title.getBoundingClientRect().right > tree.getBoundingClientRect().right;
    if (cut) title.title = title.textContent;
    else title.removeAttribute('title');
  });
  tree.addEventListener('scroll', () => {
    kept.top = tree.scrollTop;
    paint();
  });

  // --- Le clavier ---

  tree.addEventListener('keydown', (e) => {
    if (!lines.length || ((e.ctrlKey || e.metaKey || e.altKey) && !['Home', 'End'].includes(e.key))) return;
    const at = lineOf(kept.at);
    const page = Math.max(1, Math.floor(tree.clientHeight / lineH) - 1);
    const go = (k) => choose(clamp(k, 0, lines.length - 1));
    const line = lines[at];
    const fresh = Date.now() - typed.at > TYPING;   // ce qu'on tape commence une autre recherche
    if (e.key === 'ArrowDown') go(at + 1);
    else if (e.key === 'ArrowUp') go(at < 0 ? 0 : at - 1);
    else if (e.key === 'PageDown') go(at + page);
    else if (e.key === 'PageUp') go(at - page);
    else if (e.key === 'Home') go(0);
    else if (e.key === 'End') go(lines.length - 1);
    else if (e.key === 'ArrowRight') {
      if (!line) go(0);
      else if (line.b.items.length && !line.open) turn(at, true);
      else if (line.open) go(at + 1);
    } else if (e.key === 'ArrowLeft') {
      if (line?.open) turn(at, false);
      else if (line && line.parent >= 0) go(line.parent);
    } else if (e.key === 'Enter' || (e.key === ' ' && fresh)) go(Math.max(0, at));
    else if (e.key === '*') {
      // Toutes ses voisines, ouvertes.
      const same = lines.filter((x) => x.b.items.length && x.parent === (line ? line.parent : -1));
      for (const x of same) turned.set(x.b.id, true);
      unfold();
      paint();
      tell('open', same.filter((x) => !x.open));
    } else if (e.key.length === 1) {
      // Des lettres : la branche dont le titre commence par elles. La même lettre, redite, va à la suivante.
      const letters = fresh || typed.letters === e.key ? e.key : typed.letters + e.key;
      typed = { letters, at: Date.now() };
      const found = lineStarting(lines, letters.length === 1 ? at + 1 : at, letters);
      if (found >= 0) choose(found);
    } else return;
    e.preventDefault();
    e.stopPropagation();
  });
  // Le clavier arrive sur l'arbre : le repère est sur la branche choisie, si on la voit, sinon sur la première.
  tree.addEventListener('focus', () => {
    if (lineOf(kept.at) >= 0 || !lines.length) return;
    kept.at = lines[Math.max(0, lineOf(value))].b.id;
    paint();
  });

  // --- Sa taille ---

  // À sa première place sur la page, il montre la branche choisie, ou retrouve le défilement qu'il avait ; ensuite, il suit
  // la taille qu'on lui donne — celle d'un onglet qu'on montre compris.
  let placed = false;
  new ResizeObserver(() => {
    if (!placed && tree.clientHeight) {
      placed = true;
      if (kept.top === undefined) show(lineOf(value));
      else tree.scrollTop = kept.top;
    }
    paint();
  }).observe(tree);

  refresh();
  return {
    set(v) {
      value = typeof v === 'string' ? v : '';
      refresh();
    },
    get: () => value,
    follows: true,
    // Sur la feuille d'un éditeur : cerne la branche que règle sa fiche — '' : la première ; null : aucune, comme celles
    // que donne une variable —, et ouvre l'arbre jusqu'à elle, le temps qu'on la règle.
    mark(id) {
      const none = id === null || given;
      const chain = none ? [] : chainTo(branches, id);
      const aim = none ? null : (chain.at(-1) || branches[0])?.id ?? null;
      if (aim === marked) return;
      marked = aim;
      way = new Set(chain.slice(0, -1).map((b) => b.id));
      unfold();
      show(lineOf(marked));
      paint();
    },
  };
}
