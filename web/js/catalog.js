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
import { ARG_NODES } from './geometry.js';
import { FORMAT_NODES } from './formats.js';
import { visibleMacros } from './macrolist.js';

const STRUCT_SYMBOL = { while: '↻', for: 'N', case: '?', sequence: '»', disable: '//', timed: '◷', try: '!' };
const STRUCT_SUB = { while: 'Boucles', for: 'Boucles', timed: 'Boucles', case: 'Exécution', sequence: 'Exécution', try: 'Exécution', disable: 'Exécution' };
export const SCOPE_SYMBOL = { local: 'x', in: '⇥', out: '↦', inout: '⇸', global: '⊕', const: '⊜' };

function chip(block) {
  if (block.style === 'const') {
    // Une constante porte l'abréviation de son type ; pour un tableau, des crochets à sa couleur.
    const type = block.outputs?.[0]?.type;
    return rankOf(type) ? '[ ]' : typeAbbr(type);
  }
  // « chip » (0.23) : une forme courte du symbole, pour la pastille, quand le symbole n'y tiendrait pas.
  if (block.chip) return block.chip;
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
  // Arguments de l'entrée et de la sortie répétables du VI (0.22).
  const ARG_SYMBOL = { argcount: '#', argnext: '›', argwrite: '»' };
  for (const [type, a] of Object.entries(ARG_NODES)) {
    items.push({
      group: 'Variables', family: 'Variables', sub: 'Arguments', label: a.title, symbol: ARG_SYMBOL[type], type, props: {},
      description: a.description, keywords: 'variadique arguments va_arg va_list sizeof liste variable entrée répétable sortie répétable printf scanf',
    });
  }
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
  // Compilation conditionnelle (0.28) : une désactivation « selon une condition », posée avec sa
  // directive ; la macro testée, ou la condition, se saisit aussitôt.
  for (const [ask, label, symbol, description, keywords] of [
    ['ifdef', '#ifdef', '#?', 'Deux cadres : le cadre Actif est compilé si une macro est définie (#ifdef), le cadre Inactif sinon (#else). '
      + 'Une macro du projet, du VI, ou FL_DEBUG, défini en mode Débogage.', 'ifdef défini macro define compilation conditionnelle préprocesseur simulation'],
    ['ifndef', '#ifndef', '#!', 'Deux cadres : le cadre Actif est compilé si une macro n\'est pas définie (#ifndef), le cadre Inactif sinon (#else).',
      'ifndef non défini macro define compilation conditionnelle préprocesseur'],
    ['if', '#if', '#if', 'Deux cadres : le cadre Actif est compilé si une condition sur les macros est vraie (#if), le cadre Inactif sinon (#else) : '
      + 'NB_VOIES > 4 && defined(BANC_B).', 'if condition macro define compilation conditionnelle préprocesseur elif valeur'],
  ]) {
    items.push({
      group: 'Structures', family: 'Structures', sub: 'Compilation conditionnelle', label, symbol, type: 'disable', props: { state: 'macro', ask },
      description, keywords,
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
    // Valeur d'une macro (0.25), après les constantes : la première macro qui a une valeur, s'il y en a une.
    // Appeler une macro (0.28) : la première macro-fonction.
    if (category === 'Constantes') {
      const readable = visibleMacros(projectInfo(doc.project)?.macros, doc.macros, false).find((m) => m.active !== false && m.value && m.name);
      items.push({
        group: category, family: category, sub: 'Macros', label: 'Valeur d\'une macro', symbol: '#', type: 'macro', props: { name: readable?.name || '' },
        description: 'Lit la valeur d\'une macro du projet ou du VI, un #define : un nombre, une chaîne ou un booléen. Les macros se déclarent sur la page « Macros » du projet, ou sur celle du VI.',
        keywords: 'macro define #define préprocesseur constante compilation conditionnelle valeur',
      });
      const callable = visibleMacros(projectInfo(doc.project)?.macros, doc.macros, true).find((m) => m.active !== false && m.name);
      items.push({
        group: category, family: category, sub: 'Macros', label: 'Appeler une macro', symbol: '#()', type: 'macrocall', props: { name: callable?.name || '' },
        description: 'Appelle une macro-fonction du projet ou du VI, NOM(a, b) : une entrée par paramètre, autant que voulu pour « ... ». '
          + 'Elle rend une valeur, du type de sa première entrée ou de celui qu\'elle dit, ou rien quand c\'est une instruction.',
        keywords: 'macro fonction define #define préprocesseur appel variadique va_args instruction do while',
      });
    }
    // Nœuds de format rangés dans cette famille (0.24) : Formater et Lire selon un format dans Chaîne,
    // Afficher selon un format dans Console.
    for (const [type, f] of Object.entries(FORMAT_NODES)) {
      if (f.family !== category) continue;
      items.push({
        group: category, family: category, sub: type === 'printf' ? 'Afficher' : 'Formats', label: f.title, symbol: type === 'scan' ? '%?' : '%', type,
        props: { format: f.initial }, description: f.description,
        keywords: 'format printf sprintf snprintf fprintf scanf sscanf %d %f %s conversion mise en forme décimales',
      });
    }
    // Nœuds de propriétés et de méthodes des types de valeur rangés dans cette famille (0.19).
    for (const c of blocks.classes || []) {
      if (c.category !== category) continue;
      items.push({
        group: category, family: category, sub: c.group || null, label: `Propriétés ${c.of}`, symbol: '≡', type: 'prop',
        props: { class: c.type, items: (c.properties || []).slice(0, 2).map((p) => p.id) },
        description: `Lit des propriétés ${c.of} : ${(c.properties || []).map((p) => p.name).join(', ')}. Étirez le nœud pour en lire davantage.`,
        keywords: 'propriété nœud de propriétés property node ' + c.noun,
      });
      items.push({
        group: category, family: category, sub: c.group || null, label: `Méthode ${c.of}`, symbol: 'ƒ', type: 'method',
        props: { class: c.type, method: c.methods?.[0]?.id },
        description: `Appelle une méthode ${c.of} : ${(c.methods || []).map((m) => m.name).join(', ')}.`,
        keywords: 'méthode nœud de méthode invoke node ' + c.noun,
      });
    }
  }
  return items;
}
