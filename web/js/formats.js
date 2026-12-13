// formats.js — les nœuds de format (0.24) : « Formater », « Afficher selon un format » et « Lire selon
// un format ». Leur format (props.format) en fait les broches, une par conversion, du type qu'elle
// demande. Les règles sont celles du cœur (src/formats.cpp) : le cœur vérifie et génère, l'éditeur
// dessine. Une faute du format laisse les conversions lues avant elle.

// Ce que chaque conversion fait, pour la description du bloc et ses propriétés.
export const PRINT_CONVERSIONS = [
  ['%d', 'un entier'], ['%5d', 'sur 5 caractères au moins'], ['%05d', 'complété de zéros'], ['%-5d', 'calé à gauche'],
  ['%+d', 'avec son signe'], ['%u', 'sans signe'], ['%x, %X', 'en hexadécimal'], ['%#x', 'avec 0x devant'], ['%o', 'en octal'],
  ['%f', 'un flottant'], ['%.2f', 'avec 2 décimales'], ['%8.3f', 'sur 8 caractères, dont 3 décimales'],
  ['%e', 'en notation scientifique'], ['%g', 'la plus courte des deux'], ['%s', 'une chaîne'],
  ['%-10s', 'calée à gauche sur 10 caractères'], ['%.3s', 'ses 3 premiers octets'], ['%c', 'un caractère, d\'après son code'],
  ['%%', 'le signe %'], ['\\n, \\t', 'un retour à la ligne, une tabulation'],
];
export const SCAN_CONVERSIONS = [
  ['%d', 'un entier'], ['%i', 'un entier, 0x… en hexadécimal, 0… en octal'], ['%x, %o', 'un entier hexadécimal, octal'],
  ['%f', 'un flottant, écrit avec un point'], ['%s', 'un mot, jusqu\'à la prochaine espace'], ['%5s', 'un mot de 5 caractères au plus'],
  ['%c', 'un caractère'], ['%3c', 'trois caractères'], ['%[a-z0-9]', 'les caractères du jeu'], ['%[^,]', 'tous sauf la virgule'],
  ['%*d', 'lu sans être rangé'], ['%%', 'le signe %'], ['une espace', 'saute toutes les espaces du texte'],
];
const listed = (list) => list.map(([spec, what]) => `${spec} ${what}`).join(' ; ') + '.';

export const FORMAT_NODES = {
  format: {
    title: 'Formater', family: 'Chaîne', initial: 'Valeur : %d', kind: 'Une chaîne mise en forme, à la manière de sprintf',
    summary: 'Le format, propriété du bloc, mêle du texte et des conversions ; chaque conversion devient une entrée de son type, '
      + 'et le bloc rend la chaîne.',
    conversions: PRINT_CONVERSIONS,
  },
  printf: {
    title: 'Afficher selon un format', family: 'Console', initial: 'Valeur : %d\\n', kind: 'Une ligne mise en forme, à la manière de printf',
    summary: 'Écrit sur la sortie standard le texte du format, ses conversions remplacées par les valeurs des entrées, sans '
      + 'retour à la ligne ajouté : écrivez \\n où il en faut un.',
    conversions: PRINT_CONVERSIONS,
  },
  scan: {
    title: 'Lire selon un format', family: 'Chaîne', initial: '%d', kind: 'Des valeurs lues dans une chaîne, à la manière de sscanf',
    summary: 'Chaque conversion du format devient une sortie de son type ; un autre caractère du format doit se trouver dans le texte. '
      + '« lus » dit combien de valeurs ont été lues : la lecture s\'arrête à la première qui manque, et « reste » donne ce qui suit.',
    conversions: SCAN_CONVERSIONS,
  },
};
for (const f of Object.values(FORMAT_NODES)) f.description = `${f.summary} ${listed(f.conversions)}`;

// Le texte saisi, ses séquences d'échappement (\n, \t, \r, \\, \") traduites ; une autre garde sa barre.
export function unescapeFormat(raw) {
  const map = { n: '\n', t: '\t', r: '\r', '\\': '\\', '"': '"' };
  let out = '';
  for (let i = 0; i < raw.length; i++) {
    const c = raw[i];
    if (c === '\\' && i + 1 < raw.length && map[raw[i + 1]] !== undefined) {
      out += map[raw[i + 1]];
      i++;
    } else {
      out += c;
    }
  }
  return out;
}

