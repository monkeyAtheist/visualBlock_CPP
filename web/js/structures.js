// structures.js — ce que l'éditeur sait des structures : natures, cadres, cas, bornes fixes.
// Les règles (types, erreurs, ordre) restent celles du cœur C++ ; ceci ne sert qu'à dessiner et à éditer.

import { enumName, enumValues, isKnownValueType } from './types.js';

// frames : nombre de cadres d'une structure neuve ; many : on peut en ajouter et en retirer.
export const STRUCT = {
  while: {
    title: 'Boucle While',
    frames: 1,
    description: 'Répète son contenu jusqu\'à ce que la condition d\'arrêt soit vraie. Le contenu s\'exécute au moins une fois.',
  },
  for: {
    title: 'Boucle For',
    frames: 1,
    keywords: 'répéter itération parallèle tours simultanés',
    description: 'Répète son contenu N fois. La borne i donne le numéro de l\'itération, de 0 à N − 1. Ses tours peuvent s\'exécuter en même temps, sur plusieurs fils d\'exécution : c\'est un réglage de ses propriétés.',
  },
  case: {
    title: 'Condition',
    frames: 2,
    many: true,
    description: 'Exécute un seul de ses cas, choisi par la valeur câblée sur le sélecteur : Vrai ou Faux pour un booléen, une liste de valeurs par cas pour un entier, une chaîne ou une énumération.',
  },
  sequence: {
    title: 'Séquence',
    frames: 2,
    many: true,
    description: 'Exécute ses cadres l\'un après l\'autre, dans l\'ordre. Elle fixe l\'ordre d\'exécution là où aucun fil ne le dit, entre deux accès à une variable par exemple. Un fil tiré d\'un cadre vers un cadre suivant y fait passer sa valeur.',
  },
  disable: {
    title: 'Désactivation',
    frames: 2,
    description: 'Met du code de côté sans le supprimer, comme on commente du code. Activée, elle exécute son cadre Actif ; désactivée, son cadre Inactif. Elle peut aussi suivre le mode Débogage, ou une condition sur les macros du projet : c\'est la compilation conditionnelle, #if, #ifdef, #ifndef.',
  },
  timed: {
    title: 'Boucle cadencée',
    frames: 1,
    keywords: 'période périodique timer minuterie temps cadence',
    description: 'Répète son contenu à intervalles réguliers : un tour par période. À la fin de chaque tour, elle relit ses bornes de droite : la période, le nombre de tours N, la remise à zéro et l\'arrêt. Sans N ni arrêt, elle tourne sans fin. Le contenu s\'exécute au moins une fois.',
  },
  try: {
    title: 'Gestion d\'erreur',
    frames: 3,
    keywords: 'essayer try catch finally exception attraper',
    description: 'Exécute son cadre Essayer. Si une erreur y est levée, le cadre En cas d\'erreur l\'attrape, avec son code et son message ; le cadre Dans tous les cas s\'exécute ensuite, qu\'il y ait eu une erreur ou non.',
  },
  // Une tâche (0.29) : un fil d'exécution à elle.
  task: {
    title: 'Tâche',
    frames: 1,
    keywords: 'parallèle parallélisme simultané thread multitâche asynchrone',
    description: 'Exécute son contenu dans un fil à lui, en même temps que le reste du diagramme. Elle part dès que ce qu\'elle reçoit est prêt ; le diagramme ne l\'attend que pour lire ce qu\'elle rend, et à la fin du cadre qui la contient. Une variable qu\'elle partage avec le reste du VI passe par un verrou. Un jeton d\'arrêt câblé sur sa borne ■ permet de lui demander de s\'arrêter. Son nom la désigne dans le message d\'un interblocage.',
  },
  // Une section exclusive (0.33) : son contenu s'exécute sous un verrou.
  exclusive: {
    title: 'Section exclusive',
    frames: 1,
    keywords: 'mutex verrou section critique exclusion mutuelle atomique sémaphore lock lecteurs écrivain lecture écriture',
    description: 'Exécute son contenu sous un verrou : rien d\'autre ne s\'exécute sous le même verrou en même temps. Sans rien sur sa borne de verrou, c\'est celui des variables partagées : une lecture suivie d\'une écriture, compteur = compteur + 1, ne perd plus rien. Avec un verrou câblé, elle n\'exclut que les sections de ce verrou ; avec un sémaphore, elle limite le nombre de tâches à la fois ; avec un verrou lecteurs-écrivain, elle le tient pour écrire, seule, ou pour lire, avec d\'autres sections de lecture. Le verrou est rendu à la fin, même sur une erreur.',
  },
  // Une structure de spécialisation (0.57) : dans un VI générique, un cadre par sorte de type.
  specialize: {
    title: 'Spécialisation',
    frames: 2,
    many: true,
    keywords: 'structure de spécialisation type générique template modèle T sorte entier flottant if constexpr',
    description: 'Un cadre par sorte de type, dans un VI générique. Chaque appel garde le premier cadre qui accepte son type T (entier, flottant, chaîne, un type précis…), à défaut le cadre par défaut ; le C++ de cette instance ne contient que lui.',
  },
  // Une structure d'événements (format 46 des VI) : un cadre par événement de l'IHM.
  event: {
    title: 'Structure d\'événements',
    frames: 1,
    many: true,
    keywords: 'événement évènement event IHM interface fenêtre bouton clic double souris touche focus geste valeur changée fermée délai timeout attendre scruter callback rappel',
    description: 'Attend ce que l\'utilisateur fait dans la fenêtre du programme, au lieu de scruter ses commandes. Un cadre par événement : la valeur d\'une commande a changé, un clic, un double clic, une touche, le clavier qui vient à un élément ou s\'en va, la fenêtre se ferme, le délai est écoulé. Elle exécute le cadre de l\'événement arrivé, et lui donne l\'élément et l\'instant du geste, puis selon l\'événement la valeur et celle d\'avant, l\'endroit du clic, la touche. Posée dans une boucle While, elle traite un événement par tour. Ses événements se choisissent dans ses propriétés.',
  },
};

