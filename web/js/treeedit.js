// treeedit.js — les branches dessinées d'un arbre, dans la fiche des deux éditeurs qui en posent : celui de la face-avant
// d'un VI (face.js) et celui d'une vue web (designer.js). La fiche en règle une à la fois, choisie dans la liste : son
// titre, son nom, si elle est grisée, si elle est ouverte au départ ; et de quoi en ajouter, les déplacer, les ranger l'une
// dans l'autre, en retirer. Le dessin est dans tree.js, et ses règles : chaque nom ne sert qu'une fois dans l'arbre, c'est
// celui que reçoit le diagramme.

import { h } from './util.js';
import { toast } from './dialogs.js';
import { field, textInput, select } from './fields.js';
import { isItemName } from './doc.js';
import { TREE_LINES, TREE_DEPTH, branchesOf, branchTitle } from './tree.js';

// Les branches d'un arbre qu'on vient de poser : de quoi voir ce qu'il fait.
export const firstBranches = () => [{ id: 'branche1', title: 'Branche 1', open: true, items: [{ id: 'branche2', title: 'Branche 2' }] }];

// Ce que règle de plus un élément qui prend la forme « kind » : celui qui devient un arbre a ses premières branches, sauf
// s'il en a déjà, ou une variable qui les donne.
export const formStart = (kind, props) => (kind === 'tree' && !branchesOf(props).length && !props?.more?.length ? { nodes: firstBranches() } : {});

// Les branches, à plat, dans l'ordre de l'arbre. Chacune : { b, level (son étage, à partir de 1), list (elle et ses
// voisines), k (son rang parmi elles), up (celle qui la contient, telle qu'elle est ici ; rien : elle est en haut) }.
export function allBranches(branches) {
  const out = [];
  const walk = (list, level, up) => list.forEach((b, k) => {
    const x = { b, level, list, k, up };
    out.push(x);
    walk(b.items, level + 1, x);
  });
  walk(branches, 1, null);
  return out;
}

// Combien d'étages une branche en a sous elle, elle comprise.
const depthOf = (b) => 1 + b.items.reduce((n, x) => Math.max(n, depthOf(x)), 0);

// Les branches telles qu'elles s'écrivent : ce qui ne règle rien n'est pas dit — « ouverte », d'une branche qui n'en
// contient aucune, non plus.
const written = (list) => list.map(({ items, ...b }) => {
  const out = { ...b };
  for (const key of ['title', 'dimmed', 'open']) if (!out[key] || (key === 'open' && !items.length)) delete out[key];
  return items.length ? { ...out, items: written(items) } : out;
});

function freeName(all) {
  const taken = new Set(all.map((x) => x.b.id));
  for (let k = 1; ; k++) {
    if (!taken.has('branche' + k)) return 'branche' + k;
  }
}

