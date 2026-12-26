// cppnames.js — ce que la complétion propose du C++ (0.31) : les mots du langage les plus employés, et la
// part de la bibliothèque standard que tout fichier généré inclut déjà par fl_runtime.h (<cmath>,
// <algorithm>, <string>, <vector>, <cstdio>, <cstdlib>, <limits>, <utility>, <chrono>), si bien qu'elle
// s'emploie dans un nœud de code ou une macro sans rien inclure. Une fonction a ses paramètres, pour l'aide
// de signature, et une ligne qui dit ce qu'elle fait.

// [nom, paramètres (null : pas une fonction), ce qu'il fait]
export const STD = [
  ['abs', ['x'], 'valeur absolue'],
  ['fabs', ['x'], 'valeur absolue d\'un flottant'],
  ['sqrt', ['x'], 'racine carrée'],
  ['cbrt', ['x'], 'racine cubique'],
  ['pow', ['x', 'y'], 'x à la puissance y'],
  ['exp', ['x'], 'exponentielle'],
  ['log', ['x'], 'logarithme népérien'],
  ['log10', ['x'], 'logarithme décimal'],
  ['log2', ['x'], 'logarithme en base 2'],
  ['sin', ['x'], 'sinus (radians)'],
  ['cos', ['x'], 'cosinus (radians)'],
  ['tan', ['x'], 'tangente (radians)'],
  ['asin', ['x'], 'arc sinus'],
  ['acos', ['x'], 'arc cosinus'],
  ['atan', ['x'], 'arc tangente'],
  ['atan2', ['y', 'x'], 'angle du point (x, y), de -π à π'],
  ['hypot', ['x', 'y'], '√(x² + y²)'],
  ['floor', ['x'], 'arrondi vers le bas'],
  ['ceil', ['x'], 'arrondi vers le haut'],
  ['round', ['x'], 'arrondi au plus proche'],
  ['trunc', ['x'], 'partie entière'],
  ['fmod', ['x', 'y'], 'reste de x / y, en flottant'],
  ['fmin', ['x', 'y'], 'le plus petit, en flottant'],
  ['fmax', ['x', 'y'], 'le plus grand, en flottant'],
  ['copysign', ['x', 'y'], 'x avec le signe de y'],
  ['isnan', ['x'], 'vrai si x n\'est pas un nombre'],
  ['isinf', ['x'], 'vrai si x est infini'],
  ['isfinite', ['x'], 'vrai si x est fini'],
  ['min', ['a', 'b'], 'le plus petit des deux'],
  ['max', ['a', 'b'], 'le plus grand des deux'],
  ['clamp', ['v', 'bas', 'haut'], 'v ramené entre bas et haut'],
  ['swap', ['a', 'b'], 'échange les deux valeurs'],
  ['move', ['x'], 'permet de déplacer x au lieu de le copier'],
  ['sort', ['debut', 'fin'], 'trie, du plus petit au plus grand'],
  ['reverse', ['debut', 'fin'], 'renverse l\'ordre'],
  ['find', ['debut', 'fin', 'valeur'], 'la première position de la valeur'],
  ['count', ['debut', 'fin', 'valeur'], 'le nombre d\'occurrences'],
  ['fill', ['debut', 'fin', 'valeur'], 'remplit avec la valeur'],
  ['min_element', ['debut', 'fin'], 'la position du plus petit'],
  ['max_element', ['debut', 'fin'], 'la position du plus grand'],
  ['size', ['c'], 'le nombre d\'éléments d\'un tableau ou d\'une chaîne'],
  ['to_string', ['x'], 'un nombre en texte'],
  ['stod', ['texte'], 'un texte en flottant (lève une exception s\'il ne se lit pas)'],
  ['stoi', ['texte'], 'un texte en entier (lève une exception s\'il ne se lit pas)'],
  ['printf', ['format', '...'], 'écrit dans la console, selon un format (%d, %g, %s…)'],
  ['fprintf', ['fichier', 'format', '...'], 'écrit dans un fichier, ou dans stderr'],
  ['snprintf', ['tampon', 'taille', 'format', '...'], 'écrit dans un tampon, sans en déborder'],
  ['puts', ['texte'], 'écrit une ligne dans la console'],
  ['fflush', ['fichier'], 'vide le tampon d\'écriture (stdout)'],
  ['exit', ['code'], 'arrête le programme'],
  ['rand', [], 'un entier pseudo-aléatoire, de 0 à RAND_MAX'],
  ['srand', ['graine'], 'règle la graine de rand'],
  ['string', null, 'une chaîne de caractères'],
  ['vector', null, 'un tableau qui grandit : std::vector<double>'],
  ['pair', null, 'deux valeurs ensemble : std::pair<int, double>'],
  ['numeric_limits', null, 'les bornes d\'un type : std::numeric_limits<double>::max()'],
  ['size_t', null, 'un entier sans signe, pour les tailles'],
  ['int32_t', null, 'un entier de 32 bits'],
  ['uint8_t', null, 'un octet sans signe'],
  ['uint16_t', null, 'un entier de 16 bits sans signe'],
  ['uint32_t', null, 'un entier de 32 bits sans signe'],
  ['int64_t', null, 'un entier de 64 bits'],
  ['chrono', null, 'les durées et les horloges : std::chrono::milliseconds'],
];

// Les mots du langage que la complétion propose, avec ce qu'ils sont.
export const WORDS = [
  ['if', 'condition'], ['else', 'sinon'], ['for', 'boucle'], ['while', 'boucle'], ['do', 'boucle'], ['switch', 'aiguillage'],
  ['case', 'cas d\'un switch'], ['default', 'cas par défaut'], ['break', 'sort de la boucle'], ['continue', 'tour suivant'],
  ['return', 'rend une valeur'], ['const', 'constante'], ['constexpr', 'constante à la compilation'], ['auto', 'type déduit'],
  ['static_cast', 'conversion'], ['sizeof', 'taille en octets'], ['true', 'vrai'], ['false', 'faux'], ['nullptr', 'pointeur nul'],
  ['static', 'mot du langage'], ['struct', 'structure'], ['double', 'flottant 64 bits'], ['float', 'flottant 32 bits'], ['int', 'entier'],
  ['bool', 'booléen'], ['char', 'caractère'], ['long', 'entier long'], ['unsigned', 'sans signe'], ['void', 'rien'],
  ['size_t', 'taille'], ['int32_t', 'entier 32 bits'], ['uint8_t', 'octet'], ['uint16_t', 'entier 16 bits'], ['uint32_t', 'entier 32 bits'],
  ['int64_t', 'entier 64 bits'], ['throw', 'lève une exception'], ['try', 'essaie'], ['catch', 'attrape une exception'],
];

// Une fonction de la bibliothèque standard, par son nom (sans std::) : { params, what } ; null sinon.
export function stdFunction(name) {
  const e = STD.find(([n, params]) => n === name && params);
  return e ? { name: e[0], params: e[1], what: e[2] } : null;
}