const TYPES = { d: 'i32', i: 'i32', u: 'i32', o: 'i32', x: 'i32', X: 'i32', f: 'f64', F: 'f64', e: 'f64', E: 'f64', g: 'f64', G: 'f64', a: 'f64', A: 'f64', s: 'string' };
const LENGTHS = ['hh', 'll', 'h', 'l', 'L', 'z', 'j', 't'];
const digit = (c) => c >= '0' && c <= '9';

// Les conversions d'un format : { convs: [{ spec, letter, type, assign }], error }.
export function parseFormat(raw, scan = false) {
  const text = unescapeFormat(String(raw ?? ''));
  const convs = [];
  const fail = (error) => ({ convs, error });
  for (let i = 0; i < text.length; i++) {
    if (text[i] !== '%') continue;
    const start = i++;
    if (text[i] === '%') continue;
    let assign = true;
    let flags = '';
    let precision = false;
    if (scan && text[i] === '*') {
      assign = false;
      i++;
    }
    if (!scan) while (i < text.length && '-+ #0'.includes(text[i])) flags += text[i++];
    if (text[i] === '*') return fail('une largeur « * » ne se donne pas par une entrée : écrivez-la dans le format (« %8d »)');
    while (i < text.length && digit(text[i])) i++;
    if (!scan && text[i] === '.') {
      precision = true;
      i++;
      if (text[i] === '*') return fail('une précision « * » ne se donne pas par une entrée : écrivez-la dans le format (« %.2f »)');
      while (i < text.length && digit(text[i])) i++;
    }
    const length = LENGTHS.find((l) => text.startsWith(l, i));
    if (length) i += length.length;
    if (i >= text.length) return fail(`le format se termine au milieu d'une conversion (« ${text.slice(start)} »)`);
    const k = text[i];
    if (k === 'n' || k === 'p') return fail(`« %${k} » n'est pas permis ici`);
    let type = TYPES[k];
    if (!type && k === 'c') type = scan ? 'string' : 'i32';
    if (!type && k === '[' && scan) type = 'string';
    if (!type) return fail(`« ${text.slice(start, i + 1)} » n'est pas une conversion connue (voir la description du bloc)`);
    const spec = text.slice(start, i + 1);
    if (!scan) {
      if (flags.includes('#') && 'diucs'.includes(k)) return fail(`« ${spec} » : le drapeau # ne vaut que pour %o, %x, %X et les flottants`);
      if (flags.includes('0') && 'cs'.includes(k)) return fail(`« ${spec} » : le drapeau 0 ne vaut que pour les nombres`);
      if (precision && k === 'c') return fail(`« ${spec} » : un caractère n'a pas de précision`);
    }
    if (k === '[') {
      let j = i + 1;
      if (text[j] === '^') j++;
      if (text[j] === ']') j++;   // un ] juste après [ ou [^ fait partie du jeu
      while (j < text.length && text[j] !== ']') j++;
      if (j >= text.length) return fail(`le jeu « ${text.slice(start)} » n'est pas refermé par « ] »`);
      i = j;
    }
    convs.push({ spec: text.slice(start, i + 1), letter: k, type, assign });
  }
  return { convs, error: null };
}

// Le bloc que le format fait du nœud : { title, inputs, outputs, error }. Une conversion écrite deux
// fois porte son rang dans le nom de sa broche : « %d (1) », « %d (2) ».
export function formatDef(node) {
  const meta = FORMAT_NODES[node?.type];
  if (!meta) return null;
  const scan = node.type === 'scan';
  const parsed = parseFormat(node.props?.format ?? '', scan);
  const kept = parsed.convs.filter((c) => c.assign);
  const total = {};
  for (const c of kept) total[c.spec] = (total[c.spec] || 0) + 1;
  const seen = {};
  const pins = kept.map((c, k) => {
    seen[c.spec] = (seen[c.spec] || 0) + 1;
    return { id: 'v' + (k + 1), name: total[c.spec] > 1 ? `${c.spec} (${seen[c.spec]})` : c.spec, type: c.type };
  });
  if (scan) {
    return {
      title: meta.title, error: parsed.error,
      inputs: [{ id: 's', name: 'texte', type: 'string' }],
      outputs: [...pins, { id: 'n', name: 'lus', type: 'i32' }, { id: 'rest', name: 'reste', type: 'string' }],
    };
  }
  return { title: meta.title, error: parsed.error, inputs: pins, outputs: node.type === 'format' ? [{ id: 'out', name: 'chaîne', type: 'string' }] : [] };
}
