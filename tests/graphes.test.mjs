// Ce que les graphes calculent (0.60), sans navigateur, sous Node : ce qu'un type permet de tracer, les courbes d'une
// valeur, les échelles et leurs graduations, l'allègement d'une longue courbe, le point sous le pointeur, la trace d'un
// graphe déroulant, les valeurs en colonnes (web/js/plot.js) ; les formes d'un indicateur (web/js/elements.js n'est pas
// chargé ici : il lui faut un navigateur).
//
//     node tests/graphes.test.mjs     (lancé par tests/test_graphes_editeur.py)
import assert from 'node:assert/strict';

const P = await import('../web/js/plot.js');

let checks = 0;
const eq = (a, b, what) => {
  checks++;
  assert.deepEqual(a, b, what);
};
const ok = (v, what) => {
  checks++;
  assert.ok(v, what);
};

// Les types d'un projet : un signal, des abscisses et des ordonnées, un point, et deux clusters qui ne se tracent pas.
const TYPES = {
  Signal: [{ id: 'f1', name: 'Y', type: 'f64[]' }, { id: 'f2', name: 't0', type: 'f64' }, { id: 'f3', name: 'dt', type: 'f64' }],
  Releve: [{ id: 'a', name: 'valeurs', type: 'i16[]' }, { id: 'b', name: 'Pas', type: 'f32' }, { id: 'c', name: 'voie', type: 'string' }],
  Courbe: [{ id: 'a', name: 'X', type: 'f64[]' }, { id: 'b', name: 'Y', type: 'i32[]' }],
  Point: [{ id: 'x', name: 'x', type: 'f64' }, { id: 'y', name: 'y', type: 'f32' }],
  Mesure: [{ id: 'f1', name: 'valeur', type: 'f64' }, { id: 'f2', name: 'nom', type: 'string' }],
  Deux: [{ id: 'f1', name: 'a', type: 'f64[]' }, { id: 'f2', name: 'b', type: 'f64[]' }, { id: 'f3', name: 'dt', type: 'f64' }],
  Sans: [{ id: 'f1', name: 'Y', type: 'f64[]' }, { id: 'f2', name: 'gain', type: 'f64' }],
};
const F = (name) => TYPES[name] || [];

