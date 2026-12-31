// catalog.js — tout ce qu'on peut poser sur un diagramme : variables, structures, sous-VI du projet, blocs.
// Sert à la palette et au menu de pose ouvert par un clic droit sur la feuille.
//
// Chaque élément dit où il se range : `group` est sa section dans la palette, `family` sa famille dans
// le menu de pose (les variables existantes y sont un sous-groupe des variables), `sub` son sous-groupe
// dans la famille, s'il en a un. Pour un bloc, la famille est sa catégorie et le sous-groupe son champ
// « group », que la bibliothèque déclare ou non.

import { proj, projectInfo, viShown, shownText } from './store.js';
import { objPropChoices, classMethods, parentMemberOf, fnOf } from './blocks.js';
import { typeAbbr, rankOf, isConcrete, toneOf } from './types.js';
import { STRUCT } from './structures.js';
import { ARG_NODES, CALL_NODES } from './geometry.js';
import { FORMAT_NODES } from './formats.js';
import { visibleMacros } from './macrolist.js';
import { ihmFirstProps } from './ihmprops.js';
import { ihmFirstCall } from './ihmcalls.js';

const STRUCT_SYMBOL = { while: '↻', for: 'N', case: '?', sequence: '»', disable: '//', timed: '◷', try: '!', task: '∥', exclusive: '§', specialize: '<T>', event: '↯' };
// La spécialisation (0.57) choisit son cadre à la compilation, selon le type T : avec #ifdef et #if.
const STRUCT_SUB = {
  while: 'Boucles', for: 'Boucles', timed: 'Boucles', case: 'Exécution', sequence: 'Exécution', try: 'Exécution', disable: 'Exécution', task: 'Exécution',
  exclusive: 'Exécution', specialize: 'Compilation conditionnelle', event: 'Exécution',
};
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
  // Graphes (0.60) : une variable locale dont l'indicateur, sur la face-avant, est un graphe. On y relie ce qu'il trace.
  const GRAPHS = [
    ['chart', 'Graphe déroulant', '∿', 'f64', 'Trace un nombre au fil des tours : chaque écriture ajoute un point. Reliez-y un nombre, dans une boucle.'],
    ['graph', 'Graphe', '∿', 'f64', 'Trace un tableau : une courbe ; un tableau à deux dimensions, une matrice : une courbe par ligne ; un signal (ses valeurs et leur pas) : avec ses abscisses.'],
    ['xy', 'Graphe XY', '⁘', 'c64', 'Trace des points : un tableau de complexes (réel en X, imaginaire en Y), ou des abscisses et des ordonnées.'],
  ];
  for (const [style, label, symbol, tone, description] of GRAPHS) {
    items.push({
      group: 'Variables', family: 'Variables', sub: 'Graphes', label, symbol, type: 'var', tone,
      props: { access: 'write', scope: 'local', name: label.toLowerCase().replace('xy', 'XY'), panel: { style } },
      description: description + ' Le graphe est sur la face-avant du VI.',
      keywords: 'graphe graph chart courbe tracer plot oscilloscope face-avant indicateur waveform xy constellation signal',
    });
  }
  // Arguments de l'entrée et de la sortie répétables du VI (0.22).
  const ARG_SYMBOL = { argcount: '#', argnext: '›', argwrite: '»' };
  for (const [type, a] of Object.entries(ARG_NODES)) {
    items.push({
      group: 'Variables', family: 'Variables', sub: 'Arguments', label: a.title, symbol: ARG_SYMBOL[type], type, props: {},
      description: a.description, keywords: 'variadique arguments va_arg va_list sizeof liste variable entrée répétable sortie répétable printf scanf',
    });
  }
  // Ce que l'appel apprend au VI (0.55) : où il est appelé, ce qu'on câble sur une entrée.
  const CALL_SYMBOL = { callsite: '@', argtext: '#x' };
  for (const [type, a] of Object.entries(CALL_NODES)) {
    items.push({
      group: 'Variables', family: 'Variables', sub: 'Appel', label: a.title, symbol: CALL_SYMBOL[type], type, props: {},
      description: a.description, keywords: 'appel lieu appelant fichier ligne __FILE__ __LINE__ trace texte argument stringify # macro vérification assert',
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
      tone: isConcrete(type) ? toneOf(type) : null,   // un cluster (0.38), une énumération (0.39) : la couleur de tous
      description: `Nouvel accès à « ${v.name} », ${v.const ? 'constante du projet' : scopeWords[v.scope]}.`,
    });
  }
  return items;
}

