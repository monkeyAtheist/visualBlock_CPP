// held.js — ce que la souris tient ne se redessine pas sous elle.
//
// Les panneaux de l'éditeur se redessinent en remplaçant tout ce qu'ils montrent. Un bouton remplacé entre l'appui et le
// relâchement perd son clic ; une liste déroulante qu'on remplace se referme. C'était le sort du premier clic après une
// saisie : l'appui la valide, et le panneau se redessinait avant que la souris relâche. Un panneau où elle tient quelque
// chose attend donc qu'elle l'ait lâché.

let held = null;             // ce sur quoi elle a appuyé
let by = '';                 // 'press', elle appuie encore ; 'drag', elle le fait glisser ; vide, elle a relâché
const waiting = new Set();   // les dessins qui attendent

// Une liste déroulante, un nuancier restent ouverts après le relâchement. Un navigateur sans « :open » ne sait pas le dire.
const PICKER = CSS.supports('selector(:open)') ? 'select:open, input:open' : null;
const holds = () => !!held && (!!by || (!!PICKER && !!held.matches?.(PICKER)));

// Vrai si la souris tient quelque chose dans ce panneau : draw le dessinera dès qu'elle l'aura lâché. Une fonction par dessin,
// toujours la même : ce qu'on demande trois fois pendant l'appui ne se fait qu'une.
export function heldIn(panel, draw) {
  if (holds() && panel.contains(held)) {
    waiting.add(draw);
    return true;
  }
  waiting.delete(draw);
  return false;
}

// Dessine ce qui attendait, une fois passé le clic qui suit le relâchement.
function settle() {
  if (!held) return;
  setTimeout(() => {
    if (holds()) return;
    held = null;
    const draws = [...waiting];
    waiting.clear();
    for (const draw of draws) draw();
  }, 0);
}

function watch(names, fn) {
  for (const name of names) window.addEventListener(name, fn, true);
}

watch(['pointerdown', 'dragstart'], (e) => {
  held = e.target;
  by = e.type === 'dragstart' ? 'drag' : 'press';
});
// Un glissement du navigateur commence par retirer la souris à la page (« pointercancel ») : ce qu'il emporte est encore tenu.
watch(['pointerup', 'pointercancel', 'dragend', 'drop'], (e) => {
  if (e.type === 'pointercancel' && by === 'drag') return;
  by = '';
  settle();
});
// Rien ne dit qu'une liste s'est refermée sans qu'on y choisisse, ni qu'on a lâché une barre de défilement : le geste suivant
// le montre.
watch(['pointermove', 'change', 'keydown'], (e) => {
  if (e.buttons === 0) by = '';
  if (!by) settle();
});