// --- Ce qu'un type permet de tracer ------------------------------------------------------------------------------------
const styles = (t) => P.plotStyles(t, F);
eq(styles('f64'), ['chart'], 'un nombre : un graphe déroulant');
eq(styles('i32'), ['chart']);
eq(styles('u8'), ['chart']);
eq(styles('f32'), ['chart']);
eq(styles('f64[]'), ['graph'], 'un tableau : un graphe');
eq(styles('u16[]'), ['graph']);
eq(styles('f64[][]'), ['graph', 'xy'], 'deux dimensions : une courbe par ligne, ou la première en abscisses');
eq(styles('mat'), ['graph', 'xy']);
eq(styles('f64[][][]'), [], 'trois dimensions ne se tracent pas');
eq(styles('c64[]'), ['xy', 'graph'], 'des complexes : un graphe XY d\'abord');
eq(styles('c64[][]'), ['xy']);
eq(styles('c64'), []);
eq(styles('bool'), []);
eq(styles('bool[]'), []);
eq(styles('string'), []);
eq(styles('string[]'), []);
eq(styles('dict<string,f64>'), []);
eq(styles('auto'), []);
eq(styles(''), []);
eq(styles('Signal'), ['graph'], 'un signal');
eq(styles('Signal[]'), ['graph'], 'des signaux');
eq(styles('Signal[][]'), []);
eq(styles('Releve'), ['graph'], 'un signal par ses champs : un seul tableau de nombres, un pas nommé « Pas »');
eq(styles('Courbe'), ['xy'], 'des abscisses et des ordonnées');
eq(styles('Courbe[]'), ['xy']);
eq(styles('Point'), [], 'un point seul ne se trace pas');
eq(styles('Point[]'), ['xy'], 'des points');
eq(styles('Mesure'), []);
eq(styles('Mesure[]'), []);
eq(styles('Deux'), [], 'deux tableaux et un pas : ni un signal, ni des abscisses et des ordonnées');
eq(styles('Sans'), [], 'un tableau sans pas : pas un signal');
eq(P.plotStyles('Signal', null), [], 'sans les champs, un cluster n\'a pas de graphe');
eq(P.shapeOf('Signal', F), { kind: 'signal', y: 'f1', dt: 'f3', t0: 'f2' });
eq(P.shapeOf('Releve', F), { kind: 'signal', y: 'a', dt: 'b', t0: null });
eq(P.shapeOf('Courbe', F), { kind: 'xy', x: 'a', y: 'b' });
eq(P.shapeOf('Point', F), { kind: 'point', x: 'x', y: 'y' });
eq(P.shapeOf('Mesure', F), null);
eq(P.shapeOf('Absent', F), null);
eq([P.isSignal('Signal', F), P.isSignal('Signal[]', F), P.isSignal('Courbe', F), P.isSignal('f64[]', F), P.isSignal('Signal', null)], [true, true, false, false, false]);
for (const name of ['dt', 'DT', 'dx', 'pas', ' Pas ']) {
  eq(P.shapeOf('T', () => [{ id: 'a', name: 'v', type: 'f64[]' }, { id: 'b', name, type: 'f64' }])?.kind, 'signal', name);
}
for (const name of ['t0', 'x0', 'Origine']) {
  eq(P.shapeOf('T', () => [{ id: 'a', name: 'v', type: 'f64[]' }, { id: 'b', name: 'dt', type: 'f64' }, { id: 'c', name, type: 'i32' }])?.t0, 'c', name);
}
eq(P.shapeOf('T', () => [{ id: 'a', name: 'v', type: 'f64[]' }, { id: 'b', name: 'dt', type: 'string' }]), null, 'un pas qui n\'est pas un nombre');