export function catalog(doc) {
  const items = variables(doc);
  const structure = (type) => {
    const def = STRUCT[type];
    items.push({
      group: 'Structures', family: 'Structures', sub: STRUCT_SUB[type], label: def.title, symbol: STRUCT_SYMBOL[type], type, props: {},
      description: def.description, keywords: def.keywords,
    });
  };
  for (const type of Object.keys(STRUCT)) if (type !== 'specialize') structure(type);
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
  structure('specialize');   // après #ifdef, #ifndef et #if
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
    // Une surcharge (0.45) : le nom de sa fonction, et les noms de ses entrées.
    const label = shownText(viShown(doc.project, vi));
    items.push({
      group: 'Sous-VI', family: 'Sous-VI', label, symbol: '▣', type: 'subvi', props: { vi },
      description: label === vi ? `Appelle le VI « ${vi} » de ce projet.` : `Appelle le VI « ${vi} » de ce projet, une surcharge de « ${viShown(doc.project, vi).name} ».`,
    });
  }

  const blocks = proj(doc.project).blocks;
  for (const category of blocks?.categories || []) {
    // « Propriétés » d'un élément de l'IHM (format 47), en tête de sa famille : un seul bloc, dont la cible et les réglages
    // se choisissent dans le nœud. Il part d'une variable que l'IHM montre, s'il y en a une.
    if (category === 'IHM') {
      items.push({
        group: 'IHM', family: 'IHM', sub: null, label: 'Propriétés d\'un élément', symbol: '≡', glyph: 'settings', type: 'ihmprop', props: ihmFirstProps(doc),
        description: 'Lit ou écrit, pendant que le programme tourne, les réglages d\'un élément de l\'IHM, comme le nœud de propriétés d\'une commande de LabVIEW : son libellé, '
          + 'ses bornes, son unité, sa couleur, sa place… Sa cible se choisit dans le nœud (clic droit, ou sa fiche) : une variable que l\'IHM montre, un élément de l\'IHM du projet, '
          + 'un décor de la face-avant, ou l\'élément dont l\'ID arrive sur un fil. Une ligne par réglage, en lecture ou en écriture ; étirez le nœud pour en ajouter.',
        keywords: 'ihm interface face-avant vue web fenêtre élément commande indicateur propriété propriétés property node référence refnum id réglage libellé couleur bornes maximum minimum unité texte place taille',
      });
      // « Méthode » d'un élément de l'IHM (format 52), à côté : ce qu'il vise et ce qu'il fait faire se choisissent de même.
      items.push({
        group: 'IHM', family: 'IHM', sub: null, label: 'Méthode d\'un élément', symbol: '▸', type: 'ihmcall', props: ihmFirstCall(doc),
        description: 'Fait faire quelque chose à un élément de l\'IHM pendant que le programme tourne, comme l\'Invoke Node d\'une commande de LabVIEW : lui donner le clavier, '
          + 'le remettre à sa valeur initiale, effacer un graphe, montrer une ligne d\'un texte, d\'une liste ou d\'un tableur. Ou à la fenêtre du programme : passer au premier '
          + 'plan, se fermer. Sa cible et sa méthode se choisissent dans le nœud (clic droit, ou sa fiche) ; la cible peut aussi arriver sur un fil, par son ID.',
        keywords: 'ihm interface face-avant vue web fenêtre élément commande indicateur méthode méthodes invoke node référence refnum id appeler faire focus donner clavier effacer vider graphe courbe défiler '
          + 'journal ligne dernière remettre réinitialiser zéro initiale premier plan fermer quitter',
      });
    }
    for (const b of blocks.list) {
      if (b.category !== category) continue;
      items.push({
        group: category, family: category, sub: b.group || null, label: b.name, symbol: chip(b), type: b.id, props: {},
        tone: b.style === 'const' ? toneOf(b.outputs?.[0]?.type) : null,
        description: b.description || signature(b),
        keywords: b.keywords,   // mots sous lesquels le bloc se trouve aussi dans la recherche
        library: b.library,
      });
    }
    // Clusters (0.38), après les tableaux et, depuis la 0.56, les dictionnaires : « Assembler » et « Désassembler », une
    // paire par type du projet, posés avec tous ses champs ; sans type encore, la paire nue, dont la fiche mène à la page des
    // types.
    if (category === 'Dictionnaire') {
      const all = projectInfo(doc.project)?.types || [];
      const types = all.filter((t) => t.kind !== 'enum' && t.kind !== 'class');
      const pair = (t) => {
        const props = { type: t ? t.name : '', items: t ? (t.fields || []).map((f) => f.id) : [] };
        const of = t ? ` ${t.name}` : '';
        const fields = t ? ` Champs : ${(t.fields || []).map((f) => f.name).join(', ')}.` : ' Les types se déclarent dans la page « Types » du projet.';
        items.push({
          group: 'Cluster', family: 'Cluster', sub: t ? t.name : null, label: 'Assembler' + of, symbol: '{}', type: 'bundle', props: { ...props, items: [...props.items] }, tone: 'cluster',
          description: 'Compose un cluster à partir de ses champs : ceux qu\'il montre reçoivent une valeur, les autres gardent leur valeur initiale, ou celle du cluster câblé sur « à partir de ».' + fields,
          keywords: 'cluster struct structure assembler bundle grouper champ type enregistrement',
        });
        items.push({
          group: 'Cluster', family: 'Cluster', sub: t ? t.name : null, label: 'Désassembler' + of, symbol: '{}', type: 'unbundle', props: { ...props, items: [...props.items] }, tone: 'cluster',
          description: 'Rend les champs d\'un cluster, une sortie par champ montré.' + fields,
          keywords: 'cluster struct structure désassembler unbundle dégrouper champ type membre lire',
        });
      };
      if (types.length) types.forEach(pair);
      else pair(null);
      // Énumérations (0.39), après les clusters : une constante et « Vers l'énumération », une paire par énumération
      // du projet ; sans énumération encore, la paire nue, dont la fiche mène à la page des types.
      const enumPair = (t) => {
        const names = t ? ` Valeurs : ${(t.values || []).map((v) => v.name).join(', ')}.` : ' Les énumérations se déclarent dans la page « Types » du projet.';
        items.push({
          group: 'Énumération', family: 'Énumération', sub: t ? t.name : null, label: t ? `Constante ${t.name}` : 'Constante d\'énumération', symbol: '▾', type: 'enum',
          props: t ? { type: t.name, value: t.values?.[0]?.id } : { type: '' }, tone: 'enum',
          description: 'L\'une des valeurs d\'une énumération, choisie par son nom. Le code généré écrit le nom : flt::Etat::Marche.' + names,
          keywords: 'énumération enum constante valeur nom état mode liste choix',
        });
        items.push({
          group: 'Énumération', family: 'Énumération', sub: t ? t.name : null, label: t ? `Vers ${t.name}` : 'Vers l\'énumération', symbol: '→▾', type: 'toenum',
          props: { type: t ? t.name : '' }, tone: 'enum',
          description: 'Convertit un entier, ou le nom d\'une valeur, en valeur de l\'énumération. Quand rien ne correspond, il rend la valeur câblée sur « à défaut » '
            + '(la première de l\'énumération si rien n\'y est câblé) et « connue ? » est faux.' + names,
          keywords: 'énumération enum convertir conversion entier chaîne nom valeur lire cast',
        });
      };
      const enums = all.filter((t) => t.kind === 'enum');
      if (enums.length) enums.forEach(enumPair);
      else enumPair(null);
      // Classes, après les énumérations : cinq blocs, quel que soit le nombre de classes et de méthodes (0.42),
      // « Instancier », « Méthode », « Propriétés », « Détruire », et dans un membre « Cet objet ». Chacun part de la
      // classe du membre où il est posé, ou de la première du projet ; « Méthode », « Propriétés » et « Détruire » prennent
      // celle de l'objet qu'on leur câble, et la classe, la méthode, les attributs se choisissent dans le nœud.
      const classes = all.filter((t) => t.kind === 'class');
      const members = projectInfo(doc.project)?.members || {};
      // Sans classe encore, « Instancier » nu, dont la fiche mène à la page des types.
      if (!classes.length) {
        items.push({
          group: 'Classe', family: 'Classe', sub: null, label: 'Instancier', symbol: '+', type: 'new', props: { type: '' }, tone: 'object',
          description: 'Crée un objet d\'une classe du projet. Les classes se déclarent dans la page « Types » du projet : leurs attributs, puis leurs membres.',
          keywords: 'classe objet méthode instance new créer constructeur instancier',
        });
      }
      const own = doc.cls || null;
      // Une interface (0.44) ne s'instancie pas : les blocs partent de la classe du membre, sinon de la première classe.
      const t = classes.find((x) => x.name === own) || classes.find((x) => !x.interface) || classes[0];
      if (t) {
        const word = 'classe objet référence ' + classes.map((x) => x.name).join(' ') + ' ';
        const item = (label, symbol, type, props, description, keywords) => items.push({
          group: 'Classe', family: 'Classe', sub: null, label, symbol, type, props: { type: t.name, ...props }, tone: 'object', description,
          keywords: word + keywords,
        });
        const methods = classMethods(all, members, t.name, own);   // les siennes, puis les héritées (0.44)
        const choices = objPropChoices(t, own, proj(doc.project).analysis, all);
        const first = choices.find((x) => x.read) || choices[0];
        item('Instancier', '+', 'new', {}, 'Crée un objet d\'une classe, ses attributs à leur valeur initiale, puis exécute son constructeur, dont les entrées sont celles du nœud. '
          + 'La classe se choisit dans le nœud : clic droit, ou sa fiche. Le fil porte l\'objet.', 'new créer constructeur instancier instance');
        item('Méthode', 'ƒ', 'invoke', { method: methods[0]?.name || '' }, 'Appelle une méthode sur l\'objet câblé, comme le nœud Invoke de LabVIEW : le nœud prend la classe de l\'objet, '
          + 'et la méthode se choisit dans le nœud (clic droit, ou sa fiche). L\'objet ressort en tête, pour enchaîner.', 'méthode appeler invoke node fonction membre');
        item('Propriétés', '≡', 'objprop', { items: first ? [first.read ? first.id : '=' + first.id] : [] }, 'Lit ou écrit des attributs de l\'objet câblé, comme le nœud de propriétés de LabVIEW : '
          + 'une ligne par attribut, en lecture ou en écriture (clic droit sur la ligne), dans l\'ordre. Hors de la classe, un attribut privé passe par son getter ou son setter. '
          + 'Étirez le nœud pour ajouter des lignes.', 'propriétés property node attribut lire écrire getter setter accesseur');
        // « Propriétés » de la classe (0.47), quand elle a des attributs ou des constantes de classe : sans objet.
        const wide = objPropChoices(t, own, proj(doc.project).analysis, all, true);
        const firstWide = wide.find((x) => x.read) || wide[0];
        if (firstWide) {
          item('Propriétés de la classe', '≡', 'objprop', { static: true, items: [firstWide.id] }, 'Lit ou écrit les attributs de classe, et lit les constantes de classe : '
            + 'une seule valeur pour toute la classe, sans objet à câbler. Une ligne par attribut, comme « Propriétés ».',
          'propriétés de la classe statique static attribut de classe constante de classe membre de classe');
        }
        item('Détruire', '×', 'delete', {}, 'Exécute le destructeur de la classe de l\'objet câblé, puis libère l\'objet : s\'en servir ensuite lève une erreur. '
          + 'Un objet qu\'aucun fil ne désigne plus est détruit tout seul.', 'delete détruire libérer fermer destructeur');
        if (own && classes.some((x) => x.name === own)) {
          item('Cet objet', '•', 'self', {}, 'L\'objet sur lequel s\'exécute ce membre de la classe : « Propriétés » lit et change ses attributs, même privés, et « Méthode » appelle ses méthodes.', 'this self cet objet');
        }
        // « Méthode parente » (0.44), dans un membre d'une classe dérivée qui redéfinit une méthode, ou dans son constructeur.
        const parent = own && (doc.role === 'method' || doc.role === 'constructor') ? parentMemberOf(all, members, own, doc.member, doc.role) : null;
        if (parent) {
          items.push({
            group: 'Classe', family: 'Classe', sub: null, label: 'Méthode parente', symbol: '↑', type: 'parent', props: {}, tone: 'object',
            description: `Exécute ${doc.role === 'constructor' ? 'le constructeur' : `« ${fnOf(parent.m)} »`} tel que « ${parent.cls} » le définit, sur cet objet, comme le nœud `
              + 'Call Parent Method de LabVIEW.',
            keywords: 'parent base héritage super appeler méthode parente call parent method redéfinir',
          });
        }
      }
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
