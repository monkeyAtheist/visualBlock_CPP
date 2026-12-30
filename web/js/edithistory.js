// edithistory.js — ce qui change dans un texte qu'on écrit : l'écart entre deux textes, et l'annulation. Pur, sans DOM :
// essayé sous Node (tests/code.test.mjs).
//
// L'éditeur d'un fichier garde sa propre annulation : le navigateur défait une frappe à la fois, oublie tout quand un texte
// est remplacé par programme, et mettrait des secondes à défaire un « Tout remplacer ». Une étape : { at, removed, added,
// before, after } — à la place at, le texte removed est devenu added ; before et after, la sélection [a, b] d'avant et
// d'après.

// Où deux textes diffèrent : { at, removed, added } (des longueurs) ; null s'ils sont égaux. near : la place du curseur avant
// le changement ; au milieu de lettres semblables, c'est elle qui dit où l'on a tapé.
export function difference(from, to, near = Infinity) {
  if (from === to) return null;
  const most = Math.min(from.length, to.length);
  let at = 0;
  const reach = Math.min(most, near);
  while (at < reach && from.charCodeAt(at) === to.charCodeAt(at)) at++;
  let tail = 0;
  while (tail < most - at && from.charCodeAt(from.length - 1 - tail) === to.charCodeAt(to.length - 1 - tail)) tail++;
  // Le curseur n'y était pas : le début commun reprend jusqu'au vrai changement.
  while (at < most - tail && from.charCodeAt(at) === to.charCodeAt(at)) at++;
  return { at, removed: from.length - tail - at, added: to.length - tail - at };
}

export const newlines = (text) => {
  let n = 0;
  for (let k = text.indexOf('\n'); k >= 0; k = text.indexOf('\n', k + 1)) n++;
  return n;
};

// Le numéro que prend une ligne marquée après un changement : la ligne du changement, son début ou non, les lignes ôtées et mises.
export function movedLine(line, { line: at, bol, removed, added }) {
  if (line < at || (line === at && !bol)) return line;
  if (line === at) return added > 0 && removed === 0 ? line + added : line;
  return line <= at + removed ? at : line + added - removed;
}

const KEPT = 2000;            // étapes
const KEPT_TEXT = 20000000;   // caractères

export class EditHistory {
  constructor() {
    this.done = [];
    this.undone = [];
    this.open = false;     // la dernière étape prend encore la frappe suivante
    this.size = 0;
  }

  get canUndo() { return this.done.length > 0; }

  get canRedo() { return this.undone.length > 0; }

  // Retient un changement. typing : une lettre tapée ou effacée ; celles d'un même mot se défont d'un coup. joined : il se
  // défait avec celui d'avant (un appel inséré, et son #include).
  push(step, typing = false, joined = false) {
    this.undone = [];
    const last = this.done[this.done.length - 1];
    if (typing && this.open && last && joins(last, step)) {
      if (step.removed && step.at < last.at) {          // Retour arrière
        last.removed = step.removed + last.removed;
        last.at = step.at;
      } else {
        last.removed += step.removed;                   // Suppr
        last.added += step.added;
      }
      last.after = step.after;
      return;
    }
    this.done.push({ ...step, joined });
    this.size += step.removed.length + step.added.length;
    while (this.done.length > KEPT || (this.size > KEPT_TEXT && this.done.length > 1)) {
      const old = this.done.shift();
      this.size -= old.removed.length + old.added.length;
    }
    this.open = typing;
  }

  // La frappe suivante commence une étape : le curseur a bougé, le fichier est enregistré.
  seal() {
    this.open = false;
  }

  // Le changement qui défait la dernière étape, ou refait la dernière défaite : { from, to, text, a, b, more } ; null, rien.
  // more : la suivante va avec.
  undo() {
    const step = this.done.pop();
    this.open = false;
    if (!step) return null;
    this.undone.push(step);
    return { from: step.at, to: step.at + step.added.length, text: step.removed, a: step.before[0], b: step.before[1], more: step.joined };
  }

  redo() {
    const step = this.undone.pop();
    this.open = false;
    if (!step) return null;
    this.done.push(step);
    return { from: step.at, to: step.at + step.removed.length, text: step.added, a: step.after[0], b: step.after[1], more: !!this.undone[this.undone.length - 1]?.joined };
  }
}

// La frappe prolonge-t-elle l'étape ? Un mot d'un trait, avec les blancs qui le suivent ; une ligne neuve en commence une.
function joins(last, step) {
  if (step.added && !step.removed) {
    if (last.removed || step.at !== last.at + last.added.length || /\n/.test(step.added) || /\n/.test(last.added)) return false;
    return !(/\s$/.test(last.added) && /^\S/.test(step.added));
  }
  if (step.removed && !step.added) {
    if (last.added || /\n/.test(step.removed) || /\n/.test(last.removed)) return false;
    return step.at === last.at || step.at + step.removed.length === last.at;
  }
  return false;
}