// --- Les courbes d'une valeur --------------------------------------------------------------------------------------------
const show = (list) => list.map((s) => [s.name, s.x ? [...s.x] : [s.x0, s.dx], [...s.y]]);
const S = (style, type, value, opts = {}) => show(P.seriesOf(style, type, value, F, opts));
eq(S('graph', 'f64[]', [1, 2, NaN, 4], { name: 'u', x0: 10, dx: 0.5 }), [['u', [10, 0.5], [1, 2, NaN, 4]]], 'un tableau : ses abscisses sont régulières');
eq(S('graph', 'f64[]', [1, 2], { name: 'u', dx: 0 }), [['u', [0, 1], [1, 2]]], 'un pas nul vaut 1');
eq(S('graph', 'f64[]', [1, 2], { x0: NaN, dx: 'x' }), [['', [0, 1], [1, 2]]]);
eq(S('graph', 'i64[]', ['9007199254740993', 2, null, Infinity]), [['', [0, 1], [9007199254740992, 2, NaN, Infinity]]], 'un grand entier arrive en texte');
eq(S('graph', 'f64[]', null), [['', [0, 1], []]], 'pas encore de valeur : une courbe vide');
eq(S('graph', 'mat', [[1, 2], [3, 4]], { name: 'm' }), [['m, ligne 0', [0, 1], [1, 2]], ['m, ligne 1', [0, 1], [3, 4]]], 'une matrice : une courbe par ligne');
eq(S('graph', 'f64[][]', [[1], [2, 3], []]), [['ligne 0', [0, 1], [1]], ['ligne 1', [0, 1], [2, 3]], ['ligne 2', [0, 1], []]]);
eq(S('graph', 'c64[]', [[1, 2], [3, 4]], { name: 'z' }), [['z, réel', [0, 1], [1, 3]], ['z, imaginaire', [0, 1], [2, 4]]], 'des complexes sur un graphe : deux courbes');
eq(S('graph', 'Signal', { f1: [1, 2, 3], f2: 5, f3: 0.25 }, { name: 's', x0: 99, dx: 99 }), [['s', [5, 0.25], [1, 2, 3]]], 'un signal a ses abscisses, quels que soient les réglages');
eq(S('graph', 'Signal', {}), [['', [0, 1], []]]);
eq(S('graph', 'Signal', null), [['', [0, 1], []]]);
eq(S('graph', 'Releve', { a: [1, 2], b: 0.5 }), [['', [0, 0.5], [1, 2]]], 'sans origine : 0');
eq(S('graph', 'Signal[]', [{ f1: [1], f3: 0 }, { f1: [2, 3], f2: 1, f3: -2 }], { name: 's' }), [['s, signal 0', [0, 1], [1]], ['s, signal 1', [1, -2], [2, 3]]]);
eq(S('graph', 'Point[]', [{ x: 1, y: 2 }]), [], 'ce style ne convient pas à ce type : aucune courbe');
eq(S('graph', 'f64', 3), []);
eq(S('xy', 'c64[]', [[1, 2], [3, 4], [NaN, 0]], { name: 'z' }), [['z', [1, 3, NaN], [2, 4, 0]]], 'des complexes : réel en X, imaginaire en Y');
eq(S('xy', 'c64[][]', [[[1, 2]], [[3, 4], [5, 6]]]), [['ligne 0', [1], [2]], ['ligne 1', [3, 5], [4, 6]]]);
eq(S('xy', 'f64[][]', [[0, 1, 2], [5, 6, 7], [8, 9]], { name: 'q' }), [['q, ligne 1', [0, 1, 2], [5, 6, 7]], ['q, ligne 2', [0, 1], [8, 9]]], 'la première ligne donne les abscisses');
eq(S('xy', 'mat', [[0, 1]]), [], 'des abscisses sans ordonnées');
eq(S('xy', 'Courbe', { a: [0, 1, 2], b: [5, 6] }, { name: 'c' }), [['c', [0, 1], [5, 6]]], 'la plus courte des deux listes décide');
eq(S('xy', 'Courbe[]', [{ a: [0], b: [1] }, { a: [2], b: [3] }]), [['courbe 0', [0], [1]], ['courbe 1', [2], [3]]]);
eq(S('xy', 'Point[]', [{ x: 1, y: 2 }, { x: 3, y: 4 }, {}], { name: 'p' }), [['p', [1, 3, NaN], [2, 4, NaN]]]);
eq(S('xy', 'f64[]', [1, 2]), []);
eq(S('chart', 'f64', 3), [], 'un graphe déroulant ne lit pas sa valeur : il a sa trace');
const one = P.seriesOf('graph', 'f64[]', [5, 6, 7], F, { x0: 2, dx: 3 })[0];
eq([P.xAt(one, 0), P.xAt(one, 2)], [2, 8]);

