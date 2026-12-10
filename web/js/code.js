// code.js — le nœud de code C++ : un bloc dont on écrit le corps soi-même.
//
// Sur le diagramme c'est un cadre : le texte au milieu, les entrées sur le bord gauche, les sorties
// sur le bord droit. Dans le fichier du VI :
//
//   { "id": "n5", "type": "code", "x": 100, "y": 60, "w": 280, "h": 140,
//     "props": { "text": "y = 2 * x;", "title": "Gain",
//                "inputs":  [{ "id": "p1", "name": "x", "type": "f64" }],
//                "outputs": [{ "id": "p2", "name": "y", "type": "f64" }] } }
//
// L'identifiant d'une broche ne change jamais : les fils y tiennent. Son nom est celui de la
// variable que le texte emploie ; il se change, et le texte suit (voir renameInCode).
//
// Dans le code généré, le texte devient le corps d'une fonction sans capture, appelée sur place : il
// ne voit que ses broches, et « return » ne quitte que lui (voir emitCode, dans le cœur).

export const CODE_MIN_W = 160;
export const CODE_MIN_H = 80;
export const CODE_HEAD = 20;      // hauteur du bandeau du titre
export const CODE_LINE = 16;      // hauteur d'une ligne du texte
export const CODE_PAD = 6;        // marge du texte dans sa zone
export const CODE_TAB = '    ';   // ce qu'insère la touche Tab

export const isCode = (node) => node?.type === 'code';

// Broches d'un côté : side vaut 'inputs' ou 'outputs'.
export function codePins(node, side) {
  const list = node?.props?.[side];
  return Array.isArray(list) ? list.filter((p) => p && typeof p.id === 'string' && p.id) : [];
}

export const allCodePins = (node) => [...codePins(node, 'inputs'), ...codePins(node, 'outputs')];

// Ce que contient un nœud tout juste posé : de quoi voir comment il s'écrit.
export function starterCode() {
  return {
    text: 'y = 2 * x;',
    inputs: [{ id: 'p1', name: 'x', type: 'f64' }],
    outputs: [{ id: 'p2', name: 'y', type: 'f64' }],
  };
}

// Pourquoi un nom ne peut pas être celui d'une broche, ou null s'il convient. others : les noms des
// autres broches du nœud ; reserved : les mots que le cœur refuse (voir isCppReserved).
export function pinNameError(name, others, reserved) {
  if (!name) return 'Il faut un nom : c\'est celui de la variable dans le code.';
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) {
    return 'Un nom de variable C++ : des lettres sans accent, des chiffres ou « _ », sans chiffre en tête.';
  }
  if (reserved?.has(name)) return `« ${name} » est un mot du C++, ou un nom que des en-têtes courants redéfinissent.`;
  if (others.includes(name)) return 'Une autre broche de ce nœud porte déjà ce nom.';
  return null;
}

// Nom libre pour une nouvelle broche : x, x2, x3… en entrée ; y, y2, y3… en sortie.
export function freePinName(node, side) {
  const taken = new Set(allCodePins(node).map((p) => p.name));
  const base = side === 'inputs' ? 'x' : 'y';
  for (let k = 1; ; k++) {
    const name = k === 1 ? base : base + k;
    if (!taken.has(name)) return name;
  }
}

// Identifiant libre pour une nouvelle broche : p1, p2…
export function freePinId(node) {
  const taken = new Set(allCodePins(node).map((p) => p.id));
  for (let k = 1; ; k++) {
    if (!taken.has('p' + k)) return 'p' + k;
  }
}

// Découpe un texte C++ en morceaux : { code: vrai pour ce qui est du code, faux pour un commentaire,
// une chaîne ou un caractère, text }. Les séparateurs de chiffres (1'000) restent du code.
function pieces(text) {
  const out = [];
  let from = 0;
  const push = (to, code) => {
    if (to > from) out.push({ code, text: text.slice(from, to) });
    from = to;
  };
  const isWord = (c) => /[A-Za-z0-9_]/.test(c || '');
  // Dans un nombre, une apostrophe sépare des chiffres (1'000) ; après un préfixe (L'a'), elle ouvre un caractère.
  const inNumber = (at) => {
    let start = at;
    while (start > 0 && isWord(text[start - 1])) start--;
    return start < at && /[0-9]/.test(text[start]);
  };
  for (let i = 0; i < text.length;) {
    const c = text[i];
    let end = -1;
    if (c === '/' && text[i + 1] === '/') {
      end = text.indexOf('\n', i);
      end = end < 0 ? text.length : end;
    } else if (c === '/' && text[i + 1] === '*') {
      end = text.indexOf('*/', i + 2);
      end = end < 0 ? text.length : end + 2;
    } else if (c === '"' && text[i - 1] === 'R') {
      const paren = text.indexOf('(', i + 1);
      const closing = paren < 0 ? '' : ')' + text.slice(i + 1, paren) + '"';
      end = closing ? text.indexOf(closing, paren + 1) : -1;
      end = end < 0 ? text.length : end + closing.length;
    } else if (c === '"' || (c === '\'' && !inNumber(i))) {
      end = i + 1;
      while (end < text.length && text[end] !== c && text[end] !== '\n') end += text[end] === '\\' ? 2 : 1;
      end = Math.min(text.length, end + 1);
    }
    if (end < 0) {
      i++;
      continue;
    }
    push(i, true);
    push(end, false);
    i = end;
  }
  push(text.length, true);
  return out;
}

// Renomme une variable dans un texte C++ : le mot entier, là où c'est du code. Un membre (« a.x »,
// « p->x », « ns::x ») porte le même nom sans être cette variable : il est laissé.
export function renameInCode(text, from, to) {
  if (from === to || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(from || '')) return text;
  const word = new RegExp(`(^|[^A-Za-z0-9_])(${from})(?![A-Za-z0-9_])`, 'g');
  return pieces(String(text ?? '')).map((piece) => {
    if (!piece.code) return piece.text;
    return piece.text.replace(word, (all, before, name, at, whole) => {
      const lead = whole.slice(0, at + before.length).replace(/\s+$/, '');
      if (lead.endsWith('.') || lead.endsWith('->') || lead.endsWith('::')) return all;
      return before + to;
    });
  }).join('');
}

// Vrai si le texte emploie ce nom comme une variable (même lecture que renameInCode).
export function namesInCode(text, name) {
  return renameInCode(text, name, name + '\u0000') !== String(text ?? '');
}