export const STRUCT_MIN_W = 120;
export const STRUCT_MIN_H = 80;
export const FRAME_MIN_W = 80;      // bande d'une séquence à plat
export const MAX_FRAMES = 64;       // cas d'une condition, cadres d'une séquence, d'une spécialisation ou d'une structure d'événements

// Broches propres aux structures : un tunnel ne peut pas porter ces identifiants.
export const RESERVED_PINS = new Set(['i', 'n', 'stop', 'sel', 'period', 'count', 'reset', 'elapsed', 'late', 'code', 'message', 'rethrow', 'token', 'lock',
  'timeout', 'source', 'value', 'before', 'time', 'what', 'x', 'y', 'key']);

export const isStructure = (node) => !!node && Object.prototype.hasOwnProperty.call(STRUCT, node.type);
// Une boucle : elle seule porte des registres à décalage et des tunnels indexés.
export const isLoop = (node) => node?.type === 'while' || node?.type === 'for' || node?.type === 'timed';

// Cadres d'une gestion d'erreur, dans l'ordre.
export const TRY_FRAMES = ['Essayer', 'En cas d\'erreur', 'Dans tous les cas'];
export const TRY_CATCH = 1;

// Un cadre a-t-il un contenu : un fil, ou un nœud qui n'est pas un commentaire ? (Le cadre « En cas
// d'erreur » d'une gestion d'erreur n'attrape que s'il en a un.)
export const frameHasContent = (frame) => !!frame && (frame.wires.length > 0 || frame.nodes.some((n) => n.type !== 'comment'));

// Cadres où une valeur qui traverse la structure, d'un tunnel d'entrée à un tunnel de sortie, doit
// être câblée pour que la traversée ne change rien à la valeur : celui d'une boucle ; tous les cas
// d'une condition et les deux cadres d'une désactivation (un tunnel de sortie se câble dans chacun) ;
// le dernier cadre d'une séquence (un tunnel de sortie ne se câble que dans un seul, et la valeur
// sort quand la séquence a fini) ; « Essayer », et « En cas d'erreur » seulement s'il attrape déjà :
// y poser un fil suffirait à lui faire attraper les erreurs.
export function throughFrames(node) {
  const all = node.frames.map((_, k) => k);
  if (node.type === 'sequence') return [node.frames.length - 1];
  if (node.type === 'try') return frameHasContent(node.frames[TRY_CATCH]) ? [0, TRY_CATCH] : [0];
  return all;
}

// Bornes fixes posées à l'intérieur d'une structure, en colonne dans ses coins du bas : à gauche ce
// qu'elle donne à son contenu, à droite ce qu'elle en reçoit. De bas en haut : [broche, type, signe, infobulle].
// frame : le seul cadre où elles existent (toutes les bornes d'une boucle sont dans son unique cadre).
export const FIXED = {
  while: { left: [['i']], right: [['stop']] },
  for: { left: [['i']], right: [] },
  timed: {
    left: [
      ['i'],
      ['elapsed', 'f64', 't', 't : instant prévu du début du tour, en millisecondes depuis le tour 0'],
      ['late', 'bool', '!', 'En retard : ce tour a commencé après son échéance, le précédent ayant duré plus que la période'],
    ],
    right: [
      ['stop', 'bool', null, 'Arrêter : vrai à la fin d\'un tour, la boucle s\'arrête sans attendre'],
      ['reset', 'bool', '0', 'Remise à zéro : vrai à la fin d\'un tour, le suivant redevient le tour 0 et le temps écoulé repart de zéro'],
      ['count', 'i32', 'N', 'N : nombre de tours ; non câblée, la boucle tourne sans fin'],
      ['period', 'f64', 'ms', 'Période : durée d\'un tour, en millisecondes'],
    ],
  },
  try: {
    frame: TRY_CATCH,
    left: [
      ['code', 'i32', '#', 'Code de l\'erreur attrapée'],
      ['message', 'string', 'ab', 'Message de l\'erreur attrapée'],
    ],
    right: [
      ['rethrow', 'bool', '↑', 'Relancer : vrai à la fin de ce cadre, l\'erreur reprend son chemin vers la gestion d\'erreur qui entoure celle-ci'],
    ],
  },
  // Une structure d'événements (format 46) : ce que chaque cadre apprend de son événement. La valeur et celle d'avant
  // ont le type des commandes du cadre affiché, que l'analyse donne (describeStructure, geometry.js).
  event: {
    left: [
      ['time', 'i32', 't', 't : instant du geste, en millisecondes, sur le compteur de « Compteur (ms) »'],
      ['before', null, 'av', 'Valeur d\'avant : celle que la commande avait juste avant le geste'],
      ['value', null, 'v', 'Valeur : celle que l\'utilisateur vient de donner à la commande'],
      ['source', 'string', 'ab', 'Source : le nom de la commande, ou de la variable que montre l\'élément ; son ID, s\'il n\'en montre pas ; vide pour la fenêtre'],
    ],
    right: [],
  },
};