// --- Échelles ----------------------------------------------------------------------------------------------------------
eq(P.extent(P.seriesOf('graph', 'f64[]', [1, 2, NaN, -4, Infinity], F, { x0: 10, dx: 0.5 })), { xMin: 10, xMax: 11.5, yMin: -4, yMax: 2 }, 'ce qui n\'est pas fini ne compte pas');
eq(P.extent([]), null);
eq(P.extent(P.seriesOf('graph', 'f64[]', [NaN], F)), null);
eq(P.extent(P.seriesOf('xy', 'c64[]', [[1, 5], [NaN, 9], [-2, 7]], F)), { xMin: -2, xMax: 1, yMin: 5, yMax: 7 }, 'un point sans abscisse ne compte pas');
eq([P.niceStep(1, 5), P.niceStep(100, 5), P.niceStep(11.1, 6), P.niceStep(0.00037, 5), P.niceStep(0, 5), P.niceStep(NaN, 5), P.niceStep(7, 0)], [0.2, 20, 2, 0.0001, 1, 1, 10]);
eq(P.ticksOf(0, 1, 5), { step: 0.2, ticks: [0, 0.2, 0.4, 0.6, 0.8, 1] }, 'des multiples nets : 0.6, pas 0.6000000000000001');
eq(P.ticksOf(-4, 8, 6).ticks, [-4, -2, 0, 2, 4, 6, 8]);
eq(P.ticksOf(0.3, 2.1, 4).ticks, [0.5, 1, 1.5, 2]);
eq(P.ticksOf(-2.014, 2.014, 0, 0.5), { step: 0.5, ticks: [-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2] }, 'un pas donné : celui de l\'autre axe, sur un repère orthonormé');
ok(P.ticksOf(0, 1e9, 1e6).ticks.length <= 200, 'jamais plus de deux cents graduations');
ok(Object.is(P.ticksOf(-1, 1, 4).ticks[2], 0), 'zéro est zéro, pas −0');
eq(P.niceRange(-3.2, 7.9, 6), [-4, 8]);
eq(P.niceRange(0, 1, 5), [0, 1]);
eq(P.niceRange(5, 5, 4), [4.5, 5.5], 'une étendue nulle s\'ouvre autour de sa valeur');
eq(P.niceRange(0, 0, 4), [-1, 1]);
eq(P.niceRange(-2, -2, 4), [-2.2, -1.8]);
const texts = (a, b, n) => {
  const t = P.ticksOf(a, b, n);
  return t.ticks.map((v) => P.tickText(v, t.step, Math.max(Math.abs(a), Math.abs(b))));
};
eq(texts(0, 1, 5), ['0.0', '0.2', '0.4', '0.6', '0.8', '1.0'], 'les mêmes décimales pour toutes');
eq(texts(0, 100, 5), ['0', '20', '40', '60', '80', '100']);
eq(texts(-0.02, 0.02, 4), ['-0.02', '-0.01', '0.00', '0.01', '0.02']);
eq(texts(1e6, 5e6, 4), ['1e6', '2e6', '3e6', '4e6', '5e6'], 'un grand nombre : le même exposant pour toutes');
eq(texts(0, 0.0004, 4), ['0', '1e-4', '2e-4', '3e-4', '4e-4']);
eq(texts(-1e-7, 1e-7, 4), ['-1.0e-7', '-0.5e-7', '0', '0.5e-7', '1.0e-7']);
eq(P.tickText(NaN, 1, 1), '');
eq([0, 1.5, -2.25e-7, 123456789, 1 / 3, NaN, Infinity, -Infinity, 1e-4, 999999.4, 1234567].map(P.readText),
  ['0', '1.5', '-2.25e-7', '1.2346e+8', '0.333333', 'NaN', '+∞', '−∞', '0.0001', '999999', '1.2346e+6']);

// --- Alléger une longue courbe ---------------------------------------------------------------------------------------------
const wave = { name: 'a', x: null, y: Float64Array.from({ length: 1000 }, (_, i) => (i === 500 ? NaN : Math.sin(i / 10))), x0: 0, dx: 1 };
const cols = P.thin(wave, 0, 1000, 0, 999, 10);
eq(cols.length, 10, 'une entrée par colonne');
eq(cols.map((c) => c.col), [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]);
eq(cols.map((c) => c.gap), [true, false, false, false, false, true, false, false, false, false], 'la première, et celle qui suit une valeur non finie');
for (const c of cols) ok(c.lo <= c.first && c.first <= c.hi && c.lo <= c.last && c.last <= c.hi && c.lo < -0.99 && c.hi > 0.99, 'le plus bas et le plus haut de chaque colonne y sont');
const flat = { name: '', x: null, y: Float64Array.from([1, 2, 3, 4]), x0: 0, dx: 1 };
eq(P.thin(flat, 0, 4, 0, 3, 100).map((c) => [c.col, c.first]), [[0, 1], [33, 2], [66, 3], [99, 4]], 'moins de points que de colonnes : un par point');
eq(P.thin(flat, 1, 3, 0, 3, 2).map((c) => [c.col, c.lo, c.hi]), [[0, 2, 2], [1, 3, 3]], 'seuls les points demandés');
eq(P.thin({ ...flat, y: Float64Array.from([NaN, NaN]) }, 0, 2, 0, 1, 4), []);
const timed = { name: '', x: Float64Array.from({ length: 1000 }, (_, i) => i * 2), y: wave.y, x0: 0, dx: 1 };
eq(P.span(wave, 100.5, 200.2), [99, 203], 'un voisin de chaque côté, pour que la courbe entre et sorte du cadre');
eq(P.span(timed, 100.5, 200.2), [50, 102]);
eq(P.span(wave, -50, 5000), [0, 1000]);
eq(P.span(wave, 5000, 6000), [1000, 1000], 'un cadre au-delà de la courbe : rien');
eq(P.span(wave, -100, -50), [0, 0]);
eq(P.span({ ...wave, y: new Float64Array(0) }, 0, 10), [0, 0]);
eq(P.span({ ...flat, x0: 10, dx: -1 }, 7.5, 9.5), [0, 4], 'un pas négatif : des abscisses décroissantes');

