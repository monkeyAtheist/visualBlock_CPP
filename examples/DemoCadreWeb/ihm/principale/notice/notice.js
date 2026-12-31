// notice.js — ce qui vit dans la notice : la courbe de la pompe, et le chapitre où l'on est.

// La même loi que dans le diagramme : 6,2 bar à l'arrêt, moins 0,0011 fois le débit au carré.
const pression = (debit) => 6.2 - 0.0011 * debit * debit;
const enTexte = (nombre, decimales) => nombre.toFixed(decimales).replace('.', ',');

const trace = document.querySelector('#trace');
const x = (debit) => 34 + debit * 5.2;         // de 0 à 60 l/min
const y = (bar) => 166 - bar * 23;             // de 0 à 7 bar

function forme(nom, attributs, texte = '') {
  const e = document.createElementNS('http://www.w3.org/2000/svg', nom);
  for (const [cle, valeur] of Object.entries(attributs)) e.setAttribute(cle, valeur);
  e.textContent = texte;
  trace.append(e);
  return e;
}

for (let bar = 0; bar <= 6; bar += 2) {
  forme('line', { class: 'axe', x1: x(0), x2: x(60), y1: y(bar), y2: y(bar) });
  forme('text', { x: x(0) - 8, y: y(bar) + 4, 'text-anchor': 'end' }, String(bar));
}
for (let debit = 0; debit <= 60; debit += 20) forme('text', { x: x(debit), y: 184, 'text-anchor': 'middle' }, String(debit));
forme('text', { x: x(0) + 4, y: 14 }, 'bar');
forme('text', { x: x(60), y: 160, 'text-anchor': 'end' }, 'l/min');
forme('line', { class: 'seuil', x1: x(0), x2: x(60), y1: y(4), y2: y(4) });

const debits = Array.from({ length: 61 }, (_, debit) => debit);
forme('path', { class: 'courbe', d: 'M' + debits.map((debit) => `${x(debit)} ${y(pression(debit))}`).join('L') });

// Sous la souris : le débit, et la pression qu'il donne.
const point = forme('circle', { class: 'point', r: 5, visibility: 'hidden' });
trace.addEventListener('pointermove', (e) => {
  const boite = trace.getBoundingClientRect();
  const debit = Math.min(60, Math.max(0, ((e.clientX - boite.left) * 360 / boite.width - 34) / 5.2));
  point.setAttribute('cx', x(debit));
  point.setAttribute('cy', y(pression(debit)));
  point.setAttribute('visibility', 'visible');
  document.querySelector('#lecture').textContent = `À ${enTexte(debit, 0)} l/min : ${enTexte(pression(debit), 2)} bar.`;
});

// Le chapitre où l'on est, dans la bande du haut : le dernier dont le titre est passé sous elle.
const liens = [...document.querySelectorAll('nav a')];
function situe() {
  const passes = liens.filter((lien) => document.querySelector(lien.hash).getBoundingClientRect().top < 120);
  const ici = passes.at(-1) || liens[0];
  for (const lien of liens) lien.classList.toggle('ici', lien === ici);
}
addEventListener('scroll', situe, { passive: true });
addEventListener('load', situe);