// Ce qu'un cadre d'une structure d'événements apprend d'un geste (formats 51 et 53), au-dessus des quatre bornes que tous ont ;
// et les gestes qui le donnent.
const GESTURE_PINS = [
  ['what', 'string', 'év', 'Événement : ce qui est arrivé, « clic », « touche », « case changée »…'],
  ['y', 'i32', 'y', 'y : ordonnée du clic, en pixels depuis le haut de l\'élément, ou de la fenêtre'],
  ['x', 'i32', 'x', 'x : abscisse du clic, en pixels depuis la gauche de l\'élément, ou de la fenêtre'],
  ['key', 'string', '⌨', 'Touche : « A », « Entrée », « Ctrl+S »…, comme un menu écrit ses raccourcis'],
  ['name', 'string', 'n', 'n : nom de la colonne ou de la branche ; celui d\'une colonne est le nom du champ du cluster'],
  ['col', 'i32', 'C', 'C : colonne de la case, à partir de 0 ; −1 : toute la ligne est choisie'],
  ['row', 'i32', 'L', 'L : ligne de la case, à partir de 0 ; −1 : toute la colonne est choisie'],
];
const GIVEN_BY = {
  what: ['click', 'double', 'key', 'focus', 'blur', 'cell', 'pick', 'open', 'fold', 'shut'], x: ['click', 'double'], y: ['click', 'double'], key: ['key'],
  name: ['cell', 'pick', 'open', 'fold'], col: ['cell', 'pick'], row: ['cell', 'pick'],
};

// Les bornes fixes que montre le cadre k d'une structure. Celles d'un geste ne se voient que dans un cadre qui en attend un,
// ou dont un fil les lit encore : l'analyse dit alors ce qui ne va pas, et le fil se voit.
export function fixedPins(node, k) {
  const fixed = FIXED[node?.type];
  const frame = node?.type === 'event' ? node.frames?.[k] : null;
  if (!frame) return fixed;
  const given = GESTURE_PINS.filter(([id]) => (frame.values || []).some((e) => GIVEN_BY[id].includes(e.event))
    || (frame.wires || []).some((w) => w.from[0] === node.id && w.from[1] === id));
  return { ...fixed, left: [...fixed.left, ...given] };
}

// Hauteur que ces bornes occupent au bas de chaque colonne : rien ne se pose dessus. Celle d'une structure ne dépend pas du
// cadre affiché : c'est celle de son cadre qui en montre le plus.
export function cornerReserve(node) {
  const rows = (list) => (list?.length ? 30 + 20 * list.length : 0);
  if (node?.type === 'for') return { left: 50, right: 50 };   // comme une boucle While : ses deux coins restent libres
  const frames = node?.type === 'event' && node.frames?.length ? node.frames.map((_, k) => fixedPins(node, k)) : [FIXED[node?.type]];
  return { left: Math.max(...frames.map((f) => rows(f?.left))), right: Math.max(...frames.map((f) => rows(f?.right))) };
}

// Plus petite hauteur d'une structure : celle de sa plus haute colonne de bornes, sous la légende.
export function minHeight(node) {
  const reserve = cornerReserve(node);
  return Math.max(STRUCT_MIN_H, Math.max(reserve.left, reserve.right) + 30);
}

// Séquence présentée à plat : ses cadres sont des bandes côte à côte, toutes visibles. Les blocs
// gardent des coordonnées relatives au coin haut gauche de la structure ; chaque cadre porte sa
// largeur (frame.w), et la largeur de la structure en est la somme.
export const isFlat = (node) => node?.type === 'sequence' && node.props?.layout !== 'stack';

// Cadre affiché d'une structure qui n'en montre qu'un à la fois (condition, désactivation, séquence empilée).
export function shownFrame(node) {
  const k = Number(node.props?.shown) || 0;
  return k >= 0 && k < node.frames.length ? k : 0;
}