// --- Sous le pointeur ----------------------------------------------------------------------------------------------------
eq([P.nearestIndex(wave, 41.6), P.nearestIndex(wave, -3), P.nearestIndex(wave, 1e9), P.nearestIndex(timed, 41.6), P.nearestIndex(timed, 43.2), P.nearestIndex(timed, -1), P.nearestIndex(timed, 1e9)],
  [42, 0, 999, 21, 22, 0, 999]);
eq(P.nearestIndex({ ...wave, y: new Float64Array(0) }, 3), -1);
const cloud = P.seriesOf('xy', 'c64[][]', [[[0, 0], [10, 10]], [[5, 5], [NaN, 1]]], F);
eq(P.nearestPoint(cloud, (x) => x * 10, (y) => 100 - y * 10, 52, 48), { series: 1, index: 0, d2: 8 });
eq(P.nearestPoint(cloud, (x) => x * 10, (y) => 100 - y * 10, 1, 99), { series: 0, index: 0, d2: 2 });
eq(P.nearestPoint([], (x) => x, (y) => y, 0, 0), null);

// --- La trace d'un graphe déroulant ----------------------------------------------------------------------------------------
const tr = P.newTrail();
eq(P.feedTrail(tr, 0, [0.1, 1, 0.2, 2, 0.3, null], 100), 3, 'trois écritures');
eq(P.feedTrail(tr, 1, [0.2, 2, 0.3, null, 0.4, 4], 100), 1, 'ce qu\'on a déjà est passé : le dernier état est relu entier');
eq(P.feedTrail(tr, 0, [0.1, 1], 100), 0);
eq([tr.n, tr.v, tr.count, tr.seen], [[0, 1, 2, 3], [1, 2, NaN, 4], 4, 4]);
eq(P.feedTrail(tr, 10, [1, 10], 100), 1, 'six écritures ont échappé : une coupure');
eq([tr.n, tr.v, tr.count, tr.seen], [[0, 1, 2, 3, 9, 10], [1, 2, NaN, 4, NaN, 10], 11, 11]);
ok(Number.isFinite(tr.t[4]) && tr.t[4] === tr.t[3], 'la coupure garde l\'instant du point d\'avant : le temps reste croissant');
P.startTrail(tr);
eq([tr.seen, tr.tBase], [0, 1], 'une exécution de plus : son temps repart d\'où la précédente s\'est arrêtée');
eq(P.feedTrail(tr, 0, [0.5, 7], 4), 1);
eq([tr.n, tr.t, tr.v, tr.count], [[3, 9, 10, 11], [0.4, 0.4, 1, 1.5], [4, NaN, 10, 7], 12], 'on garde les quatre dernières');
eq(show([P.trailSeries(tr, 'v', 'time', 3), P.trailSeries(tr, 'v', 'index', 10), P.trailSeries(null, 'w', 'index', 10)]),
  [['v', [0.4, 1, 1.5], [NaN, 10, 7]], ['v', [3, 9, 10, 11], [4, NaN, 10, 7]], ['w', [], []]]);
