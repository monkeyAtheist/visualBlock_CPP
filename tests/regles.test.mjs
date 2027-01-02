// Ce qui suit une valeur, dans un élément d'une IHM (web/js/rules.js), et ce que fait une boîte tournée (web/js/decor.js). Lancé par
// tests/test_regles.py, sous Node.
import assert from 'node:assert/strict';

const { ruled, ruledProps, rulesOf, readOf, picturesOf, pictured } = await import('../web/js/rules.js');
const { inTurn, angleOf, boundsOf, cornerFor, stepAlong } = await import('../web/js/decor.js');
const { setNamedTypes } = await import('../web/js/types.js');

let combien = 0;
const essai = (nom, fn) => {
  try {
    fn();
    combien++;
  } catch (e) {
    e.message = `${nom} : ${e.message}`;
    throw e;
  }
};
const vaut = (map, valeur, type, key = 'angle') => ruled({ key, var: 'v', map }, valeur, type);

essai('un booléen', () => {
  const map = [[false, 'red'], [true, 'green']];
  assert.deepEqual([vaut(map, true, 'bool', 'fill'), vaut(map, false, 'bool', 'fill')], ['green', 'red']);
  assert.equal(vaut([[true, 'green']], false, 'bool', 'fill'), undefined);
  assert.equal(vaut(map, 1, 'bool', 'fill'), undefined);
});
essai('un nombre, d\'une ligne à la suivante', () => {
  const map = [[0, 90], [100, 0]];
  assert.deepEqual([0, 50, 100, -5, 250].map((x) => vaut(map, x, 'f64')), [90, 45, 0, 90, 0]);
  assert.deepEqual([Infinity, -Infinity].map((x) => vaut(map, x, 'f64')), [0, 90]);
  assert.equal(vaut(map, NaN, 'f64'), undefined);
  assert.equal(vaut([[10, 5]], 3, 'i32'), 5);
  // L'ordre où les lignes sont écrites ne compte pas ; deux au même endroit font une marche.
  assert.deepEqual([4, 10, 15].map((x) => vaut([[20, 60], [10, 30], [0, 0], [10, 50]], x, 'f64')), [12, 50, 55]);
});
essai('un nombre entier de pixels', () => {
  const map = [[0, 0], [3, 10]];
  assert.deepEqual([1, 2].map((x) => vaut(map, x, 'i32', 'w')), [3, 7]);
  assert.deepEqual([0.15, 0.45].map((x) => vaut([[0, 0], [1, 10]], x, 'f64', 'x')), [2, 5]);
  assert.equal(vaut([[0, 0], [1, -1]], 0.5, 'f64', 'x'), 0);           // la moitié va vers le haut, comme dans la fenêtre de bureau
  assert.ok(Math.abs(vaut(map, 1, 'i32') - 10 / 3) < 1e-9);
});
essai('un nombre, par paliers', () => {
  const map = [[60, 'amber'], [0, 'green'], [80, 'red']];
  assert.deepEqual([-1, 0, 59.9, 60, 80, 1e9].map((x) => vaut(map, x, 'f64', 'fill')), [undefined, 'green', 'green', 'amber', 'red', 'red']);
  assert.deepEqual([0, 5].map((x) => vaut([[0, true], [5, false]], x, 'u8', 'invisible')), [true, false]);
  // Le réglage de la fiche parmi des nombres : par paliers aussi.
  assert.deepEqual([0, 5, 10].map((x) => vaut([[0, 3], [10, null]], x, 'f64', 'borderWidth')), [3, 3, undefined]);
});
essai('un entier de 64 bits en texte', () => {
  assert.equal(vaut([[0, 0], [2 ** 60, 1024]], String(2 ** 59), 'i64'), 512);
  assert.equal(vaut([[0, 1]], '', 'i64'), undefined);
});
essai('un texte, une énumération', () => {
  const map = [['marche', 'green'], ['', 'red']];
  assert.deepEqual(['marche', 'Marche', ''].map((x) => vaut(map, x, 'string', 'fill')), ['green', undefined, 'red']);
  const types = [{ id: 't1', name: 'Mode', kind: 'enum', values: [{ id: 'm1', name: 'Arrêt', value: 0 }, { id: 'm2', name: 'Marche', value: 4 }] }];
  setNamedTypes(() => types);
  assert.deepEqual([readOf('Mode'), readOf('Mode[]'), readOf('c64'), readOf('f32'), readOf('string'), readOf('')], ['exact', '', '', 'along', 'exact', '']);
  assert.equal(vaut([['m2', 'green']], 'm2', 'Mode', 'fill'), 'green');
});
essai('ce qui ne se lit pas', () => {
  assert.deepEqual(rulesOf({ rules: [null, 3, {}, { key: 'fill', var: 'a' }, { key: 'fill', var: 'a', map: [] }] }), [{ key: 'fill', var: 'a', map: [] }]);
  assert.deepEqual(rulesOf({ rules: 'non' }), []);
  assert.deepEqual(rulesOf(null), []);
  assert.equal(vaut([], 3, 'f64'), undefined);
  assert.equal(vaut([[1], 'x', [0, 7, 8]], 3, 'f64'), undefined);
  assert.deepEqual([vaut([['a', 1], [0, 7]], 3, 'f64'), vaut([[0, 7], ['a', 1]], 3, 'f64')], [7, 7]);
  assert.equal(vaut([[0, 1]], [3], 'f64[]'), undefined);
});
essai('les réglages d\'un élément', () => {
  const item = {
    rules: [
      { key: 'fill', var: 'marche', map: [[true, 'green'], [false, null]] }, { key: 'fill', var: 'alarme', map: [[true, 'red']] },
      { key: 'angle', var: 'position', map: [[0, 90], [100, 0]] }, { key: 'x', var: 'inconnue', map: [[0, 0]] },
    ],
  };
  const avec = (dit) => ruledProps(item, (id) => dit[id]);
  const [oui, non] = [{ value: true, type: 'bool' }, { value: false, type: 'bool' }];
  assert.deepEqual(avec({ marche: oui, alarme: non, position: { value: 25, type: 'f64' } }), { fill: 'green', angle: 67.5 });
  assert.deepEqual(avec({ marche: oui, alarme: oui }), { fill: 'red' });
  assert.deepEqual(avec({ marche: non, alarme: non }), {});
  assert.deepEqual(avec({}), {});
  assert.deepEqual(ruledProps({}, () => oui), {});
});
essai('une place, en décalage de celle de la fiche', () => {
  const item = { x: 40, y: 20, w: 10, rules: ['x', 'y', 'w'].map((key) => ({ key, var: 'v', map: [[0, 0], [100, key === 'y' ? -50 : 80]] })) };
  const a = (value) => ruledProps(item, () => ({ value, type: 'f64' }));
  assert.deepEqual([a(0), a(50)], [{ x: 40, y: 20, w: 0 }, { x: 80, y: -5, w: 40 }]);
  assert.deepEqual(ruledProps({ rules: item.rules.slice(0, 1) }, () => ({ value: 50, type: 'f64' })), { x: 40 });   // une fiche sans place
  const dit = { x: 40, rules: [{ key: 'x', var: 'v', map: [[true, 'ici'], [false, 5]] }] };
  assert.deepEqual([true, false].map((value) => ruledProps(dit, () => ({ value, type: 'bool' }))), [{}, { x: 45 }]);   // ce qui n'est pas un nombre ne déplace rien
});
essai('les images que nomment ses règles', () => {
  const image = { kind: 'image', src: 'a.png', rules: [{ key: 'src', var: 'v', map: [[true, 'b.png'], [false, null]] }, { key: 'alt', var: 'v', map: [[true, 'a.png']] }] };
  assert.deepEqual([picturesOf(image), picturesOf({ ...image, kind: 'shape' }), picturesOf({ kind: 'image' })], [['a.png', 'b.png'], [], []]);
  const noms = (dit) => pictured(image, (nom) => dit[nom]);
  assert.deepEqual(noms({ 'a.png': 'a-2.png', 'b.png': 'b-2.png' }), { kind: 'image', src: 'a-2.png', rules: [{ key: 'src', var: 'v', map: [[true, 'b-2.png'], [false, null]] }, image.rules[1]] });
  assert.deepEqual(noms({}), { kind: 'image', rules: [{ key: 'src', var: 'v', map: [[true, null], [false, null]] }, image.rules[1]] });   // elle n'en a plus aucune
});
essai('un angle dans le tour', () => {
  assert.deepEqual([0, 190, -180, 360, -90, 725, 12.344].map(inTurn), [0, -170, 180, 0, -90, 5, 12.34]);
  assert.deepEqual([['line', 450], ['panel', 45], ['image', undefined]].map(([decor, angle]) => angleOf({ decor, props: { angle } })), [90, 0, 0]);   // un panneau ne tourne pas
});
essai('une boîte tournée', () => {
  const boite = { x: 100, y: 100, w: 100, h: 40 };
  const droit = (l) => l.map((n) => Math.round(n * 1000) / 1000 + 0);
  assert.deepEqual([0, 90, -30, 30].map((angle) => boundsOf(boite, angle)), [boite, { x: 130, y: 70, w: 40, h: 100 }, { x: 97, y: 78, w: 106, h: 84 }, { x: 97, y: 78, w: 106, h: 84 }]);
  // À un quart de tour, son côté droit est en bas : l'allonger la fait descendre, et son autre bout ne bouge pas.
  assert.deepEqual([0, 90, -90].map((angle) => cornerFor(boite, { w: 140, h: 40 }, angle)), [{ x: 100, y: 100 }, { x: 80, y: 120 }, { x: 80, y: 80 }]);
  assert.deepEqual([droit(stepAlong(0, 10, 90)), droit(stepAlong(10, 0, 90)), droit(stepAlong(3, 4, 0))], [[10, 0], [0, -10], [3, 4]]);
});
console.log(`règles : ${combien} essais`);