export function visibleFrames(node) {
  return isFlat(node) ? node.frames.map((_, k) => k) : [shownFrame(node)];
}

// Abscisse où commence la bande k d'une séquence à plat, relative à la structure.
export function frameStart(node, k) {
  let x = 0;
  for (let j = 0; j < k && j < node.frames.length; j++) x += node.frames[j].w || 0;
  return isFlat(node) ? x : 0;
}

// Cadre qui se trouve sous une abscisse relative à la structure : la bande, ou le cadre affiché.
export function frameAt(node, x) {
  if (!isFlat(node)) return shownFrame(node);
  let end = 0;
  for (let k = 0; k < node.frames.length; k++) {
    end += node.frames[k].w || 0;
    if (x < end) return k;
  }
  return node.frames.length - 1;
}

// --- Condition -----------------------------------------------------------------------------------

// Ce sur quoi la condition aiguille : 'bool' (deux cas, Vrai puis Faux), 'int' ou 'string' (des
// valeurs par cas, et un cas par défaut). C'est écrit dans props.selector ; un VI qui ne le dit pas
// se lit d'après ses cas : sans valeur ni cas par défaut, un booléen ; sinon une chaîne dès qu'une
// valeur en est une, un entier autrement.
// 'enum' (0.39) : une énumération du projet, que nomme props.type ; ses cas portent les identifiants de ses
// valeurs, et le cas par défaut n'est demandé que si une valeur n'a pas le sien.
export function caseKind(node) {
  const declared = node.props?.selector;
  if (declared === 'bool' || declared === 'int' || declared === 'string' || declared === 'enum') return declared;
  const valued = node.frames.some((f) => Array.isArray(f.values) || f.default);
  if (!valued) return 'bool';
  return node.frames.some((f) => (f.values || []).some((v) => typeof v === 'string')) ? 'string' : 'int';
}

export const CASE_KINDS = [['bool', 'Booléen : Vrai ou Faux'], ['int', 'Entier : des valeurs par cas'], ['string', 'Chaîne : des textes par cas']];