// Le diagramme l'a effacée, trois écritures faites, à l'instant 3,5 : elle repart de rien, ses numéros et son temps aussi.
const gone = P.newTrail();
P.feedTrail(gone, 0, [1, 10, 2, 20, 3, 30], 100);
P.wipeTrail(gone, 3, 3.5);
eq([gone.n, gone.t, gone.v], [[], [], []], 'il n\'en reste rien');
eq(P.feedTrail(gone, 1, [2, 20, 3, 30, 4, 40, 5, 50], 100), 2, 'un état relu entier ne ramène pas ce qui est effacé');
eq([gone.n, gone.t, gone.v], [[0, 1], [0.5, 1.5], [40, 50]]);
const lone = P.newTrail();
eq(P.feedTrail(lone, 5, [0, 1], 10), 1, 'une trace vide ne commence pas par une coupure');
eq([lone.n, lone.v], [[5], [1]]);
eq(P.feedTrail(P.newTrail(), 0, null, 10), 0);
eq(P.feedTrail(P.newTrail(), 0, [1], 10), 0, 'un instant sans valeur');
const big = P.newTrail();
for (let k = 0; k < 50; k++) P.feedTrail(big, k * 100, Array.from({ length: 200 }, (_, i) => (i % 2 ? k * 100 + (i >> 1) : 0.001 * (k * 100 + (i >> 1)))), 64);
eq([big.v.length, big.v[0], big.v[63], big.count], [64, 4936, 4999, 5000], 'cinq mille écritures, soixante-quatre gardées');

// --- Les valeurs en colonnes -----------------------------------------------------------------------------------------------
eq(P.tableText(P.seriesOf('graph', 'mat', [[1, 2], [3, NaN]], F, { name: 'm', x0: 1, dx: 0.5 }), 't'), 't\tm, ligne 0\tm, ligne 1\n1\t1\t3\n1.5\t2\t\n', 'les mêmes abscisses : une seule colonne');
eq(P.tableText(P.seriesOf('xy', 'f64[][]', [[0, 1, 2], [5, 6, 7], [8, 9]], F)), 'x\tligne 1\tx\tligne 2\n0\t5\t0\t8\n1\t6\t1\t9\n2\t7\t\t\n', 'sinon chacune les siennes');
eq(P.tableText(P.seriesOf('graph', 'f64[]', [1.5], F)), 'x\tcourbe 1\n0\t1.5\n');
eq(P.tableText([]), '');

// --- Couleurs et marques ---------------------------------------------------------------------------------------------------
eq(P.COLORS.length, 8);
eq(new Set(P.COLORS).size, 8);
eq([P.colorOf(0), P.colorOf(7), P.colorOf(8), P.colorOf(40)], [P.COLORS[0], P.COLORS[7], P.GREY, P.GREY], 'au-delà de la huitième, une courbe est grise : les couleurs ne se recyclent pas');
// Sur un fond sombre : les mêmes teintes dans le même ordre, à un autre pas ; le gris reste le gris.
eq(P.COLORS_DARK.length, 8);
eq(new Set([...P.COLORS, ...P.COLORS_DARK]).size, 16, 'aucune couleur du thème clair ne sert telle quelle sur un fond sombre');
eq([P.colorOf(0, true), P.colorOf(7, true), P.colorOf(8, true)], [P.COLORS_DARK[0], P.COLORS_DARK[7], P.GREY]);
eq([P.colorOf(3, false), P.colorOf(3)], [P.COLORS[3], P.COLORS[3]], 'sans le dire, c\'est le thème clair');
eq(new Set(P.MARKS).size, 8);

console.log(`graphes : ${checks} contrôles, types, courbes, échelles, allègement, pointeur, trace, colonnes.`);
