// catalog.js — tout ce qu'on peut poser sur un diagramme : variables, structures, sous-VI du projet, blocs.
// Sert à la palette et au menu de pose ouvert par un clic droit sur la feuille.
//
// Chaque élément dit où il se range : `group` est sa section dans la palette, `family` sa famille dans
// le menu de pose (les variables existantes y sont un sous-groupe des variables), `sub` son sous-groupe
// dans la famille, s'il en a un. Pour un bloc, la famille est sa catégorie et le sous-groupe son champ
// « group », que la bibliothèque déclare ou non.

import { proj, projectInfo } from './store.js';
import { typeAbbr, baseOf, rankOf, isConcrete } from './types.js';
import { STRUCT } from './structures.js';

const STRUCT_SYMBOL = { while: '↻', for: 'N', case: '?', sequence: '»', disable: '//', timed: '◷', try: '!' };
const STRUCT_SUB = { while: 'Boucles', for: 'Boucles', timed: 'Boucles', case: 'Exécution', sequence: 'Exécution', try: 'Exécution', disable: 'Exécution' };
export const SCOPE_SYMBOL = { local: 'x', in: '⇥', out: '↦', inout: '⇸', global: '⊕', const: '⊜' };

function chip(block) {
  if (block.style === 'const') {
    // Une constante porte l'abréviation de son type ; pour un tableau, des crochets à sa couleur.
    const type = block.outputs?.[0]?.type;
    return rankOf(type) ? '[ ]' : typeAbbr(type);
  }
  if (block.symbol) return block.symbol;
  return 'ƒ';
}

// Ce que dit d'un bloc sans description la simple liste de ses broches : « x, y → x + y ».
function signature(block) {
  const ins = (block.inputs || []).map((p) => p.name).join(', ');
  const outs = (block.outputs || []).map((p) => p.name).join(', ');
  if (!ins && !outs) return '';
  return (ins || '—') + ' → ' + (outs || '—');
}

// Variables à créer, puis celles qui existent déjà (celles du VI et les globales du projet) : en
// poser une donne un accès de plus. Les globales, elles, se déclarent sur leur page du projet.
function variables(doc) {
  const items = [
    {
      group: 'Variables', family: 'Variables', sub: 'Créer', label: 'Variable', symbol: SCOPE_SYMBOL.local, type: 'var', props: { access: 'write', scope: 'local' },
      description: 'Nouvelle variable locale : une valeur que l\'on écrit à un endroit du diagramme et que l\'on lit à un autre, sans fil entre les deux.',
    },
    {
      group: 'Variables', family: 'Variables', sub: 'Créer', label: 'Entrée du VI', symbol: SCOPE_SYMBOL.in, type: 'var', props: { access: 'read', scope: 'in' }, tone: 'f64',
      description: 'Nouvelle variable fournie par le VI appelant. Dans le VI principal, sa valeur initiale peut être remplacée en ligne de commande.',
    },
    {
      group: 'Variables', family: 'Variables', sub: 'Créer', label: 'Sortie du VI', symbol: SCOPE_SYMBOL.out, type: 'var', props: { access: 'write', scope: 'out' },
      description: 'Nouvelle variable rendue au VI appelant. Les sorties du VI principal sont affichées à la fin de l\'exécution.',
    },
    {
      group: 'Variables', family: 'Variables', sub: 'Créer', label: 'Entrée et sortie du VI', symbol: SCOPE_SYMBOL.inout, glyph: 'inout',
      type: 'var', props: { access: 'read', scope: 'inout' }, tone: 'f64', keywords: 'référence entrée-sortie inout in out modifier rendre',
      description: 'Nouvelle variable fournie par le VI appelant et qui lui est rendue : l\'appel la reçoit à gauche et la redonne à droite, telle que le VI l\'a laissée. Le C++ la passe par référence.',
    },
  ];
  if (!doc) return items;
  const resolved = proj(doc.project).analysis?.vis?.[doc.name]?.vars || {};
  const scopeWords = { local: 'variable locale', in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', global: 'variable globale du projet' };
  for (const v of doc.allVariables()) {
    const type = isConcrete(v.type) ? v.type : resolved[v.id]?.type;
    items.push({
      group: 'Variables existantes', family: 'Variables', sub: 'Variables existantes', label: v.name, symbol: SCOPE_SYMBOL[v.const ? 'const' : v.scope], type: 'var',
      glyph: v.scope === 'global' ? (v.const ? 'const' : 'global') : v.scope === 'inout' ? 'inout' : null,   // dessiné : voir scopeGlyph
      props: { var: v.id, access: v.scope === 'out' ? 'write' : 'read' },
      tone: isConcrete(type) ? baseOf(type) : null,
      description: `Nouvel accès à « ${v.name} », ${v.const ? 'constante du projet' : scopeWords[v.scope]}.`,
    });
  }
  return items;
}

export function catalog(doc) {
  const items = variables(doc);
  for (const [type, def] of Object.entries(STRUCT)) {
    items.push({
      group: 'Structures', family: 'Structures', sub: STRUCT_SUB[type], label: def.title, symbol: STRUCT_SYMBOL[type], type, props: {},
      description: def.description, keywords: def.keywords,
    });
  }
  items.push({
    group: 'Structures', family: 'Structures', sub: 'Code', label: 'Nœud de code C++', symbol: '{ }', type: 'code', props: {},
    description: 'Un bloc dont on écrit le corps en C++. Ses broches sont des variables du code : les entrées à gauche, les sorties à droite. Une erreur du compilateur revient sur la ligne fautive.',
    keywords: 'code c++ cpp texte formule script fonction écrire programmer',
  });
  items.push({
    group: 'Structures', family: 'Structures', sub: 'Annotation', label: 'Commentaire', symbol: '¶', type: 'comment', props: {},
    description: 'Texte libre sur le diagramme, sans effet sur le code généré.',
  });
  if (!doc) return items;

  for (const vi of projectInfo(doc.project)?.vis || []) {
    if (vi === doc.name) continue;
    items.push({
      group: 'Sous-VI', family: 'Sous-VI', label: vi, symbol: '▣', type: 'subvi', props: { vi },
      description: `Appelle le VI « ${vi} » de ce projet.`,
    });
  }

  const blocks = proj(doc.project).blocks;
  for (const category of blocks?.categories || []) {
    for (const b of blocks.list) {
      if (b.category !== category) continue;
      items.push({
        group: category, family: category, sub: b.group || null, label: b.name, symbol: chip(b), type: b.id, props: {},
        tone: b.style === 'const' ? baseOf(b.outputs?.[0]?.type) : null,
        description: b.description || signature(b),
        keywords: b.keywords,   // mots sous lesquels le bloc se trouve aussi dans la recherche
        library: b.library,
      });
    }
  }
  return items;
}
