// paths.js — les entrées qui attendent un chemin du disque, pour offrir de le parcourir à ce qui les nourrit : une
// constante, une variable, la commande d'une variable sur la face-avant.
//
// Une entrée attend un chemin quand on le sait d'avance. L'entrée d'un bloc le dit dans sa définition : « path » vaut
// « open » (un fichier qui existe), « save » (un fichier à écrire), « folder » (un dossier) ou « any » (un fichier ou un
// dossier, qu'il existe ou non), et « files » nomme les sortes de fichiers proposées (« Images|*.png;*.jpg »). L'entrée
// d'un sous-VI attend ce que le cœur a trouvé dans ce sous-VI (expectedValues, analysis.cpp). Un tunnel d'entrée attend
// ce qu'attendent, dans les cadres, les broches qu'il alimente. La valeur se suit ainsi jusqu'aux entrées, pas à travers
// un calcul : ce qu'un bloc en fait n'est plus elle.
//
// Ce n'est qu'une aide à la saisie : la valeur reste une chaîne, que l'on peut toujours écrire à la main.
//
// Ce module ne touche ni à la page ni au serveur : la boîte qui fait choisir est dans pathpick.js.

import { isStructure } from './structures.js';
import { blockInputs } from './blocks.js';

const MAX_DEPTH = 32;
export const PATH_KINDS = ['open', 'save', 'folder', 'any'];

// Ce qu'attend la valeur qui nourrit deux entrées à la fois : le chemin qui convient à l'une et à l'autre. Un fichier à
// lire et un fichier à écrire : un fichier à écrire, qui peut exister ; un dossier et un fichier : l'un ou l'autre.
// Comme mergePathKinds (blocks.cpp).
export function mergeKinds(a, b) {
  if (!a || a === b) return b || '';
  if (!b) return a;
  if (a === 'folder' || b === 'folder' || a === 'any' || b === 'any') return 'any';
  return 'save';
}

// Ce qu'attend une entrée : { kind, files, where }, ou null si ce n'est pas un chemin. files : les sortes de fichiers,
// telles que le catalogue les écrit ; where : les entrées pour qui l'on choisit, [{ pin, block }].
const wish = (kind, files, pin, block) => (PATH_KINDS.includes(kind)
  ? { kind, files: [].concat(files || []).filter((f) => typeof f === 'string'), where: [{ pin, block }] } : null);

export function mergeWishes(a, b) {
  if (!a || !b) return a || b || null;
  const where = [...a.where];
  for (const w of b.where) {
    if (!where.some((x) => x.pin === w.pin && x.block === w.block)) where.push(w);
  }
  return { kind: mergeKinds(a.kind, b.kind), files: [...new Set([...a.files, ...b.files])], where };
}

// Le chemin qu'attend l'entrée pin du nœud nodeId, vue de dehors. ctx : contexte du dessin (blocs du projet et analyse,
// voir context() dans diagram.js).
export function pathAt(doc, ctx, nodeId, pin, depth = 0) {
  const node = doc.node(nodeId);
  if (!node || depth > MAX_DEPTH) return null;
  if (node.type === 'subvi') {
    const input = (ctx.analysis?.vis?.[node.props?.vi]?.interface?.inputs || []).find((t) => t.id === pin);
    return input ? wish(input.path, input.files, input.name, node.props.vi) : null;
  }
  if (isStructure(node)) {
    const tunnel = node.tunnels?.find((t) => t.id === pin);
    if (!tunnel || tunnel.kind !== 'in' || tunnel.mode === 'index') return null;
    let found = null;
    for (const frame of node.frames || []) {
      for (const w of frame.wires) {
        if (w.from[0] === node.id && w.from[1] === pin && w.to[0] !== node.id) found = mergeWishes(found, pathAt(doc, ctx, w.to[0], w.to[1], depth + 1));
      }
    }
    return found;
  }
  const def = ctx.blocks?.byId?.get(node.type);
  if (!def) return null;
  const input = blockInputs(def, node.props || {}).find((p) => p.id === pin);
  return input && input.type === 'string' ? wish(input.path, input.files, input.name, def.name) : null;
}

// Le chemin qu'attendent les entrées où la sortie d'un nœud est câblée — une constante, la lecture d'une variable.
export function sourcePath(doc, ctx, node, pin = 'out') {
  const entry = doc.entry(node.id);
  if (!entry) return null;
  let found = null;
  for (const w of entry.diagram.wires) {
    // Vers la face intérieure de la structure qui le contient : un tunnel de sortie, qui n'attend rien.
    if (w.from[0] === node.id && w.from[1] === pin && w.to[0] !== entry.owner?.id) found = mergeWishes(found, pathAt(doc, ctx, w.to[0], w.to[1]));
  }
  return found;
}

// Le chemin qu'est la valeur d'une variable du VI : ce qu'attendent, ensemble, toutes les entrées que nourrissent ses
// lectures. null si aucune n'attend un chemin. À qui appelle de s'assurer que la variable est une chaîne.
export function variablePath(doc, ctx, varId) {
  if (!doc.variable(varId)) return null;
  let found = null;
  for (const node of doc.accesses(varId)) {
    if (node.props.access !== 'write') found = mergeWishes(found, sourcePath(doc, ctx, node));
  }
  return found;
}

// Ce qu'on attend, en une phrase : « Un fichier existant, pour l'entrée « chemin » de « Lire un fichier texte ». »
const KIND_NAMES = { open: 'Un fichier existant', save: 'Un fichier à écrire', folder: 'Un dossier', any: 'Un fichier ou un dossier' };
export const wishSentence = (found) => (found ? `${KIND_NAMES[found.kind] || KIND_NAMES.any}, ${wishText(found)}.` : '');

// Des sortes de fichiers écrites comme on les pense, « csv, txt », deviennent ce que lisent les boîtes : « *.csv;*.txt ». Un nom
// entier (« config.ini »), un motif restent tels quels, et les noms des sortes aussi (« Mesures|csv » : « Mesures|*.csv »).
export const patternsText = (text) => text.split('|').map((part, k, all) => (k % 2 === 0 && k + 1 < all.length ? part.trim()
  : part.split(/[;,]/).map((p) => p.trim()).filter(Boolean).map((p) => (/[*?]|[^.]\./.test(p) ? p : '*.' + p.replace(/^\./, ''))).join(';'))).join('|');

// Pour qui l'on choisit, en une ligne : « pour l'entrée « chemin » de « Lire un fichier texte » ».
export function wishText(found) {
  const where = found?.where || [];
  if (!where.length) return '';
  const one = (w) => `« ${w.pin} » de « ${w.block} »`;
  if (where.length === 1) return `pour l'entrée ${one(where[0])}`;
  if (where.length === 2) return `pour les entrées ${one(where[0])} et ${one(where[1])}`;
  return `pour ${where.length} entrées, dont ${one(where[0])}`;
}