// Le nom d'une valeur d'énumération tel qu'il s'écrit dans une liste : entre guillemets s'il contient ce qui
// sépare les valeurs.
const listedName = (name) => (/[,;"]/.test(name) || name !== name.trim() ? JSON.stringify(name) : name);

// Valeurs d'un cas telles qu'on les lit et qu'on les saisit : « 1, 2 » ou « "marche", "arrêt" ». Pour une
// condition sur une énumération (0.39, enumType : son nom), les noms de ses valeurs : « Arrêt, Marche ».
export function caseValuesText(frame, enumType = null) {
  if (enumType) return (frame.values || []).map((id) => listedName(enumName(enumType, id))).join(', ');
  return (frame.values || []).map((v) => (typeof v === 'string' ? JSON.stringify(v) : String(v))).join(', ');
}

// Le nom de l'énumération sur laquelle une condition aiguille ; null pour une autre condition.
export const caseEnum = (node) => (node?.type === 'case' && caseKind(node) === 'enum' ? String(node.props?.type || '') : null);

// Lit une saisie de valeurs. Entiers séparés par des virgules, des points-virgules ou des espaces ;
// chaînes séparées par des virgules ou des points-virgules, entre guillemets si elles en contiennent.
// Pour une énumération (kind « enum », enumType son nom), les noms de ses valeurs, rendus par leur identifiant.
// Renvoie { ok, values } ou { ok: false, error }.
export function parseCaseValues(text, kind, enumType = null) {
  if (kind === 'enum') {
    const names = parseCaseValues(text, 'string');
    if (!names.ok) return names;
    const known = enumValues(enumType) || [];
    const ids = [];
    for (const name of names.values) {
      const found = known.find((v) => v.name === name);
      if (!found) {
        return {
          ok: false,
          error: known.length ? `« ${name} » n'est pas une valeur de l'énumération « ${enumType} » (${known.map((v) => v.name).join(', ')}).`
            : 'Le projet n\'a pas cette énumération : choisissez-en une dans les propriétés de la condition.',
        };
      }
      if (!ids.includes(found.id)) ids.push(found.id);
    }
    return { ok: true, values: ids };
  }
  const values = [];
  if (kind === 'int') {
    for (const token of String(text).split(/[\s,;]+/).filter(Boolean)) {
      if (!/^[+-]?\d+$/.test(token)) return { ok: false, error: `« ${token} » n'est pas un entier.` };
      const n = Number(token);
      if (n < -2147483648 || n > 2147483647) return { ok: false, error: `${token} dépasse ce que contient un entier (I32).` };
      if (!values.includes(n)) values.push(n);
    }
    return { ok: true, values };
  }
  const s = String(text);
  let i = 0;
  const skipSpaces = () => {
    while (i < s.length && /\s/.test(s[i])) i++;
  };
  while (i < s.length) {
    skipSpaces();
    if (i >= s.length) break;
    if (s[i] === '"') {
      // Entre guillemets : l'écriture d'une chaîne JSON, échappements compris (\" \\ \n \t).
      let j = i + 1;
      while (j < s.length && s[j] !== '"') j += s[j] === '\\' ? 2 : 1;
      if (j >= s.length) return { ok: false, error: 'Un guillemet n\'est pas refermé.' };
      let value;
      try {
        value = JSON.parse(s.slice(i, j + 1));
      } catch {
        return { ok: false, error: `${s.slice(i, j + 1)} : ce texte entre guillemets n'est pas lisible (un \\ s'écrit \\\\).` };
      }
      i = j + 1;
      skipSpaces();
      if (i < s.length && s[i] !== ',' && s[i] !== ';') return { ok: false, error: 'Après un guillemet fermant, il faut une virgule.' };
      if (!values.includes(value)) values.push(value);
    } else {
      const start = i;
      while (i < s.length && s[i] !== ',' && s[i] !== ';') i++;
      const value = s.slice(start, i).trim();
      if (value && !values.includes(value)) values.push(value);
    }
    i++;   // la virgule
  }
  return { ok: true, values };
}

// --- Spécialisation (0.57) -----------------------------------------------------------------------

// Les sortes de type qu'un cadre accepte, comme le cœur les nomme (specializeKinds). Un cadre peut aussi
// nommer un type précis : f64, string, un cluster ou une énumération du projet.
export const SPECIALIZE_KINDS = [
  ['int', 'entier'], ['signed', 'entier signé'], ['unsigned', 'entier non signé'], ['float', 'flottant'], ['number', 'nombre réel'],
  ['complex', 'complexe'], ['bool', 'booléen'], ['string', 'chaîne'], ['enum', 'énumération'], ['cluster', 'cluster'], ['array', 'tableau'],
  ['dict', 'dictionnaire'], ['image', 'image'], ['sound', 'son'], ['matrix', 'matrice'],
];
const KIND_LABEL = new Map(SPECIALIZE_KINDS);
export const isSpecializeKind = (value) => KIND_LABEL.has(value);
// Les sortes qu'un nouveau cadre prend, la première qu'aucun cadre n'accepte encore : les plus courantes d'abord.
const FRESH_KINDS = ['int', 'float', 'bool', 'string', 'array', 'cluster', 'enum', 'dict', 'complex', 'image', 'sound', 'matrix'];

// Ce qu'un cadre accepte, en toutes lettres : « entier », ou le type précis tel qu'il est écrit.
export const specializeLabel = (value) => KIND_LABEL.get(value) || String(value);

// Les types d'un cadre dans l'ordre où ils se lisent, quel que soit celui de leur saisie : les sortes de type dans celui
// de la liste, puis les types précis dans le leur, chacun une fois.
export function orderSpecializeTypes(values) {
  const kinds = SPECIALIZE_KINDS.map(([id]) => id).filter((id) => values.includes(id));
  return [...kinds, ...values.filter((v, k) => !isSpecializeKind(v) && values.indexOf(v) === k)];
}

// La première sorte de type qu'aucun cadre de la structure n'accepte encore ; null s'il n'en reste pas.
export function freeSpecializeKind(node) {
  const taken = new Set(node.frames.flatMap((f) => f.values || []));
  return FRESH_KINDS.find((kind) => !taken.has(kind)) || null;
}

// Pour une comparaison : sans majuscules ni accents.
const plain = (text) => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();

// Les morceaux d'une saisie, séparés par des virgules ou des points-virgules, sauf entre chevrons : dict<string,f64>.
function listed(text) {
  const parts = [''];
  let depth = 0;
  for (const c of String(text)) {
    if (c === '<') depth++;
    else if (c === '>') depth = Math.max(0, depth - 1);
    if ((c === ',' || c === ';') && depth === 0) parts.push('');
    else parts[parts.length - 1] += c;
  }
  return parts.map((t) => t.trim()).filter(Boolean);
}

// Lit une saisie : des sortes de type en toutes lettres (entier, flottant…) ou par leur nom (int, float…), des
// types précis (f64, Mesure…), et « défaut ». Séparés par des virgules ou des points-virgules. Renvoie
// { ok, values, fallback } ou { ok: false, error }.
export function parseSpecializeTypes(text) {
  const values = [];
  let fallback = false;
  for (const token of listed(text)) {
    const key = plain(token);
    if (key === 'defaut' || key === 'default' || key === 'par defaut') {
      fallback = true;
      continue;
    }
    const kind = SPECIALIZE_KINDS.find(([id, label]) => key === id || key === plain(label));
    const value = kind ? kind[0] : token;
    if (!kind && !isKnownValueType(token)) {
      return { ok: false, error: `« ${token} » n'est ni une sorte de type (${SPECIALIZE_KINDS.slice(0, 4).map(([, label]) => label).join(', ')}…) ni un type que le projet connaît (f64, string, Mesure…).` };
    }
    if (!values.includes(value)) values.push(value);
  }
  return { ok: true, values, fallback };
}

// La saisie qui redonne les types d'un cadre : « entier, flottant », « f64 », « défaut ».
export function specializeText(frame) {
  return [...(frame.values || []).map(specializeLabel), ...(frame.default ? ['défaut'] : [])].join(', ');
}

// Les instances d'un VI générique qui gardent ce cadre : leurs types, d'après l'analyse (instances[].frames).
// null : le VI n'a pas d'instance, rien n'est dit.
export function frameUsers(node, k, viAnalysis) {
  const live = viAnalysis?.instances || [];
  if (!live.length) return null;
  return live.filter((inst) => inst.frames?.[node.id] === k).map((inst) => inst.type);
}

// --- Structure d'événements (format 46 des VI) -----------------------------------------------------

// Ce que l'utilisateur fait d'un élément de l'IHM (formats 51 et 53) : l'événement, la clé de son VI de rappel sur un élément,
// son nom, s'il se dit aussi de toute la fenêtre, la seule forme d'élément où il se fait (vide : toutes), et ce qu'il est. Les
// mêmes, dans le même ordre, que le cœur (ihmGestures, src/model.cpp).
export const GESTURES = [
  ['click', 'onClick', 'clic', true, '', 'Un clic du bouton principal de la souris, sur l\'élément ou sur ce qu\'il contient'],
  ['double', 'onDouble', 'double clic', true, '', 'Un double clic, après les deux clics qui le font'],
  ['key', 'onKey', 'touche', true, '', 'Une touche frappée, pendant que l\'élément ou ce qu\'il contient a le clavier'],
  ['focus', 'onFocus', 'focus reçu', false, '', 'Le clavier vient à l\'élément, ou à ce qu\'il contient'],
  ['blur', 'onBlur', 'focus perdu', false, '', 'Le clavier quitte l\'élément et ce qu\'il contient'],
  ['cell', 'onCell', 'case changée', false, 'table', 'L\'utilisateur change la valeur d\'une case du tableur ; un collage en change plusieurs, une à une'],
  ['pick', 'onPick', 'case choisie', false, 'table', 'L\'utilisateur va sur une autre case du tableur, à la souris ou au clavier'],
  ['open', 'onOpen', 'branche ouverte', false, 'tree', 'L\'utilisateur ouvre une branche de l\'arbre, et voit ce qu\'elle porte'],
  ['fold', 'onFold', 'branche refermée', false, 'tree', 'L\'utilisateur referme une branche de l\'arbre'],
  ['shut', 'onClose', 'fenêtre fermée', false, 'popup', 'L\'utilisateur ferme cette fenêtre, par sa croix ou par un bouton qui la ferme ; le programme continue'],
];
export const isGesture = (event) => GESTURES.some(([kind]) => kind === event.event);
// Ce qu'on dit d'un événement dans une liste où il se coche.
export const gestureTip = (event) => GESTURES.find(([kind]) => kind === event.event)?.[5];
// La seule forme d'élément qui a l'événement d'une clé (« onCell » : un tableur) ; vide s'ils l'ont tous.
export const gestureForm = (key) => GESTURES.find(([, k]) => k === key)?.[4] || '';

// Les clés d'un élément qui nomment un VI de rappel (formats 50, 51, 53 et 56) : son changement, puis ses gestes ; et ceux que nomme
// un élément, [{ key, vi }], dans cet ordre.
export const CALLBACK_KEYS = ['on', ...GESTURES.map(([, key]) => key)];
export const callbacksOf = (item) => CALLBACK_KEYS.filter((key) => typeof item?.[key] === 'string' && item[key]).map((key) => ({ key, vi: item[key] }));

// Ce que concerne un événement : { sort, id } — la commande, ou la variable que montre l'élément (« var ») ; un élément de
// la vue web, par son ID (« element ») ; un décor de la face-avant (« decor ») —, ou rien : la fenêtre.
export function eventTarget(event) {
  const sort = ['var', 'element', 'decor'].find((s) => typeof event[s] === 'string' && event[s]);
  return sort ? { sort, id: event[sort] } : null;
}

// Les événements d'un cadre, tels que le cœur les garde (eventValues, src/model.cpp) : la valeur changée d'une commande
// ({ event: 'value', var, last }), un geste sur un élément ({ event: 'click', element }) ou dans la fenêtre
// ({ event: 'key' }), la fenêtre fermée ({ event: 'closed' }), le délai écoulé ({ event: 'timeout' }). Ce qui n'en est pas
// un est écarté, comme un événement dit deux fois.
export function normalizeEvents(values) {
  const events = [];
  const seen = new Set();
  for (const v of Array.isArray(values) ? values : []) {
    if (!v || typeof v !== 'object' || Array.isArray(v)) continue;
    let event = null;
    const target = eventTarget(v);
    const gesture = GESTURES.find(([kind]) => kind === v.event);
    if (v.event === 'value' && target?.sort === 'var') event = v.last === true ? { event: 'value', var: v.var, last: true } : { event: 'value', var: v.var };
    else if (gesture && target) event = { event: v.event, [target.sort]: target.id };
    else if (gesture?.[3] || v.event === 'closed' || v.event === 'timeout') event = { event: v.event };
    if (!event || seen.has(eventKey(event))) continue;
    seen.add(eventKey(event));
    events.push(event);
  }
  return events;
}

// Ce qui fait qu'un événement est le même qu'un autre : sa sorte, et ce qu'il concerne.
export function eventKey(event) {
  const target = eventTarget(event);
  return target ? `${event.event}\n${target.sort}\n${target.id}` : event.event;
}

// Un événement parmi ceux d'un menu ou d'une fiche : l'identifiant d'une commande, « click-Texte1 », « key », « closed ».
export const eventTag = (event) => [event.event === 'value' ? '' : event.event, eventTarget(event)?.id].filter(Boolean).join('-');

// Les deux événements qui ne tiennent ni à une commande ni à un geste, et leur nom.
export const WINDOW_EVENTS = [
  ['closed', 'fenêtre fermée', 'L\'utilisateur ferme la fenêtre du programme. Le diagramme a alors dix secondes pour finir de lui-même.'],
  ['timeout', 'délai écoulé', 'Aucun événement n\'est venu dans le délai câblé sur le bord gauche de la structure, en millisecondes.'],
];

// Ce qu'un cadre traite, en toutes lettres : « marche, stop : valeur changée ; Texte1 : clic, touche ; fenêtre fermée ».
// nameOf(id, sorte) : le nom de la variable, de l'élément ou du décor qui porte cet identifiant (eventTarget), ou rien s'il
// n'existe plus. short : pour la légende de la structure, où la place est comptée, « marche, stop, Texte1 (clic, touche),
// fenêtre fermée » : une commande nommée seule, c'est sa valeur qui a changé.
export function eventsText(frame, nameOf, short = false) {
  const values = frame?.values || [];
  const commands = values.filter((e) => e.event === 'value').map((e) => nameOf?.(e.var, 'var') || 'variable introuvable');
  const touched = new Map();   // chaque élément, avec ses gestes
  for (const e of values) {
    const gesture = GESTURES.find(([kind]) => kind === e.event);
    if (!gesture) continue;
    const target = eventTarget(e);
    const name = !target ? 'la fenêtre' : nameOf?.(target.id, target.sort) || (target.sort === 'var' ? 'variable introuvable' : 'élément introuvable');
    touched.set(name, [...(touched.get(name) || []), gesture[2]]);
  }
  const others = WINDOW_EVENTS.filter(([kind]) => values.some((e) => e.event === kind)).map(([, label]) => label);
  if (short) return [...commands, ...[...touched].map(([name, said]) => `${name} (${said.join(', ')})`), ...others].join(', ');
  return [...(commands.length ? [commands.join(', ') + ' : valeur changée'] : []), ...[...touched].map(([name, said]) => `${name} : ${said.join(', ')}`), ...others].join(' ; ');
}

// --- Désactivation -------------------------------------------------------------------------------

export const DISABLE_STATES = [
  ['off', 'Désactivée : cadre Inactif'],
  ['on', 'Activée : cadre Actif'],
  ['debug', 'Selon le mode Débogage'],
  ['macro', 'Selon une condition (#if)'],
];
export const DISABLE_SHORT = { off: 'désactivée', on: 'activée', debug: 'selon Débogage', macro: 'selon une condition' };

export function disableState(node) {
  const state = node.props?.state;
  return state === 'on' || state === 'debug' || state === 'macro' ? state : 'off';
}

// La directive qu'une condition donne en C++ (0.25) : defined(X) s'écrit #ifdef X, !defined(X) #ifndef X,
// le reste #if. Le cœur fait de même (conditionDirective).
export function conditionDirective(condition) {
  const c = String(condition || '').trim();
  let m = /^defined\s*\(\s*([A-Za-z_]\w*)\s*\)$/.exec(c) || /^defined\s+([A-Za-z_]\w*)$/.exec(c);
  if (m) return '#ifdef ' + m[1];
  m = /^!\s*defined\s*\(\s*([A-Za-z_]\w*)\s*\)$/.exec(c) || /^!\s*defined\s+([A-Za-z_]\w*)$/.exec(c);
  if (m) return '#ifndef ' + m[1];
  return c ? '#if ' + c : '#if ?';
}

// Ce cadre s'exécute-t-il, ou est-il écarté ? Seul un cadre d'une désactivation peut l'être.
// cond (0.25) : pour une désactivation selon une condition, la valeur que l'analyse lui trouve,
// [sans FL_DEBUG, avec FL_DEBUG] ; sans elle (condition fautive, analyse en cours), les deux comptent.
export function frameRuns(node, k, debug, cond) {
  if (node.type !== 'disable') return true;
  const state = disableState(node);
  // Selon le mode Débogage : le cadre Actif quand il est coché. Sans le savoir, les deux comptent.
  if (state === 'debug') return debug === undefined || debug === (k === 0);
  if (state === 'macro') {
    if (!Array.isArray(cond)) return true;
    if (debug === undefined) return cond[0] !== cond[1] || cond[0] === (k === 0);
    return !!cond[debug ? 1 : 0] === (k === 0);
  }
  return (state === 'on') === (k === 0);
}

// --- Noms ----------------------------------------------------------------------------------------

// Nom d'un cadre, tel qu'il s'affiche dans la légende de la structure et dans les propriétés. nameOf : pour une structure
// d'événements, de quoi nommer les commandes de ses cadres ; short : sa forme courte, celle de la légende (eventsText).
export function frameLabel(node, k, nameOf = null, short = false) {
  if (node.type === 'case') {
    if (caseKind(node) === 'bool') return k === 0 ? 'Vrai' : 'Faux';
    const frame = node.frames[k];
    const values = caseValuesText(frame, caseEnum(node));
    if (frame.default) return values ? values + ', défaut' : 'défaut';
    return values || 'sans valeur';
  }
  if (node.type === 'sequence') return `${k + 1} / ${node.frames.length}`;
  if (node.type === 'specialize') return specializeText(node.frames[k]) || 'sans type';
  if (node.type === 'event') return eventsText(node.frames[k], nameOf, short) || 'aucun événement';
  if (node.type === 'disable') return k === 0 ? 'Actif' : 'Inactif';
  if (node.type === 'try') return TRY_FRAMES[k] || '';
  return 'Corps';
}

// « le cas », « le cadre » : comment on appelle un cadre de cette structure.
export const frameWord = (node) => (node.type === 'case' ? 'cas' : 'cadre');

// Boucle While dont la condition se lit « continuer si vrai ».
export const continuesWhileTrue = (node) => node?.type === 'while' && node.props?.condition === 'continue';

// Boucle For dont les tours s'exécutent en même temps (0.34), et sur combien de fils d'exécution : 0, autant
// que le processeur a de cœurs ; −1, un par tour ; sinon ce nombre.
export const isParallel = (node) => node?.type === 'for' && node.props?.parallel === true;
export const MAX_WORKERS = 64;
export function parallelWorkers(node) {
  const n = Math.trunc(Number(node?.props?.workers) || 0);
  return n < 0 ? -1 : Math.min(n, MAX_WORKERS);
}
// Section exclusive qui ne tient son verrou lecteurs-écrivain que pour lire (0.34).
export const readsOnly = (node) => node?.type === 'exclusive' && node.props?.access === 'read';
// Le nom d'une tâche (0.34) : il la désigne dans le message d'un interblocage, et sur son onglet.
export const taskName = (node) => (node?.type === 'task' ? String(node.props?.name ?? '').trim() : '');

// Ordonnées déjà occupées sur un bord : bornes fixes, tunnels, registres, passages. Les bornes i et
// d'arrêt d'une boucle, posées juste derrière le bord, réservent aussi leur ligne : le fil d'un tunnel
// placé à leur hauteur leur passerait dessus. Un passage réserve la sienne des deux côtés : empilée,
// la séquence le montre à droite dans le cadre qui l'écrit, à gauche dans les suivants.
export function borderSlots(node, side) {
  const ys = [];
  // N d'une boucle For, sélecteur d'une condition, jeton d'arrêt d'une tâche et verrou d'une section (0.33), délai d'une
  // structure d'événements (format 46).
  if (side === 'left' && (node.type === 'for' || node.type === 'case' || node.type === 'task' || node.type === 'exclusive' || node.type === 'event')) ys.push(30);
  (FIXED[node.type]?.[side] || []).forEach((_, k) => ys.push(node.h - 30 - 20 * k));
  for (const t of node.tunnels) {
    if (t.kind === 'shift' || t.kind === 'pass' || (t.kind === 'in') === (side === 'left')) ys.push(t.y);
  }
  return ys;
}

// --- Passages d'une séquence ---------------------------------------------------------------------

// Un passage (tunnel de nature 'pass') porte la valeur qu'un cadre y câble jusqu'aux cadres qui le
// suivent. Où il commence et où il finit se lit dans les fils :
//   writers : cadres qui y câblent une valeur (un seul, sauf erreur) ; readers : cadres qui le lisent ;
//   from : cadre qui lui donne sa valeur, à défaut celui qui précède le premier lecteur ;
//   to : dernier cadre qui le lit, au moins celui qui suit « from » quand il y en a un.
export function passageSpan(node, id) {
  const touches = (end) => end[0] === node.id && end[1] === id;
  const writers = [];
  const readers = [];
  node.frames.forEach((frame, k) => {
    if (frame.wires.some((w) => touches(w.to))) writers.push(k);
    if (frame.wires.some((w) => touches(w.from))) readers.push(k);
  });
  const last = node.frames.length - 1;
  const from = writers.length ? writers[0] : Math.max(0, (readers.length ? readers[0] : 1) - 1);
  const to = Math.min(last, Math.max(from + 1, ...readers));
  return { writers, readers, from, to };
}
