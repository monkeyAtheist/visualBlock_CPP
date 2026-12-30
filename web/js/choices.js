// choices.js — les valeurs qu'attend une entrée (0.14), pour les proposer à la constante qu'on y câble.
//
// Une entrée attend des valeurs quand elles sont connues d'avance. Le sélecteur d'une condition attend
// celles de ses cas. L'entrée d'un sous-VI attend celles que le cœur a trouvées dans ce sous-VI : les cas
// des conditions dont elle pilote le sélecteur, de près ou de loin (voir expectedValues, analysis.cpp).
// L'entrée d'un bloc attend celles que sa définition déclare (« values »). Un tunnel d'entrée attend ce
// qu'attendent, dans les cadres, les broches qu'il alimente.
//
// Ce n'est qu'une aide à la saisie : une constante peut toujours prendre une autre valeur, que la
// condition enverra à son cas par défaut.

import { isStructure } from './structures.js';
import { blockInputs } from './blocks.js';
import { splitType, isIntBase, clampInt, enumValues } from './types.js';

const MAX_DEPTH = 32;

// Une valeur attendue convient-elle à une constante de ce type ? Une chaîne pour une chaîne, un nombre
// pour un flottant, un entier pour un entier, s'il tient dans son type (0.39). Rien pour un booléen (deux
// valeurs, déjà sous la main) ni pour un tableau. Pour une énumération (0.39), l'identifiant de l'une de ses
// valeurs : ce que portent les cas d'une condition qui aiguille sur elle.
export function fitsType(type, value) {
  const { base, rank } = splitType(type);
  if (rank) return false;
  const values = enumValues(type);
  if (values) return values.some((v) => v.id === value);
  if (base === 'string') return typeof value === 'string';
  if (isIntBase(base)) return Number.isInteger(value) && clampInt(base, value) === value;
  if (base === 'f64' || base === 'f32') return typeof value === 'number' && Number.isFinite(value);
  return false;
}

// Les valeurs d'une liste, sans doublon, dans l'ordre de leur première apparition.
function unique(values) {
  const seen = new Set();
  return values.filter((v) => {
    const key = typeof v + ':' + v;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

// Valeurs attendues par l'entrée pin du nœud nodeId, vue de dehors. ctx : contexte du dessin (blocs du
// projet et analyse, voir context() dans diagram.js).
export function expectedAt(doc, ctx, nodeId, pin, depth = 0) {
  const node = doc.node(nodeId);
  if (!node || depth > MAX_DEPTH) return [];
  if (node.type === 'case' && pin === 'sel') return unique((node.frames || []).flatMap((f) => f.values || []));
  if (node.type === 'subvi') {
    const input = (ctx.analysis?.vis?.[node.props?.vi]?.interface?.inputs || []).find((t) => t.id === pin);
    // L'ID d'un élément de l'IHM (format 54), que ce sous-VI vise : les noms auxquels répondent les IHM du projet.
    return [...(input?.values || []), ...(input?.ihm ? ctx.analysis?.ihm?.names || [] : [])];
  }
  if (isStructure(node)) {
    const tunnel = node.tunnels?.find((t) => t.id === pin);
    if (!tunnel || tunnel.kind !== 'in' || tunnel.mode === 'index') return [];
    const found = [];
    for (const frame of node.frames || []) {
      for (const w of frame.wires) {
        if (w.from[0] === node.id && w.from[1] === pin && w.to[0] !== node.id) found.push(...expectedAt(doc, ctx, w.to[0], w.to[1], depth + 1));
      }
    }
    return unique(found);
  }
  // « Propriétés » d'un élément de l'IHM (format 47) : l'écriture d'un choix attend ses valeurs, celle d'une couleur
  // les noms de la table. Et son entrée « ID », comme celle de « Méthode » (format 54), les noms de l'IHM.
  if (node.type === 'ihmprop' || node.type === 'ihmcall') return ctx.ihm?.(node)?.inputs.find((p) => p.id === pin)?.values || [];
  const def = ctx.blocks?.byId?.get(node.type);
  if (!def) return [];
  const values = blockInputs(def, node.props || {}).find((p) => p.id === pin)?.values;
  return Array.isArray(values) ? unique(values) : [];
}

// Valeurs à proposer pour la constante node, de type type : celles qu'attendent les entrées où sa sortie
// est câblée, du type de la constante.
export function constantChoices(doc, ctx, node, type) {
  const entry = doc.entry(node.id);
  if (!entry || splitType(type).rank) return [];
  const found = [];
  for (const w of entry.diagram.wires) {
    // Vers la face intérieure de la structure qui la contient : un tunnel de sortie, qui n'attend rien.
    if (w.from[0] === node.id && w.to[0] !== entry.owner?.id) found.push(...expectedAt(doc, ctx, w.to[0], w.to[1]));
  }
  return unique(found).filter((v) => fitsType(type, v));
}