// Les champs des branches, pour la fiche d'un arbre. it : l'élément ; set(retouche) le règle ; prefix : le début du nom de
// chaque champ ; again() redessine la fiche ; shown : le nom de la branche qu'elle règle, et pick(nom), pour en régler une
// autre ; sheet : ce que l'éditeur appelle sa feuille.
export function branchFields(it, { set, prefix, again, shown, pick, sheet }) {
  const p = `${prefix}-node`;
  const now = allBranches(branchesOf(it.props));
  const at = now.find((x) => x.b.id === shown) || now[0] || null;
  const b = at?.b;

  // Un geste : fn reçoit une copie des branches, à plat, et celle qu'on règle ; elle change la copie en place, et rend le
  // nom de la branche à régler ensuite — rien : il n'y a rien à faire.
  const edit = (fn) => {
    const list = structuredClone(branchesOf(it.props));
    const all = allBranches(list);
    const next = fn(all, all.find((x) => x.b.id === b?.id) || null, list);
    if (next === undefined) return;
    pick(next);
    set({ nodes: list.length ? written(list) : null });
  };
  const full = (all) => {
    if (all.length < TREE_LINES) return false;
    toast(`Un arbre a ${TREE_LINES} branches au plus.`, 'error');
    return true;
  };
  const tooDeep = () => toast(`Un arbre a ${TREE_DEPTH} étages au plus.`, 'error');
  const fresh = (all) => {
    const id = freeName(all);
    return { id, title: `Branche ${id.slice(7)}`, items: [] };
  };
  const add = (inside) => edit((all, x, list) => {
    if (full(all)) return undefined;
    const made = fresh(all);
    if (!x) list.push(made);
    else if (!inside) x.list.splice(x.k + 1, 0, made);
    else if (x.level >= TREE_DEPTH) return tooDeep();
    else {
      x.b.items.push(made);
      x.b.open = true;
    }
    return made.id;
  });
  const move = (by) => edit((all, x) => {
    if (!x || x.k + by < 0 || x.k + by >= x.list.length) return undefined;
    x.list.splice(x.k + by, 0, ...x.list.splice(x.k, 1));
    return x.b.id;
  });
  // La ranger dans la branche au-dessus d'elle ; la sortir de celle qui la contient, juste après elle.
  const indent = () => edit((all, x) => {
    if (!x || !x.k) return undefined;
    if (x.level + depthOf(x.b) > TREE_DEPTH) return tooDeep();
    const above = x.list[x.k - 1];
    above.items.push(...x.list.splice(x.k, 1));
    above.open = true;
    return x.b.id;
  });
  const outdent = () => edit((all, x) => {
    if (!x?.up) return undefined;
    x.up.list.splice(x.up.k + 1, 0, ...x.list.splice(x.k, 1));
    return x.b.id;
  });
  const remove = () => edit((all, x) => {
    if (!x) return undefined;
    x.list.splice(x.k, 1);
    return (x.list[Math.min(x.k, x.list.length - 1)] || x.up?.b)?.id ?? '';
  });
  const change = (patch) => edit((all, x) => {
    if (!x) return undefined;
    Object.assign(x.b, patch);
    return x.b.id;
  });
  const rename = (said) => {
    const name = said.trim();
    const problem = !isItemName(name)
      ? 'Un nom de branche : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».'
      : now.some((x) => x !== at && x.b.id === name) ? `Dans cet arbre, une autre branche porte déjà le nom « ${name} ».` : '';
    if (problem) {
      toast(problem, 'error');
      again();   // le champ reprend le nom de la branche
    } else change({ id: name });
  };

  const pad = (level) => '\u00a0\u00a0\u00a0\u00a0'.repeat(level - 1);
  const said = now.length ? `${now.length} branche${now.length > 1 ? 's' : ''}, sur ${TREE_DEPTH} étages au plus. ${sheet} cerne celle qu'on règle ici ; un clic sur une autre, dans l'arbre choisi, la règle.`
    : 'Il n\'a aucune branche : « + Branche » en ajoute une.';
  const button = (key, text, title, off, onclick, cls = null) => h('button', { type: 'button', class: cls, 'data-key': `${p}-${key}`, title, disabled: off ? true : null, onclick }, text);
  return [
    h('p', { class: 'insp-hint', 'data-key': `${p}-count` }, said),
    at ? field('Branche', select(`${p}-at`, b.id, now.map((x) => [x.b.id, pad(x.level) + branchTitle(x.b)]), (v) => {
      pick(v);
      again();
    }), 'La branche que règlent les champs qui suivent.') : null,
    at ? field('Titre', textInput(`${p}-title`, b.title ?? '', (v) => change({ title: v.trim() })), 'Écrit dans l\'arbre ; vide : son nom.') : null,
    at ? field('Nom', textInput(`${p}-id`, b.id, rename),
      it.control ? 'Ce que le diagramme reçoit quand on choisit cette branche. Chaque nom ne sert qu\'une fois dans l\'arbre.'
        : 'Ce que le diagramme écrit pour montrer cette branche. Chaque nom ne sert qu\'une fois dans l\'arbre.') : null,
    at && it.control ? field('Grisée', select(`${p}-dimmed`, b.dimmed === true ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => change({ dimmed: v === '1' })),
      'Grisée, elle se voit et ne se choisit pas ; celles qu\'elle contient, si.') : null,
    at && b.items.length && it.props?.unfolded !== true ? field('Ouverte au départ', select(`${p}-open`, b.open === true ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => change({ open: v === '1' })),
      'Les branches qu\'elle contient se voient dès l\'ouverture de la fenêtre.') : null,
    h('div', { class: 'insp-actions' },
      button('add', '+ Branche', 'Ajouter une branche après celle-ci, au même étage', false, () => add(false)),
      button('child', '+ Sous-branche', 'Ajouter une branche dans celle-ci', !at, () => add(true)),
      button('del', 'Supprimer', 'Retirer cette branche, et celles qu\'elle contient', !at, remove, 'danger')),
    h('div', { class: 'insp-actions' },
      button('up', 'Monter', 'Déplacer cette branche vers le haut, parmi ses voisines', !at || !at.k, () => move(-1)),
      button('down', 'Descendre', 'Déplacer cette branche vers le bas, parmi ses voisines', !at || at.k === at.list.length - 1, () => move(1)),
      button('in', 'Ranger dedans', 'La ranger dans la branche au-dessus d\'elle', !at || !at.k, indent),
      button('out', 'Sortir', 'La sortir de la branche qui la contient', !at?.up, outdent)),
  ];
}
