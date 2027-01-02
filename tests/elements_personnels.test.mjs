// Les éléments d'IHM que l'utilisateur compose et garde, sans la page (web/js/ownmodel.js) : garder un groupe d'éléments, le
// poser en un bloc, lier ses valeurs, l'étirer, le reprendre quand son modèle a changé, le défaire. Lancé par
// tests/test_elements_personnels.py, sous Node.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const {
  stemOf, addValue, modelOf, valuesShown, captured, settled, isBlock, isWrapper, blockOf, newBlock, valueNames, suits, linkBlock, resizeBlock,
  sourceOf, isStale, refreshBlock, loosenBlock, clickedIn, deeperIn, blocksAround, valueAt, valueFor, copyNames, newNames, followNames, blocksOf, tidyBlocks,
  roled, keepRoles, valuesOf, variableFor, blockFor, piecesApart, viewLike,
} = await import('../web/js/ownmodel.js');
const { viewItems, holdersOf } = await import('../web/js/viewsheet.js');
const { sheetItems } = await import('../web/js/sheet.js');
const { setCodeTable, codeProject, ownToCode, codeToOwn, recast, reranked } = await import('../web/js/codeui.js');
const { setNamedTypes } = await import('../web/js/types.js');

const clone = (o) => JSON.parse(JSON.stringify(o));
const fields = () => [];
const said = (items) => new Map(items.map((it) => [it.id, it]));
let count = 0;
const essai = (name, fn) => {
  try {
    fn();
    count += 1;
  } catch (e) {
    e.message = `${name} : ${e.message}`;
    throw e;
  }
};

// Les variables d'un programme, avec le rôle que la vue leur donne.
const VARIABLES = [
  { id: 'v1', name: 'Température', scope: 'out', type: 'f64', role: 'indicator' },
  { id: 'v2', name: 'alarme haute', scope: 'local', type: 'bool', role: 'indicator' },
  { id: 'v3', name: 'consigne', scope: 'in', type: 'i32', role: 'control', base: 'hex' },
  { id: 'v4', name: 'pression', scope: 'local', type: 'f64', role: 'indicator' },
  { id: 'v5', name: 'page', scope: 'local', type: 'string', role: 'control' },
  { id: 'v6', name: 'mode', scope: 'local', type: 'Mode', role: 'control' },   // un cluster du projet
  { id: 'g1', name: 'arrêt', scope: 'global', type: 'bool', role: 'control' },
  { id: 'g2', name: 'seuil', scope: 'global', type: 'f64', role: 'indicator', const: true },
];
const VUE = [
  { id: 'panneau4', kind: 'panel', x: 100, y: 60, w: 300, h: 200, text: 'Voie', in: 'onglets1', page: 'p2', tab: 3 },
  { id: 'cadran7', kind: 'gauge', var: 'v1', x: 10, y: 10, in: 'panneau4', design: 'soft', max: 80, on: 'Au changement', onClick: 'Au clic' },
  { id: 'voyant3', kind: 'led', var: 'v2', role: 'indicator', x: 10, y: 180, in: 'panneau4', onColor: '#ff0000' },
  { id: 'titre', kind: 'label', x: 420, y: 60, text: 'Four', screen: 'reglages' },
  { id: 'champ12', kind: 'field', var: 'v3', x: 420, y: 90, w: 120 },
  { id: 'courbe1', kind: 'chart', var: 'v1', more: ['v4', 'absente'], x: 420, y: 150, w: 200, h: 100 },
  { id: 'voyant9', kind: 'led', x: 0, y: 0 },
  { id: 'voyant8', kind: 'led', x: 30, y: 0, label: 'Prêt' },
  { id: 'onglets1', kind: 'tabs', x: 0, y: 0, w: 640, h: 480, pages: [{ id: 'p1', title: 'Un' }, { id: 'p2', title: 'Deux' }], var: 'v5' },
];
const BOITES = new Map([
  ['panneau4', { x: 100.4, y: 91.6, w: 300, h: 200 }], ['cadran7', { x: 111, y: 130, w: 200, h: 172 }], ['voyant3', { x: 111, y: 300, w: 150, h: 26 }],
  ['titre', { x: 420, y: 60, w: 34.2, h: 19 }], ['champ12', { x: 420, y: 90, w: 120, h: 47.4 }], ['courbe1', { x: 420, y: 150, w: 200, h: 100 }],
  ['voyant9', { x: 0, y: 0, w: 150, h: 26 }], ['voyant8', { x: 30, y: 0, w: 150, h: 26 }], ['onglets1', { x: 0, y: 0, w: 640, h: 480 }],
]);
const garde = (keys, items = VUE, boxes = BOITES) => captured(items, keys, { boxes, variables: VARIABLES, fields });

essai('des noms', () => {
  assert.deepEqual(['Vanne', 'Température (°C)', '7 segments', 'Filaire', '', 'Ça & là', 'Un nom vraiment beaucoup trop long'].map((t) => stemOf(t)),
    ['vanne', 'temperature_c', 'segments', 'element', 'element', 'ca_la', 'un_nom_vraiment_beau']);
  const values = [];
  assert.deepEqual(['Voyant', 'Voyant', 'voyant', 'Débit'].map((n) => addValue(values, n, 'bool', false)).map((v) => [v.id, v.name]),
    [['voyant', 'Voyant'], ['voyant_2', 'Voyant 2'], ['voyant2', 'voyant'], ['debit', 'Débit']]);
  assert.deepEqual(addValue(values, 'mode', 'Mode', true), { id: 'mode', name: 'mode', role: 'control' });   // le type d'un projet n'en dit rien ailleurs
});

essai('garder un panneau et ce qu\'il contient', () => {
  const { element, images, left } = garde(['panneau4']);
  assert.deepEqual([images, left], [[], []]);
  assert.deepEqual([element.w, element.h], [301, 201]);   // 100,4 + 300 : au pixel d'après
  assert.deepEqual(element.values, [
    { id: 'temperature', name: 'Température', type: 'f64', role: 'indicator' }, { id: 'alarme_haute', name: 'alarme haute', type: 'bool', role: 'indicator' },
  ]);
  // Ni son conteneur, ni son rang, ni son VI de rappel ; ses pièces renumérotées, et une valeur à la place de chaque variable.
  assert.deepEqual(element.items, [
    { id: 'panneau1', kind: 'panel', x: 0, y: 1, w: 300, h: 200, text: 'Voie' },
    { id: 'cadran1', kind: 'gauge', x: 10, y: 10, in: 'panneau1', design: 'soft', max: 80, var: 'temperature', role: 'indicator' },
    { id: 'voyant1', kind: 'led', role: 'indicator', x: 10, y: 180, in: 'panneau1', onColor: '#ff0000', var: 'alarme_haute' },
  ]);
});

essai('garder des éléments épars, liés ou non', () => {
  const avant = clone(VUE);
  const { element } = garde(['voyant9', 'voyant8', 'champ12', 'courbe1', 'titre']);
  assert.deepEqual(VUE, avant);                    // la vue n'a pas changé
  assert.deepEqual([element.w, element.h], [620, 250]);
  assert.deepEqual(element.values, [
    { id: 'consigne', name: 'consigne', type: 'i32', role: 'control' }, { id: 'temperature', name: 'Température', type: 'f64', role: 'indicator' },
    { id: 'pression', name: 'pression', type: 'f64', role: 'indicator' }, { id: 'voyant', name: 'Voyant', type: 'bool', role: 'indicator' },
    { id: 'pret', name: 'Prêt', type: 'bool', role: 'indicator' },
  ]);
  assert.deepEqual(element.items, [
    { id: 'titre', kind: 'label', x: 420, y: 60, text: 'Four' },
    { id: 'champ1', kind: 'field', x: 420, y: 90, w: 120, var: 'consigne', role: 'control', base: 'hex' },   // la base que disait la variable
    { id: 'courbe1', kind: 'chart', x: 420, y: 150, w: 200, h: 100, var: 'temperature', role: 'indicator', more: ['pression'] },
    { id: 'voyant1', kind: 'led', x: 0, y: 0, var: 'voyant', role: 'indicator' },
    { id: 'voyant2', kind: 'led', x: 30, y: 0, var: 'pret', role: 'indicator' },             // son libellé est le nom de sa valeur
  ]);
  // Ils se comptent de leur coin commun, où qu'ils soient.
  assert.deepEqual(garde(['titre', 'champ12']).element.items.map((it) => [it.x, it.y]), [[0, 0], [0, 30]]);
});

essai('le nom des valeurs qu\'on garde', () => {
  const items = [
    { id: 'a', kind: 'gauge', var: 'v1', label: 'Four', x: 0, y: 0 }, { id: 'b', kind: 'field', var: 'v1', label: 'Le même', x: 0, y: 0 }, { id: 'c', kind: 'field', var: 'v4', label: 'Four', x: 0, y: 0 },
    { id: 'd', kind: 'led', var: 'v2', x: 0, y: 0 }, { id: 'e', kind: 'text', var: 'v5', label: 'Un libellé qui explique longuement ce que montre cet élément, et comment', x: 0, y: 0 },
  ];
  const garde2 = (keys) => captured(items, keys, { boxes: new Map(), variables: VARIABLES, fields }).element;
  const element = garde2(['a', 'b', 'c', 'd', 'e']);
  assert.deepEqual(element.values.map((v) => v.name), ['Four', 'pression', 'alarme haute', 'page']);
  // Le libellé qui est devenu celui de la valeur ne se répète pas ; les autres restent.
  assert.deepEqual(element.items.map((it) => it.label?.slice(0, 10)), [undefined, 'Le même', 'Four', undefined, 'Un libellé']);
  assert.deepEqual(newBlock({ ...element, name: 'Cuve' }).slice(1).map((it) => it.label?.slice(0, 10)), ['Four', 'Le même', 'Four', 'alarme hau', 'Un libellé']);
  // Seul, il garde le sien : d'office, il prendrait celui de sa variable.
  assert.deepEqual(garde2(['a']).items.map((it) => it.label), ['Four']);
});

essai('ce qui n\'entre pas dans un élément', () => {
  const items = [
    { id: 'retour', kind: 'goto', to: '-1', x: 0, y: 0 }, { id: 'ecrans1', kind: 'nav', x: 0, y: 40 },
    { id: 'reglages', kind: 'popup', x: 0, y: 500, w: 200, h: 100 }, { id: 'champ1', kind: 'field', in: 'reglages', x: 5, y: 5, var: 'v1' },
    { id: 'menu1', kind: 'menu', x: 0, y: 80, w: 320, h: 28, var: 'v5', menus: [{ id: 'f', title: 'Fichier', items: [{ id: 'o', title: 'Ouvrir', to: '#reglages' }, { sep: true }] }, { id: 'r', title: 'Réglages', to: '+1' }] },
    { id: 'logo', kind: 'image', src: 'logo.png', x: 400, y: 80, w: 50, h: 50 }, { id: 'logo2', kind: 'image', src: 'logo.png', x: 400, y: 80, w: 50, h: 50 },
  ];
  const tout = captured(items, items.map((it) => it.id), { boxes: new Map(), variables: VARIABLES, fields });
  assert.deepEqual(tout.left, ['retour', 'ecrans1', 'reglages', 'champ1']);
  assert.deepEqual(tout.images, ['logo.png']);
  assert.deepEqual(tout.element.items.map((it) => it.id), ['menu1', 'logo', 'logo1']);
  assert.deepEqual(tout.element.items[0].menus, [{ id: 'f', title: 'Fichier', items: [{ id: 'o', title: 'Ouvrir' }, { sep: true }] }, { id: 'r', title: 'Réglages' }]);
  assert.deepEqual(tout.element.values, [{ id: 'page', name: 'page', type: 'string', role: 'control' }]);
  assert.equal(captured(items, ['retour', 'reglages'], { boxes: new Map(), variables: VARIABLES, fields }), null);
  // Choisi dans sa fenêtre, un élément y entre : la fenêtre, elle, n'est pas choisie.
  assert.deepEqual(captured(items, ['champ1'], { boxes: new Map([['champ1', { x: 5, y: 540, w: 150, h: 47 }]]), variables: VARIABLES, fields }).element.items,
    [{ id: 'champ1', kind: 'field', x: 0, y: 0, var: 'temperature', role: 'indicator' }]);
});

essai('ce que montre une pièce', () => {
  const items = [
    { id: 'horloge1', kind: 'clock', x: 0, y: 0 }, { id: 'horloge2', kind: 'clock', var: 'g2', x: 0, y: 0 }, { id: 'cadran1', kind: 'gauge', var: 'v2', x: 0, y: 0 },
    { id: 'groupe1', kind: 'group', var: 'v6', x: 0, y: 0 }, { id: 'jauge1', kind: 'tank', var: 'partie', x: 0, y: 0 }, { id: 'bouton1', kind: 'button', var: 'g1', role: 'control', x: 0, y: 0 },
  ];
  const { element } = captured(items, items.map((it) => it.id), { boxes: new Map(), variables: VARIABLES, fields });
  assert.deepEqual(element.items.map((it) => [it.id, it.kind, it.var || '', it.role || '']), [
    ['horloge1', 'clock', '', ''], ['horloge2', 'clock', 'seuil', 'indicator'],
    ['cadran1', 'led', 'alarme_haute', 'indicator'],            // la forme sous laquelle on le voyait
    ['groupe1', 'group', 'mode', 'control'], ['jauge1', 'tank', 'reservoir', 'indicator'], ['bouton1', 'button', 'arret', 'control'],
  ]);
  assert.deepEqual(element.values.map((v) => [v.id, v.type || '']), [['seuil', 'f64'], ['alarme_haute', 'bool'], ['mode', ''], ['reservoir', 'f64'], ['arret', 'bool']]);
});

// Un modèle de deux pièces et un panneau, avec tout ce qu'une valeur peut lier.
const VANNE = {
  key: 'k1', name: 'Vanne 3 voies', what: 'Pour les essais', w: 240, h: 200, images: { 'corps.png': 'AAAA' },
  values: [
    { id: 'ouverte', name: 'Ouverte', type: 'bool', role: 'indicator' }, { id: 'position', name: 'Position', type: 'f64', role: 'indicator' },
    { id: 'consigne', name: 'Consigne', type: 'f64', role: 'control' }, { id: 'debit', name: 'Débit', type: 'f64', role: 'indicator' },
    { id: 'page', name: 'Page', type: 'string', role: 'control' },
  ],
  items: [
    { id: 'corps', kind: 'image', src: 'corps.png', x: 0, y: 0, w: 60, h: 60 },
    { id: 'panneau1', kind: 'panel', x: 0, y: 60, w: 240, h: 140 },
    { id: 'onglets1', kind: 'tabs', x: 9, y: 9, w: 220, h: 120, in: 'panneau1', var: 'page', pages: [{ id: 'p1', title: 'Un' }, { id: 'p2', title: 'Deux' }] },
    { id: 'voyant1', kind: 'led', var: 'ouverte', role: 'indicator', x: 100, y: 10 },
    { id: 'champ1', kind: 'field', var: 'consigne', role: 'control', x: 10, y: 10, w: 100, in: 'onglets1', page: 'p1' },
    { id: 'courbe1', kind: 'chart', var: 'position', role: 'indicator', more: ['debit'], x: 10, y: 10, w: 180, h: 60, in: 'onglets1', page: 'p2' },
  ],
};
const SEUL = { key: 'k2', name: 'Voie', w: 150, h: 47, values: [{ id: 'mesure', name: 'Mesure', type: 'f64', role: 'indicator' }], items: [{ id: 'afficheur1', kind: 'field', var: 'mesure', role: 'indicator', x: 0, y: 0, unit: 'bar' }] };

essai('poser un élément de plusieurs pièces', () => {
  const [root, ...pieces] = newBlock(VANNE, { taken: ['vanne_3_voies1', 'autre', 'vanne_3_voies2_corps'], images: { 'corps.png': 'corps-2.png' } });
  // Le modèle, sans ce qui n'est pas son dessin ; chaque pièce qui montre une valeur en a le nom pour libellé.
  const { what, images, ...from } = clone(VANNE);
  Object.assign(from.items[3], { label: 'Ouverte' });
  Object.assign(from.items[4], { label: 'Consigne' });
  Object.assign(from.items[5], { label: 'Position' });
  assert.deepEqual(root, { id: 'vanne_3_voies2', kind: 'panel', hollow: true, borderWidth: 0, w: 240, h: 200, from, links: {}, images: { 'corps.png': 'corps-2.png' } });
  assert.deepEqual(pieces.map((it) => [it.id, it.piece, it.in]), [
    ['vanne_3_voies2_corps2', 'corps', 'vanne_3_voies2'], ['vanne_3_voies2_panneau1', 'panneau1', 'vanne_3_voies2'],
    ['vanne_3_voies2_onglets1', 'onglets1', 'vanne_3_voies2_panneau1'], ['vanne_3_voies2_voyant1', 'voyant1', 'vanne_3_voies2'],
    ['vanne_3_voies2_champ1', 'champ1', 'vanne_3_voies2_onglets1'], ['vanne_3_voies2_courbe1', 'courbe1', 'vanne_3_voies2_onglets1'],
  ]);
  assert.deepEqual([pieces[0].src, pieces[4].page, pieces[3].role], ['corps-2.png', 'p1', 'indicator']);
  assert.ok(pieces.every((it) => !('var' in it) && !('more' in it)));
  root.from.items[0].x = 99;
  assert.equal(VANNE.items[0].x, 0);               // il a sa propre copie du modèle
});

essai('poser un élément d\'une seule pièce : le bloc, c\'est elle', () => {
  const [root, ...rest] = newBlock(SEUL);
  assert.deepEqual(rest, []);
  assert.deepEqual(root, { id: 'voie1', kind: 'field', role: 'indicator', x: 0, y: 0, unit: 'bar', piece: 'afficheur1', from: SEUL, links: {} });   // sa hauteur reste celle de son contenu
  // Un panneau, et ce qu'il tient.
  const { element } = garde(['panneau4']);
  const [panel, ...held] = newBlock({ ...element, name: 'Four' });
  assert.deepEqual([panel.id, panel.kind, panel.text, panel.piece, panel.w, panel.h], ['four1', 'panel', 'Voie', 'panneau1', 300, 200]);
  assert.deepEqual(held.map((it) => [it.id, it.in]), [['four1_cadran1', 'four1'], ['four1_voyant1', 'four1']]);
});

essai('le libellé d\'une pièce', () => {
  const dit = (items) => items.filter((it) => it.piece && it.kind !== 'panel').map((it) => [it.piece, it.label]);
  const element = { ...VANNE, items: [...VANNE.items.slice(0, 5), { ...VANNE.items[5], label: 'Course' }] };
  const items = newBlock(element);
  assert.deepEqual(dit(items), [['corps', undefined], ['onglets1', undefined], ['voyant1', 'Ouverte'], ['champ1', 'Consigne'], ['courbe1', 'Course']]);
  linkBlock(items, 'vanne_3_voies1', { ouverte: 'v2', consigne: 'v3' }, VARIABLES);
  assert.deepEqual(dit(items).slice(2), [['voyant1', 'Ouverte'], ['champ1', 'Consigne'], ['courbe1', 'Course']]);   // liée, elle reste comme on l'a composée
  // Il suit le nom de la valeur, sauf si on l'a changé ici.
  items.find((it) => it.piece === 'champ1').label = 'Cible';
  const renomme = { ...element, values: element.values.map((v) => ({ ...v, name: v.name + ' (V)' })) };
  assert.ok(isStale(items[0], renomme));
  refreshBlock(items, 'vanne_3_voies1', renomme, { variables: VARIABLES, fields });
  assert.deepEqual(dit(items).slice(2), [['voyant1', 'Ouverte (V)'], ['champ1', 'Cible'], ['courbe1', 'Course']]);
  // Une pièce seule n'en a pas d'autre que celui de sa variable, comme un élément ordinaire.
  assert.equal(newBlock(SEUL)[0].label, undefined);
});

essai('un rôle que le modèle tait', () => {
  const tu = { ...VANNE, items: VANNE.items.map(({ role, ...it }) => it) };
  assert.deepEqual(roled(tu.items, tu.values), VANNE.items);
  assert.deepEqual(newBlock(tu), newBlock(VANNE));
  assert.deepEqual(roled([{ id: 'a', kind: 'led', var: 'partie' }, { id: 'b', kind: 'field', var: 'consigne', role: 'indicator' }], VANNE.values),
    [{ id: 'a', kind: 'led', var: 'partie' }, { id: 'b', kind: 'field', var: 'consigne', role: 'indicator' }]);   // celui qu'il dit lui reste
  // Dans sa page, une valeur a le rôle de la première pièce qui la montre.
  const values = clone(VANNE.values);
  keepRoles(values, [{ id: 'a', kind: 'field', var: 'position', role: 'control' }, { id: 'b', kind: 'gauge', var: 'position', role: 'indicator' }, { id: 'c', kind: 'field', var: 'consigne' }, { id: 't', kind: 'tabs', var: 'page' }]);
  assert.deepEqual(values.map((v) => v.role), ['indicator', 'control', 'indicator', 'indicator', 'control']);
});

essai('dans quel bloc', () => {
  const items = [{ id: 'fond', kind: 'panel', x: 0, y: 0 }, ...newBlock(VANNE), { id: 'e1', kind: 'led' }];
  items[1].in = 'fond';
  assert.deepEqual(['vanne_3_voies1', 'vanne_3_voies1_champ1', 'e1', 'fond', 'absent'].map((k) => blockOf(items, k)), ['vanne_3_voies1', 'vanne_3_voies1', '', '', '']);
  assert.ok(isBlock(items[1]) && !isBlock(items[0]) && !isBlock(items[2]) && !isBlock({ from: 3 }) && !isBlock(undefined));
  assert.ok(isWrapper(items[1]) && !isWrapper(items[2]) && !isWrapper(newBlock(SEUL)[0]));
  assert.deepEqual([...valueNames(items)], [['vanne_3_voies1_onglets1', 'Page'], ['vanne_3_voies1_voyant1', 'Ouverte'], ['vanne_3_voies1_champ1', 'Consigne'], ['vanne_3_voies1_courbe1', 'Position']]);
});

essai('lier ses valeurs', () => {
  const items = newBlock(VANNE);
  linkBlock(items, 'vanne_3_voies1', { ouverte: 'v2', position: 'v1', debit: 'v4', consigne: 'v3', page: 'v5' }, VARIABLES);
  const it = said(items);
  assert.deepEqual(it.get('vanne_3_voies1').links, { ouverte: 'v2', position: 'v1', consigne: 'v3', debit: 'v4', page: 'v5' });
  const montre = (piece) => { const x = it.get('vanne_3_voies1_' + piece); return [x.var, x.role, x.more]; };
  assert.deepEqual(montre('voyant1'), ['v2', 'indicator', undefined]);     // la vue choisit le rôle d'une variable locale
  assert.deepEqual(montre('champ1'), ['v3', undefined, undefined]);        // une entrée a le sien
  assert.deepEqual(montre('courbe1'), ['v1', undefined, ['v4']]);
  assert.deepEqual(montre('onglets1'), ['v5', undefined, undefined]);
  assert.equal(valueNames(items).size, 0);
  linkBlock(items, 'vanne_3_voies1', { position: '', debit: null }, VARIABLES);
  assert.deepEqual(it.get('vanne_3_voies1').links, { ouverte: 'v2', consigne: 'v3', page: 'v5' });
  assert.deepEqual(montre('courbe1'), [undefined, 'indicator', undefined]);
  // Une pièce retirée ne gêne pas le reste ; une variable qu'on n'a plus reste nommée.
  items.splice(items.findIndex((x) => x.piece === 'voyant1'), 1);
  linkBlock(items, 'vanne_3_voies1', { ouverte: 'v4', consigne: 'partie' }, VARIABLES);
  assert.deepEqual(montre('champ1'), ['partie', 'control', undefined]);
});

essai('ses courbes, et celles qu\'on y ajoute', () => {
  const items = newBlock(VANNE);
  const courbe = () => items.find((it) => it.piece === 'courbe1');
  linkBlock(items, 'vanne_3_voies1', { position: 'v1', debit: 'v4' }, VARIABLES);
  courbe().more.push('g2');                                                // ajoutée ici, dans la fiche du graphe
  linkBlock(items, 'vanne_3_voies1', { debit: 'v3' }, VARIABLES);
  assert.deepEqual(courbe().more, ['v3', 'g2']);
  refreshBlock(items, 'vanne_3_voies1', { ...VANNE, w: 250 }, { variables: VARIABLES, fields });
  assert.deepEqual(courbe().more, ['v3', 'g2']);
  linkBlock(items, 'vanne_3_voies1', { debit: '' }, VARIABLES);
  assert.deepEqual(courbe().more, ['g2']);
});

essai('les valeurs qui servent encore', () => {
  const items = newBlock(VANNE);
  const dit = () => valuesOf(items, 'vanne_3_voies1').map((v) => v.id);
  assert.deepEqual(dit(), VANNE.values.map((v) => v.id));
  // La courbe retirée, sa valeur et celle qu'elle trace avec n'attendent plus rien ; une variable n'y va pas.
  items.splice(items.findIndex((it) => it.piece === 'courbe1'), 1);
  assert.deepEqual(dit(), ['ouverte', 'consigne', 'page']);
  assert.equal(valueFor(items, 'vanne_3_voies1', (from, value) => value.type === 'f64' && value.role === 'indicator'), null);
  assert.deepEqual([variableFor('vanne1', VANNE, VANNE.values[0]), variableFor('voie1', SEUL, SEUL.values[0])], ['vanne1 Ouverte', 'Mesure']);
});

essai('une pièce qui n\'attend pas de valeur', () => {
  const element = {
    key: 'kh', name: 'Quai', w: 200, h: 60, values: [{ id: 'on', name: 'on', type: 'bool', role: 'indicator' }],
    items: [{ id: 'horloge1', kind: 'clock', role: 'indicator', x: 0, y: 0, w: 60, h: 60 }, { id: 'voyant1', kind: 'led', var: 'on', role: 'indicator', x: 80, y: 0 }],
  };
  const items = newBlock(element);
  const horloge = () => items.find((it) => it.piece === 'horloge1');
  assert.deepEqual([horloge().var, horloge().role, valueAt(items, horloge().id)], [undefined, 'indicator', null]);
  // Liée ici à une variable, elle la garde : le bloc n'a rien à en dire.
  Object.assign(horloge(), { var: 'v1', role: 'indicator' });
  linkBlock(items, 'quai1', { on: 'v2' }, VARIABLES);
  assert.deepEqual([horloge().var, items.find((it) => it.piece === 'voyant1').var], ['v1', 'v2']);
  const next = clone(element);
  next.items[0].dial = 'digits';
  assert.equal(refreshBlock(items, 'quai1', next, { variables: VARIABLES, fields }), 'quai1');
  assert.deepEqual([horloge().var, horloge().role, horloge().dial], ['v1', 'indicator', 'digits']);
  // Son modèle lui donne une valeur : c'est elle qui la lie désormais ; il la lui retire, elle n'en a plus.
  const bound = clone(next);
  bound.values.push({ id: 'heure', name: 'heure', type: 'f64', role: 'indicator' });
  bound.items[0].var = 'heure';
  refreshBlock(items, 'quai1', bound, { variables: VARIABLES, fields });
  assert.equal(horloge().var, undefined);
  linkBlock(items, 'quai1', { heure: 'v4' }, VARIABLES);
  assert.equal(horloge().var, 'v4');
  refreshBlock(items, 'quai1', next, { variables: VARIABLES, fields });
  assert.deepEqual([horloge().var, horloge().role], [undefined, 'indicator']);
});

essai('ce qui convient à une valeur', () => {
  const de = (id) => VARIABLES.filter((v) => suits(modelOf(VANNE), VANNE.values.find((x) => x.id === id), v, fields)).map((v) => v.id);
  assert.deepEqual([de('ouverte'), de('position'), de('consigne'), de('debit'), de('page')], [['v2', 'g1'], ['v1', 'v3', 'v4', 'g2'], ['v1', 'v3', 'v4', 'g2'], ['v1', 'v3', 'v4', 'g2'], ['v1', 'v3', 'v4', 'v5', 'g2']]);
  const menu = { ...SEUL, values: [{ id: 'choix', name: 'Choix', type: 'string', role: 'control' }], items: [{ id: 'menu1', kind: 'menu', var: 'choix', x: 0, y: 0 }] };
  assert.deepEqual(VARIABLES.filter((v) => suits(menu, menu.values[0], v, fields)).map((v) => v.id), ['v5']);
});

// Où est chaque élément, compté du coin de la feuille : { nom: [x, y] }.
const { innerBox } = await import('../web/js/viewsheet.js');
function places(items) {
  const by = said(items);
  const inside = holdersOf(items);
  const at = (id) => {
    const it = by.get(id);
    const holder = inside.get(id);
    if (!holder) return [it.x, it.y];
    const [x, y] = at(holder);
    const inner = innerBox(by.get(holder));
    return [x + inner.x + it.x, y + inner.y + it.y];
  };
  return Object.fromEntries(items.map((it) => [it.id, at(it.id)]));
}

essai('étirer un bloc', () => {
  const items = newBlock(VANNE);
  const avant = clone(items);
  const it = (piece) => items.find((x) => x.piece === piece);
  const dit = (piece) => { const { x, y, w, h } = it(piece); return [x, y, w, h]; };
  resizeBlock(items, 'vanne_3_voies1', { w: 480, h: 300 });
  assert.deepEqual([items[0].w, items[0].h], [480, 300]);
  assert.deepEqual(dit('corps'), [0, 0, 120, 90]);
  assert.deepEqual(dit('panneau1'), [0, 90, 480, 210]);
  // Ce que tient un panneau s'étire comme son intérieur : 478 / 238, 208 / 138.
  assert.deepEqual(dit('onglets1'), [18, 14, 442, 181]);
  assert.deepEqual(dit('voyant1'), [200, 15, 300, undefined]);              // la hauteur que lui donne son contenu
  assert.deepEqual(dit('champ1'), [20, 17, 202, undefined]);
  // Revenu à la taille de son modèle, il est comme au premier jour ; de là, un détour ne laisse pas d'arrondi.
  resizeBlock(items, 'vanne_3_voies1', { w: 37, h: 41 });
  resizeBlock(items, 'vanne_3_voies1', { w: 240, h: 200 });
  assert.deepEqual(items, avant);
  // Une pièce déplacée ici suit, dans la même proportion ; un élément qu'on y a ajouté aussi.
  Object.assign(it('voyant1'), { x: 60 });
  items.push({ id: 'note1', kind: 'label', in: 'vanne_3_voies1_panneau1', x: 20, y: 100, text: 'à moi' });
  resizeBlock(items, 'vanne_3_voies1', { h: 400 });
  assert.deepEqual(dit('voyant1'), [60, 20, undefined, undefined]);
  resizeBlock(items, 'vanne_3_voies1', { w: 480 });
  assert.deepEqual(dit('voyant1'), [120, 20, 300, undefined]);
  assert.deepEqual([items.at(-1).x, items.at(-1).y], [40, 201]);            // (280 - 2) / (140 - 2)
  assert.deepEqual([items[0].w, items[0].h], [480, 400]);
});

essai('étirer un bloc d\'une seule pièce', () => {
  const items = newBlock(SEUL);
  resizeBlock(items, 'voie1', { w: 300 });
  assert.deepEqual([items[0].w, items[0].h], [300, undefined]);
  const trait = newBlock({ ...VANNE, w: 200, h: 3, values: [], items: [{ id: 'trait1', kind: 'line', thick: 3, x: 0, y: 0, w: 200 }] });
  resizeBlock(trait, 'vanne_3_voies1', { w: 100 });
  assert.deepEqual([trait[0].w, trait[0].h], [100, undefined]);
  // Dans un bloc de plusieurs pièces, un trait et une barre de menus gardent leur épaisseur.
  const deux = newBlock({ ...VANNE, w: 320, h: 100, values: [], items: [
    { id: 'menu1', kind: 'menu', x: 0, y: 0, w: 320, h: 28, menus: [] }, { id: 'trait1', kind: 'line', thick: 3, x: 0, y: 40, w: 200 }, { id: 'trait2', kind: 'line', way: 'v', x: 300, y: 40, h: 50 }] });
  resizeBlock(deux, 'vanne_3_voies1', { w: 640, h: 200 });
  assert.deepEqual(deux.slice(1).map((it) => [it.x, it.y, it.w, it.h]), [[0, 0, 640, 28], [0, 80, 400, undefined], [600, 80, undefined, 100]]);
});

essai('son modèle, parmi les éléments', () => {
  const [root] = newBlock(VANNE);
  const autre = { ...VANNE, key: 'k9' };
  assert.equal(sourceOf(root, [autre, SEUL, VANNE]), VANNE);
  assert.equal(sourceOf(root, [autre, SEUL]), autre);                                        // refait sous le même nom
  const renomme = { ...VANNE, name: 'Vanne' };
  assert.equal(sourceOf(root, [autre, renomme]), renomme);
  assert.equal(sourceOf(root, [{ ...VANNE, name: 'Copie' }, VANNE]), VANNE);                 // une copie faite à la main garde sa clé
  assert.equal(sourceOf(root, [SEUL]), null);
  assert.ok(!isStale(root, VANNE) && !isStale(root, { ...VANNE, what: 'Autre chose', images: {} }));
  assert.ok(!isStale(root, renomme) && isStale(root, { ...VANNE, w: 241 }));                 // renommé, c'est encore lui
});

essai('revenir à la taille du modèle', () => {
  const items = newBlock(VANNE);
  const avant = clone(items);
  resizeBlock(items, 'vanne_3_voies1', { w: 500, h: 90 });
  resizeBlock(items, 'vanne_3_voies1', { w: null, h: '' });
  assert.deepEqual(items, avant);
  const seul = newBlock(SEUL);
  resizeBlock(seul, 'voie1', { w: 300, h: 90 });
  assert.deepEqual([seul[0].w, seul[0].h], [300, 90]);
  resizeBlock(seul, 'voie1', { w: null, h: null });
  assert.deepEqual([seul[0].w, seul[0].h], [undefined, undefined]);         // celle de son contenu, comme dans le modèle
});

// Deux blocs, le second posé dans un panneau du premier : ils ont des pièces de même nom.
const DOUBLE = { ...VANNE, key: 'k3', name: 'Poste', values: [{ id: 'position', name: 'Position', type: 'bool', role: 'indicator' }],
  items: [{ id: 'panneau1', kind: 'panel', x: 0, y: 0, w: 100, h: 80 }, { id: 'voyant1', kind: 'led', var: 'position', role: 'indicator', in: 'panneau1', x: 5, y: 5 }, { id: 'note', kind: 'label', x: 0, y: 90 }] };
function deuxBlocs() {
  const items = newBlock(VANNE);
  const dedans = newBlock(DOUBLE);
  Object.assign(dedans[0], { in: 'vanne_3_voies1_panneau1', x: 10, y: 20 });
  items.push(...dedans, { id: 'libre', kind: 'label', x: 0, y: 0 });
  return items;
}

essai('un clic, puis un autre', () => {
  const items = deuxBlocs();
  const clic = (id, ...chosen) => clickedIn(items, id, chosen);
  assert.equal(clic('libre'), 'libre');
  assert.equal(clic('vanne_3_voies1_voyant1'), 'vanne_3_voies1');
  assert.equal(clic('vanne_3_voies1_voyant1', 'vanne_3_voies1'), 'vanne_3_voies1');           // choisi, il se tire d'abord
  assert.equal(deeperIn(items, 'vanne_3_voies1_voyant1', 'vanne_3_voies1'), 'vanne_3_voies1_voyant1');
  assert.equal(clic('vanne_3_voies1_champ1', 'vanne_3_voies1_voyant1'), 'vanne_3_voies1_champ1');
  assert.equal(clic('vanne_3_voies1_champ1', 'libre'), 'vanne_3_voies1');
  // D'un bloc à l'autre, l'un dans l'autre.
  assert.equal(clic('poste1_voyant1'), 'vanne_3_voies1');
  assert.equal(deeperIn(items, 'poste1_voyant1', 'vanne_3_voies1'), 'poste1');
  assert.equal(clic('poste1_voyant1', 'poste1'), 'poste1');
  assert.equal(clic('poste1_voyant1', 'vanne_3_voies1_corps'), 'poste1');
  assert.equal(clic('poste1_note', 'poste1_voyant1'), 'poste1_note');
  assert.equal(clic('vanne_3_voies1_corps', 'poste1_voyant1'), 'vanne_3_voies1_corps');
  assert.equal(deeperIn(items, 'vanne_3_voies1', 'vanne_3_voies1'), 'vanne_3_voies1');
  // Échap revient de l'un à l'autre, jusqu'à plus rien.
  const autour = (...keys) => [...blocksAround(items, keys)];
  assert.deepEqual([autour('poste1_voyant1'), autour('poste1'), autour('vanne_3_voies1'), autour('libre'), autour()], [['poste1'], ['vanne_3_voies1'], [], [], []]);
  assert.deepEqual(autour('poste1_note', 'vanne_3_voies1_corps', 'libre'), ['poste1', 'vanne_3_voies1']);
});

essai('une variable lâchée sur un bloc', () => {
  const items = newBlock(VANNE);
  const lie = (id, v) => valueFor(items, id, (from, value) => value.role === v.role && suits(from, value, v, fields))?.value.id;
  const [temperature, alarme, consigne] = VARIABLES;
  assert.equal(lie('vanne_3_voies1_courbe1', temperature), 'position');     // celle de l'élément qu'on vise
  assert.equal(lie('vanne_3_voies1_corps', temperature), 'position');       // d'un décor, la première qui convient
  assert.equal(lie('vanne_3_voies1', alarme), 'ouverte');
  linkBlock(items, 'vanne_3_voies1', { position: 'v1' }, VARIABLES);
  assert.equal(lie('vanne_3_voies1_courbe1', temperature), 'debit');        // déjà liée : la suivante
  assert.equal(lie('vanne_3_voies1_voyant1', consigne), 'consigne');
  linkBlock(items, 'vanne_3_voies1', { ouverte: 'v2' }, VARIABLES);
  assert.equal(lie('vanne_3_voies1_voyant1', alarme), undefined);
  assert.equal(valueFor([{ id: 'e1', kind: 'led' }], 'e1', () => true), null);
});

essai('recopier des blocs', () => {
  const items = deuxBlocs();
  const noms = copyNames(items, items.map((x) => x.id));
  assert.deepEqual([noms.get('vanne_3_voies1'), noms.get('vanne_3_voies1_champ1'), noms.get('poste1'), noms.get('poste1_voyant1'), noms.get('libre')],
    ['vanne_3_voies2', 'vanne_3_voies2_champ1', 'poste2', 'poste2_voyant1', undefined]);
  assert.equal(new Set(noms.values()).size, noms.size);
  // Une pièce sans son bloc n'a pas de nom d'ici : c'est un élément comme un autre.
  assert.equal(copyNames([items.find((x) => x.piece === 'champ1')], []).size, 0);
});

essai('renommer un bloc', () => {
  const items = deuxBlocs();
  const noms = newNames(items, 'vanne_3_voies1', 'v_nord');
  // Ses pièces suivent, pas celles du bloc posé dedans.
  assert.deepEqual([...noms].map(([was, now]) => [was, now]), items.filter((it) => /^vanne/.test(it.id)).map((it) => [it.id, it.id.replace('vanne_3_voies1', 'v_nord')]));
  // Un nom pris, un nom trop long : la pièce garde le sien ; celle qu'on a renommée aussi.
  items.push({ id: 'libre_voyant1', kind: 'led' });
  items.find((it) => it.id === 'vanne_3_voies1_corps').id = 'tuyau';
  const autres = newNames(items, 'vanne_3_voies1', 'libre');
  assert.ok(!autres.has('vanne_3_voies1_voyant1') && !autres.has('tuyau') && autres.get('vanne_3_voies1_champ1') === 'libre_champ1');
  assert.deepEqual([...newNames(items, 'vanne_3_voies1', 'x'.repeat(40)).keys()], ['vanne_3_voies1']);
  assert.deepEqual([...newNames(items, 'libre_voyant1', 'autre')], [['libre_voyant1', 'autre']]);
  assert.deepEqual([...newNames(items, 'poste1_voyant1', 'autre')], [['poste1_voyant1', 'autre']]);
});

essai('remettre en ordre après un geste', () => {
  const range = (fn) => {
    const items = deuxBlocs();
    const was = blocksOf(items);
    fn(items, said(items));
    tidyBlocks(items, was);
    return items;
  };
  const avant = deuxBlocs();
  assert.deepEqual(range(() => {}), avant);
  // Sorti de son bloc, un élément n'en est plus une pièce ; recopié à côté de l'autre non plus. Déplacé dedans, il le reste.
  let items = range((list, it) => { delete it.get('vanne_3_voies1_voyant1').in; it.get('vanne_3_voies1_corps').in = 'vanne_3_voies1_panneau1'; });
  assert.deepEqual([said(items).get('vanne_3_voies1_voyant1').piece, said(items).get('vanne_3_voies1_corps').piece], [undefined, 'corps']);
  items = range((list, it) => list.push({ ...it.get('vanne_3_voies1_voyant1'), id: 'voyant1' }));
  assert.deepEqual([said(items).get('vanne_3_voies1_voyant1').piece, said(items).get('voyant1').piece], ['voyant1', undefined]);
  // D'un bloc à l'autre : une pièce du même nom n'y devient pas la sienne.
  items = range((list, it) => { it.get('vanne_3_voies1_voyant1').in = 'poste1_panneau1'; });
  assert.deepEqual([said(items).get('vanne_3_voies1_voyant1').piece, said(items).get('poste1_voyant1').piece], [undefined, 'voyant1']);
  // Le bloc entier recopié : ses pièces le suivent ; il change de nom, elles restent les siennes.
  items = range((list) => list.push(...newBlock(VANNE, { taken: list.map((x) => x.id) })));
  assert.equal(items.filter((x) => x.piece === 'voyant1').length, 3);
  items = range((list, it) => {
    it.get('poste1').id = 'pupitre';
    for (const x of list) if (x.in === 'poste1') x.in = 'pupitre';
  });
  assert.equal(said(items).get('poste1_voyant1').piece, 'voyant1');
  // Un bloc dont il ne reste rien s'en va ; ce qu'on y avait posé reste à sa place.
  items = range((list) => { list.splice(0, list.length, ...list.filter((x) => !x.id.startsWith('poste1_'))); });
  assert.deepEqual(items.map((x) => x.id), avant.map((x) => x.id).filter((id) => !id.startsWith('poste1')));
  items = range((list) => {
    list.push({ id: 'note1', kind: 'label', in: 'poste1', x: 4, y: 6 });
    list.splice(0, list.length, ...list.filter((x) => !x.id.startsWith('poste1_')));
  });
  assert.deepEqual(said(items).get('note1'), { id: 'note1', kind: 'label', in: 'vanne_3_voies1_panneau1', x: 14, y: 26 });
  assert.ok(!said(items).has('poste1'));
});

const LIENS = { ouverte: 'v2', position: 'v1', debit: 'v4', consigne: 'v3', page: 'v5' };
function pose(model, links = {}, place = {}) {
  const items = [{ id: 'devant', kind: 'label', x: 0, y: 0 }, ...newBlock(model, { taken: ['devant', 'dessus'] }), { id: 'dessus', kind: 'label', x: 0, y: 0 }];
  Object.assign(items[1], place);
  linkBlock(items, items[1].id, links, VARIABLES);
  return items;
}
const PLACE = { x: 300, y: 120, screen: 'reglages' };

essai('reprendre un modèle qui n\'a pas changé', () => {
  for (const model of [VANNE, SEUL]) {
    for (const size of [null, { w: 333, h: 77 }]) {
      const items = pose(model, LIENS, PLACE);
      const key = items[1].id;
      if (size) resizeBlock(items, key, size);
      const avant = clone(items);
      assert.equal(refreshBlock(items, key, model, { variables: VARIABLES, fields }), key);
      assert.deepEqual(items, avant);
    }
  }
});

// VANNE, un an après : le corps a grandi, une étiquette est venue, le graphe est parti, le champ est sorti de son onglet.
const NEUVE = clone(VANNE);
NEUVE.name = 'Vanne';
NEUVE.w = 260;
NEUVE.values = NEUVE.values.filter((v) => !['position', 'debit'].includes(v.id)).concat({ id: 'nom', name: 'Nom', type: 'string', role: 'indicator' });
NEUVE.items = [
  { ...NEUVE.items[0], w: 80, border: '#808080' }, { ...NEUVE.items[1], w: 260 }, NEUVE.items[2], { ...NEUVE.items[3], onColor: '#00aa00', x: 120 },
  { id: 'nom1', kind: 'text', var: 'nom', role: 'indicator', x: 100, y: 40, w: 90 }, { id: 'champ1', kind: 'field', var: 'consigne', role: 'control', x: 5, y: 130, w: 100, in: 'panneau1' },
];

essai('un bloc dans un autre', () => {
  const items = deuxBlocs();
  const it = said(items);
  assert.deepEqual([blockOf(items, 'poste1_voyant1'), blockOf(items, 'poste1')], ['vanne_3_voies1', 'vanne_3_voies1']);
  // Chacun a ses pièces : lier l'un ne touche pas à l'autre.
  linkBlock(items, 'vanne_3_voies1', { ouverte: 'v2' }, VARIABLES);
  linkBlock(items, 'poste1', { position: 'g1' }, VARIABLES);
  assert.deepEqual([it.get('vanne_3_voies1_voyant1').var, it.get('poste1_voyant1').var], ['v2', 'g1']);
  assert.deepEqual(valueAt(items, 'poste1_voyant1'), { key: 'poste1', value: DOUBLE.values[0] });
  assert.deepEqual(valueAt(items, 'vanne_3_voies1_courbe1').value.id, 'position');
  assert.deepEqual([valueAt(items, 'libre'), valueAt(items, 'poste1_note'), valueAt(items, 'poste1')], [null, null, null]);
  // Étirer le premier étire le second comme ce qu'on y a posé ; défaire ou reprendre le premier laisse le second un bloc.
  const seul = clone(items);
  resizeBlock(items, 'vanne_3_voies1', { w: 480 });
  assert.deepEqual([it.get('poste1').x, it.get('poste1').w, it.get('poste1_panneau1').w, it.get('vanne_3_voies1_panneau1').w], [20, 482, 201, 480]);
  const repris = clone(seul);
  refreshBlock(repris, 'vanne_3_voies1', NEUVE, { variables: VARIABLES, fields });
  const bloc = (list) => list.filter((x) => x.id.startsWith('poste1'));
  assert.deepEqual(bloc(repris), bloc(seul));
  assert.deepEqual(loosenBlock(seul, 'vanne_3_voies1'), ['vanne_3_voies1_corps', 'vanne_3_voies1_panneau1', 'vanne_3_voies1_voyant1']);
  assert.deepEqual([seul.filter(isBlock).map((x) => x.id), bloc(seul).map((x) => x.piece)], [['poste1'], [undefined, 'panneau1', 'voyant1', 'note']]);
});

essai('reprendre un modèle qui a changé', () => {
  const items = pose(VANNE, LIENS, PLACE);
  assert.equal(refreshBlock(items, 'vanne_3_voies1', NEUVE, { variables: VARIABLES, fields }), 'vanne_3_voies1');
  // Comme s'il venait d'être posé, sous les noms qu'il avait.
  const attendu = [{ id: 'devant', kind: 'label', x: 0, y: 0 }, ...newBlock({ ...NEUVE, name: 'Vanne 3 voies' }), { id: 'dessus', kind: 'label', x: 0, y: 0 }];
  Object.assign(attendu[1], PLACE, { from: modelOf(NEUVE) });
  linkBlock(attendu, 'vanne_3_voies1', LIENS, VARIABLES);
  assert.deepEqual(items, attendu);
  assert.deepEqual(items[1].links, { ouverte: 'v2', consigne: 'v3', page: 'v5' });
  assert.ok(!isStale(items[1], NEUVE));
});

essai('ce qu\'on a changé ici reste', () => {
  const items = pose(VANNE, LIENS, PLACE);
  const it = (piece) => items.find((x) => x.piece === piece);
  Object.assign(items[1], { dimmed: true, tab: 2 });
  Object.assign(it('voyant1'), { x: 150, label: 'Vanne d\'entrée', onClick: 'Au clic' });    // déplacé, nommé, avec son VI de rappel
  Object.assign(it('corps'), { alt: 'Le corps' });
  items.splice(items.indexOf(it('panneau1')) + 1, 0, { id: 'note1', kind: 'label', in: it('panneau1').id, x: 3, y: 4, text: 'à moi' });
  resizeBlock(items, 'vanne_3_voies1', { w: 480, h: 400 });
  refreshBlock(items, 'vanne_3_voies1', NEUVE, { variables: VARIABLES, fields });
  assert.deepEqual([items[1].w, items[1].h, items[1].dimmed, items[1].tab, items[1].x, items[1].screen], [520, 400, true, 2, 300, 'reglages']);
  const { x, y, w, label, onColor, onClick } = it('voyant1');
  assert.deepEqual([x, y, w, label, onColor, onClick], [300, 20, 300, 'Vanne d\'entrée', '#00aa00', 'Au clic']);
  assert.deepEqual([it('corps').alt, it('corps').border, it('corps').w, it('corps').h], ['Le corps', '#808080', 160, 120]);
  assert.deepEqual(items.find((x) => x.id === 'note1'), { id: 'note1', kind: 'label', in: 'vanne_3_voies1_panneau1', x: 6, y: 8, text: 'à moi' });
  // Une pièce retirée ici ne revient pas, ni ce qu'elle tiendrait.
  const sans = pose(VANNE);
  const partis = ['onglets1', 'champ1', 'courbe1'];
  sans.splice(0, sans.length, ...sans.filter((x) => !partis.includes(x.piece)));
  refreshBlock(sans, 'vanne_3_voies1', { ...NEUVE, items: [...NEUVE.items, { id: 'voyant2', kind: 'led', in: 'onglets1', page: 'p1', x: 0, y: 0 }] }, { variables: VARIABLES, fields });
  assert.deepEqual(sans.map((x) => x.piece || x.id), ['devant', 'vanne_3_voies1', 'corps', 'panneau1', 'voyant1', 'nom1', 'dessus']);
});

essai('ce qu\'on a mis ailleurs dans le bloc y reste', () => {
  const items = pose(VANNE, LIENS);
  const it = (piece) => items.find((x) => x.piece === piece);
  Object.assign(it('voyant1'), { in: it('onglets1').id, page: 'p2', x: 4, y: 5 });              // dans un onglet
  Object.assign(it('champ1'), { page: 'p2' });                                                // sur l'autre onglet, à la même place
  refreshBlock(items, 'vanne_3_voies1', NEUVE, { variables: VARIABLES, fields });
  const ou = (piece) => { const x = it(piece); return [x.in, x.page, x.x, x.y]; };
  assert.deepEqual(ou('voyant1'), ['vanne_3_voies1_onglets1', 'p2', 4, 5]);
  assert.deepEqual(ou('champ1'), ['vanne_3_voies1_onglets1', 'p2', 10, 10]);
  // Une pièce qui s'en va laisse à la même place ce qu'on y avait posé.
  const autre = pose(VANNE);
  autre.push({ id: 'note1', kind: 'label', in: 'vanne_3_voies1_onglets1', page: 'p2', x: 3, y: 4 }, { id: 'cadre1', kind: 'panel', in: 'vanne_3_voies1', x: 0, y: 0, w: 50, h: 50 }, { id: 'note2', kind: 'label', in: 'cadre1', x: 1, y: 1 });
  const avant = places(autre);
  const sansOnglets = { ...VANNE, items: VANNE.items.filter((p) => !['onglets1', 'champ1', 'courbe1'].includes(p.id)) };
  refreshBlock(autre, 'vanne_3_voies1', sansOnglets, { variables: VARIABLES, fields });
  assert.deepEqual(places(autre).note1, avant.note1);
  assert.deepEqual(autre.find((x) => x.id === 'note1'), { id: 'note1', kind: 'label', in: 'vanne_3_voies1', x: 3 + 1 + 9 + 1, y: 4 + 1 + 9 + 1 + 30 + 60 });
  assert.deepEqual(places(autre).note2, avant.note2);
});

essai('l\'ordre du dessin', () => {
  const ordre = (items) => items.map((x) => x.piece || x.id).slice(2, -1);
  // Passé devant ici, un élément y reste ; ceux qui arrivent suivent celui qu'ils suivent dans le modèle.
  const items = pose(VANNE);
  const [corps] = items.splice(items.findIndex((x) => x.piece === 'corps'), 1);
  items.splice(-1, 0, corps);
  refreshBlock(items, 'vanne_3_voies1', { ...VANNE, items: [{ id: 'fond', kind: 'shape', x: 0, y: 0, w: 9, h: 9 }, ...VANNE.items, { id: 'devant', kind: 'label', x: 0, y: 0 }] }, { variables: VARIABLES, fields });
  assert.deepEqual(ordre(items), ['fond', 'panneau1', 'onglets1', 'voyant1', 'champ1', 'courbe1', 'devant', 'corps']);
  // Sans cela, l'ordre est celui du modèle.
  const autre = pose(VANNE);
  refreshBlock(autre, 'vanne_3_voies1', { ...VANNE, items: [...VANNE.items.slice(3), ...VANNE.items.slice(0, 3)] }, { variables: VARIABLES, fields });
  assert.deepEqual(ordre(autre), ['voyant1', 'champ1', 'courbe1', 'corps', 'panneau1', 'onglets1']);
});

essai('une pièce seule, puis plusieurs', () => {
  const items = pose(SEUL, { mesure: 'v1' }, PLACE);
  const deux = { ...SEUL, w: 150, h: 80, values: [...SEUL.values, { id: 'alarme', name: 'Alarme', type: 'bool', role: 'indicator' }],
    items: [{ ...SEUL.items[0], y: 33 }, { id: 'voyant1', kind: 'led', var: 'alarme', role: 'indicator', x: 0, y: 0 }] };
  const key = refreshBlock(items, 'voie1', deux, { variables: VARIABLES, fields });
  // Le champ garde son nom, celui que le diagramme connaît ; un panneau les tient, à la place qu'il avait.
  assert.equal(key, 'voie1_bloc');
  assert.deepEqual(items.map((x) => [x.id, x.in, x.x, x.y]), [['devant', undefined, 0, 0], ['voie1_bloc', undefined, 300, 120], ['voie1', 'voie1_bloc', 0, 33], ['voie1_voyant1', 'voie1_bloc', 0, 0], ['dessus', undefined, 0, 0]]);
  assert.deepEqual([items[1].screen, items[1].links, items[2].screen, items[2].var, items[2].from], ['reglages', { mesure: 'v1' }, undefined, 'v1', undefined]);
  assert.ok(isBlock(items[1]) && !isStale(items[1], deux));
  // Revenu à une pièce, il garde son panneau : rien ne change de nom.
  assert.equal(refreshBlock(items, key, SEUL, { variables: VARIABLES, fields }), 'voie1_bloc');
  assert.deepEqual(items.map((x) => x.id), ['devant', 'voie1_bloc', 'voie1', 'dessus']);
  // La pièce unique change : le bloc garde son nom.
  const autre = pose(SEUL, { mesure: 'v1' }, PLACE);
  assert.equal(refreshBlock(autre, 'voie1', { ...SEUL, w: 200, h: 172, items: [{ id: 'cadran1', kind: 'gauge', var: 'mesure', role: 'indicator', x: 0, y: 0 }] }, { variables: VARIABLES, fields }), 'voie1');
  assert.deepEqual([autre[1].id, autre[1].kind, autre[1].piece, autre[1].var, autre[1].x, autre.length], ['voie1', 'gauge', 'cadran1', 'v1', 300, 3]);
  // Elle est à présent dans un panneau : c'est lui, le bloc.
  const dedans = pose(SEUL, { mesure: 'v1' }, PLACE);
  const cadre = { ...SEUL, w: 200, h: 100, items: [{ id: 'panneau1', kind: 'panel', x: 0, y: 0, w: 200, h: 100 }, { ...SEUL.items[0], in: 'panneau1', x: 10, y: 10 }] };
  assert.equal(refreshBlock(dedans, 'voie1', cadre, { variables: VARIABLES, fields }), 'voie1_panneau1');
  assert.deepEqual(dedans.slice(1, 3).map((x) => [x.id, x.in, x.x, x.screen, x.var]), [['voie1_panneau1', undefined, 300, 'reglages', undefined], ['voie1', 'voie1_panneau1', 10, undefined, 'v1']]);
});

essai('une variable qui ne convient plus', () => {
  const items = pose(SEUL, { mesure: 'v1' });
  const texte = { ...SEUL, values: [{ ...SEUL.values[0], type: 'string' }], items: [{ id: 'afficheur1', kind: 'text', var: 'mesure', role: 'indicator', x: 0, y: 0 }] };
  refreshBlock(items, 'voie1', texte, { variables: VARIABLES, fields });
  assert.deepEqual([items[1].links, items[1].var, items[1].kind], [{}, undefined, 'text']);
  // Celle qu'on n'a plus reste nommée : c'est la vue qui le dit.
  const absente = pose(SEUL, { mesure: 'partie' });
  refreshBlock(absente, 'voie1', texte, { variables: VARIABLES, fields });
  assert.deepEqual(absente[1].links, { mesure: 'partie' });
});

essai('les images d\'un modèle repris', () => {
  const items = [...newBlock(VANNE, { images: { 'corps.png': 'corps-2.png' } })];
  refreshBlock(items, 'vanne_3_voies1', { ...VANNE, w: 250 }, { variables: VARIABLES, fields, images: { 'corps.png': 'corps-3.png' } });
  assert.deepEqual([items[0].images, items[1].src], [{ 'corps.png': 'corps-3.png' }, 'corps-3.png']);
  refreshBlock(items, 'vanne_3_voies1', VANNE, { variables: VARIABLES, fields });
  assert.deepEqual([items[0].images, items[1].src], [undefined, 'corps.png']);
  items[1].src = 'la-mienne.png';                                        // changée ici : elle reste
  refreshBlock(items, 'vanne_3_voies1', NEUVE, { variables: VARIABLES, fields, images: { 'corps.png': 'corps-4.png' } });
  assert.equal(items[1].src, 'la-mienne.png');
});

essai('défaire un bloc', () => {
  const items = pose(VANNE, LIENS, { ...PLACE, in: undefined });
  items.unshift({ id: 'fond', kind: 'panel', x: 40, y: 50, w: 600, h: 400, text: 'Fond' });
  Object.assign(items.find((x) => x.id === 'vanne_3_voies1'), { in: 'fond', screen: undefined, dimmed: true });
  const avant = places(items);
  const variables = items.map((x) => x.var);
  assert.deepEqual(loosenBlock(items, 'vanne_3_voies1'), ['vanne_3_voies1_corps', 'vanne_3_voies1_panneau1', 'vanne_3_voies1_voyant1']);
  delete avant.vanne_3_voies1;
  assert.deepEqual(places(items), avant);
  assert.deepEqual(items.map((x) => x.id).slice(0, 4), ['fond', 'devant', 'vanne_3_voies1_corps', 'vanne_3_voies1_panneau1']);
  assert.ok(items.every((x) => !('piece' in x) && !('from' in x) && !('links' in x)));
  assert.deepEqual(items.map((x) => x.var).filter(Boolean), variables.filter(Boolean));
  assert.deepEqual(items.filter((x) => x.dimmed).map((x) => x.id), ['vanne_3_voies1_corps', 'vanne_3_voies1_panneau1', 'vanne_3_voies1_voyant1']);
  // Posé sur un autre écran, ses pièces y restent.
  const ailleurs = pose(VANNE, LIENS, PLACE);
  const tenues = loosenBlock(ailleurs, 'vanne_3_voies1');
  assert.deepEqual(ailleurs.filter((x) => tenues.includes(x.id)).map((x) => [x.screen, 'in' in x]), Array(3).fill(['reglages', false]));
  const seul = pose(SEUL, { mesure: 'v1' }, PLACE);
  assert.deepEqual(loosenBlock(seul, 'voie1'), ['voie1']);
  assert.deepEqual(seul[1], { id: 'voie1', kind: 'field', x: 300, y: 120, unit: 'bar', var: 'v1', screen: 'reglages' });
});

essai('garder un bloc posé redonne son modèle', () => {
  for (const model of [VANNE, SEUL]) {
    const items = pose(model, LIENS, PLACE);
    if (model === SEUL) linkBlock(items, 'voie1', { mesure: 'v4' }, VARIABLES);
    // Les boîtes que la feuille montrerait.
    const at = places(items);
    const list = viewItems(items, VARIABLES, fields);
    const boxes = new Map(list.map((it) => [it.key, { x: at[it.key][0], y: at[it.key][1], w: it.item.w || model.w - 100, h: it.item.h || 26 }]));
    if (model === SEUL) boxes.set('voie1', { x: 300, y: 120, w: 150, h: 47 });
    const { element } = garde([items[1].id], items, boxes);
    const { key, name, what, images, ...reste } = clone(model);
    // Ses valeurs reprennent le nom qu'on lit sur leur pièce ; sans pièce, celui de leur variable.
    if (model === VANNE) assert.deepEqual(element.values.map((v) => v.name), ['page', 'Ouverte', 'Consigne', 'Position', 'pression']);
    const noms = new Map(element.values.map((v, k) => [v.id, k]));
    const rang = new Map(reste.values.map((v, k) => [v.id, k]));
    const vus = (list2, ids) => list2.map((p) => ({ ...p, var: undefined, more: undefined, role: undefined, base: undefined, vu: ids.has(p.var) }));
    assert.deepEqual(vus(element.items, noms), vus(reste.items, rang));
    assert.deepEqual([element.w, element.h, element.values.length], [reste.w, reste.h, reste.values.length]);
  }
});

essai('ce que garde sa page', () => {
  const page = { key: 'k3', name: 'Voie', what: 'Une voie', values: [...VANNE.values], items: [{ ...SEUL.items[0], var: 'position', x: 50, y: 70 }, { id: 'panneau1', kind: 'panel', x: 40, y: 90, w: 100, h: 30 }, { id: 't', kind: 'label', in: 'panneau1', x: 3, y: 3 }] };
  const fait = settled(page, new Map([['afficheur1', { x: 50, y: 70, w: 150, h: 47.2 }], ['panneau1', { x: 40, y: 90, w: 100, h: 30 }]]));
  assert.deepEqual([fait.key, fait.name, fait.what, fait.w, fait.h], ['k3', 'Voie', 'Une voie', 160, 50]);
  assert.deepEqual(fait.items.map((it) => [it.id, it.x, it.y]), [['afficheur1', 10, 0], ['panneau1', 0, 20], ['t', 3, 3]]);
  assert.deepEqual(fait.values.map((v) => v.id), ['position']);
  assert.deepEqual([page.items[0].x, page.values.length], [50, 5]);
  assert.deepEqual(valuesShown([{ id: 'a', name: 'A', type: 'f64', role: 'control' }, { id: 'b', name: 'B', role: 'control' }]), [{ id: 'a', name: 'A', scope: 'local', type: 'f64', role: 'control' }]);
});

// --- ce qui suit une valeur (rules.js) ---

// Une vanne : le fond de son corps, l'angle et la place de son volet suivent ses valeurs, qu'aucune pièce ne montre.
const REGLEE = {
  key: 'k9', name: 'Vanne', w: 100, h: 80,
  values: [{ id: 'ouverte', name: 'ouverte', type: 'bool', role: 'indicator' }, { id: 'position', name: 'position', type: 'f64', role: 'indicator' }],
  items: [
    { id: 'corps', kind: 'shape', x: 0, y: 0, w: 100, h: 80, rules: [{ key: 'fill', var: 'ouverte', map: [[true, 'green'], [false, 'red']] }] },
    { id: 'volet', kind: 'line', x: 10, y: 30, w: 80, thick: 6, angle: 90, rules: [{ key: 'angle', var: 'position', map: [[0, 90], [100, 0]] }, { key: 'y', var: 'position', map: [[0, 0], [100, -20]] }] },
  ],
};
const posee = (links = {}) => {
  const items = newBlock(REGLEE, { taken: [] });
  Object.assign(items[0], { x: 50, y: 60 });
  linkBlock(items, 'vanne1', links, VARIABLES);
  return items;
};
const reglesDe = (items, id) => said(items).get(id).rules;

essai('poser un élément dont des réglages suivent une valeur', () => {
  // Que rien ne lie encore : chaque règle dit la valeur qu'elle attend, et pas de variable.
  const items = posee();
  assert.deepEqual(reglesDe(items, 'vanne1_corps'), [{ key: 'fill', value: 'ouverte', map: [[true, 'green'], [false, 'red']] }]);
  assert.deepEqual(items[0].from.items, REGLEE.items);
  assert.deepEqual(valuesOf(items, 'vanne1').map((v) => v.id), ['ouverte', 'position']);
  // Liée, elle suit la variable ; déliée, elle attend de nouveau. Celle qu'on a ajoutée ici garde la sienne.
  linkBlock(items, 'vanne1', { position: 'v1' }, VARIABLES);
  assert.deepEqual(reglesDe(items, 'vanne1_volet').map((r) => [r.value, r.var]), [['position', 'v1'], ['position', 'v1']]);
  assert.ok(!('var' in reglesDe(items, 'vanne1_corps')[0]));
  said(items).get('vanne1_corps').rules.push({ key: 'invisible', var: 'v2', map: [[false, true]] });
  linkBlock(items, 'vanne1', { ouverte: 'g1', position: '' }, VARIABLES);
  assert.deepEqual([...reglesDe(items, 'vanne1_corps'), ...reglesDe(items, 'vanne1_volet')].map((r) => r.var), ['g1', 'v2', undefined, undefined]);
  // Ses lignes disent ce qui convient à la valeur : un booléen à l'une, un nombre à l'autre.
  const convient = (id) => VARIABLES.filter((v) => suits(items[0].from, REGLEE.values.find((x) => x.id === id), v, fields)).map((v) => v.id);
  assert.deepEqual([convient('ouverte').every((v) => ['v2', 'g1'].includes(v)), convient('ouverte').includes('v2')], [true, true]);
  assert.deepEqual([convient('position').every((v) => ['v1', 'v3', 'v4', 'g2'].includes(v)), convient('position').includes('v4')], [true, true]);
  // Une variable lâchée sur le volet va à la valeur que suit son angle.
  assert.deepEqual(valueFor(posee(), 'vanne1_volet', () => true).value.id, 'position');
  assert.deepEqual(valueFor(posee(), 'vanne1_corps', () => true).value.id, 'ouverte');
});

essai('étirer un élément dont des réglages suivent une valeur', () => {
  // Un décalage s'étire avec lui, un angle reste ce qu'il est ; revenu à sa taille, il est comme au premier jour.
  const items = posee({ position: 'v1' });
  const avant = clone(items);
  resizeBlock(items, 'vanne1', { w: 200, h: 160 });
  assert.deepEqual(reglesDe(items, 'vanne1_volet').map((r) => r.map), [[[0, 90], [100, 0]], [[0, 0], [100, -40]]]);
  assert.equal(said(items).get('vanne1_volet').angle, 90);
  resizeBlock(items, 'vanne1', { w: 100, h: 80 });
  assert.deepEqual(items, avant);
  // Un trait debout, parce qu'il est tourné : c'est la hauteur qui l'allonge, et son milieu garde sa place.
  resizeBlock(items, 'vanne1', { w: 100, h: 160 });
  const { x, y, w } = said(items).get('vanne1_volet');
  assert.deepEqual([w, x + w / 2], [160, 50]);
  assert.ok(Math.abs(y + 3 - 66) <= 1, String(y));
});

essai('reprendre un modèle dont des réglages suivent une valeur', () => {
  const neuf = clone(REGLEE);
  neuf.items[0].rules[0].map = [[true, 'blue']];
  neuf.items[1].rules = [{ key: 'angle', var: 'ouverte', map: [[true, 0], [false, 90]] }];
  const items = posee({ position: 'v1', ouverte: 'v2' });
  refreshBlock(items, 'vanne1', neuf, { variables: VARIABLES, fields });
  assert.deepEqual(reglesDe(items, 'vanne1_corps'), [{ key: 'fill', value: 'ouverte', map: [[true, 'blue']], var: 'v2' }]);
  assert.deepEqual(reglesDe(items, 'vanne1_volet'), [{ key: 'angle', value: 'ouverte', map: [[true, 0], [false, 90]], var: 'v2' }]);
  // Ce qu'on en a changé ici reste, tout entier ; et celle d'une valeur que le modèle n'a plus garde sa variable.
  const ici = posee({ position: 'v1', ouverte: 'v2' });
  said(ici).get('vanne1_volet').rules[1].map = [[0, 0], [100, 30]];
  const sans = { ...neuf, values: [neuf.values[0]] };
  refreshBlock(ici, 'vanne1', sans, { variables: VARIABLES, fields });
  assert.deepEqual(reglesDe(ici, 'vanne1_volet'), [{ key: 'angle', var: 'v1', map: [[0, 90], [100, 0]] }, { key: 'y', var: 'v1', map: [[0, 0], [100, 30]] }]);
  assert.deepEqual(reglesDe(ici, 'vanne1_corps')[0].map, [[true, 'blue']]);
});

essai('garder, puis défaire, ce qui suit une valeur', () => {
  // Une valeur par variable suivie, la même que celle d'une pièce qui la montre ; une règle qui ne suit rien n'y vient pas.
  const vue = [
    { id: 'cadran1', kind: 'gauge', var: 'v1', x: 0, y: 0, w: 100, h: 100, label: 'Four' },
    { id: 'forme1', kind: 'shape', x: 100, y: 0, w: 50, h: 50, rules: [{ key: 'h', var: 'v1', map: [[0, 10]] }, { key: 'fill', var: 'v2', map: [[true, 'red']] }, { key: 'x', map: [[0, 0]] }, { key: 'y', var: 'absente', map: [] }] },
  ];
  const { element } = garde(['cadran1', 'forme1'], vue, new Map());
  assert.deepEqual(element.values.map((v) => [v.id, v.name, v.type]), [['four', 'Four', 'f64'], ['alarme_haute', 'alarme haute', 'bool']]);
  assert.deepEqual(element.items[1].rules, [{ key: 'h', var: 'four', map: [[0, 10]] }, { key: 'fill', var: 'alarme_haute', map: [[true, 'red']] }]);
  assert.deepEqual(settled({ ...element, values: [...element.values, { id: 'reste', name: 'reste', type: 'bool', role: 'indicator' }] }, new Map()).values.map((v) => v.id), ['four', 'alarme_haute']);
  // Gardé de nouveau, un bloc que rien ne lie redonne ses valeurs, sous leur nom.
  const encore = garde(['vanne1'], posee(), new Map()).element;
  assert.deepEqual(encore.values, REGLEE.values);
  assert.deepEqual(encore.items.map((it) => it.rules), REGLEE.items.map((it) => it.rules));
  // Défait, chaque pièce suit sa variable d'elle-même ; ce qui attendait une valeur n'a plus rien à attendre.
  const items = posee({ position: 'v1' });
  loosenBlock(items, 'vanne1');
  assert.ok(!('rules' in said(items).get('vanne1_corps')));
  assert.deepEqual(reglesDe(items, 'vanne1_volet').map((r) => [r.key, r.var, 'value' in r]), [['angle', 'v1', false], ['y', 'v1', false]]);
});

essai('ce qui suit une valeur, sur une face-avant', () => {
  const { pieces, values } = piecesApart(REGLEE, () => true);
  assert.deepEqual(values.map((v) => [v.id, v.seen]), [['ouverte', false], ['position', false]]);
  assert.deepEqual(pieces.map((p) => p.rules.map((r) => [r.key, r.var])), [[['fill', 'ouverte']], [['angle', 'position'], ['y', 'position']]]);
  assert.ok(pieces.every((p) => !('rules' in p.set)));
});

essai('pièce par pièce, sur une face-avant', () => {
  const takes = (kind) => ['label', 'panel', 'tabs', 'menu', 'clock'].includes(kind);
  const model = {
    ...VANNE, w: 300,
    values: [...VANNE.values, { id: 'etrange', name: 'Étrange', role: 'indicator' }],
    items: [...VANNE.items, { id: 'champ2', kind: 'field', var: 'position', role: 'indicator', x: 0, y: 5 }, { id: 'groupe1', kind: 'group', var: 'etrange', role: 'indicator', x: 0, y: 5 },
      { id: 'horloge1', kind: 'clock', x: 250, y: 0, w: 40, design: 'soft' }, { id: 'voyant2', kind: 'led', x: 0, y: 0 }],
  };
  const { pieces, values, left, depth } = piecesApart(model, takes);
  assert.deepEqual(pieces.map((p) => [p.id, p.decor, p.in, p.page, p.x, p.y, p.value, p.more]), [
    ['panneau1', true, null, undefined, 0, 60, null, []], ['onglets1', true, 'panneau1', undefined, 9, 9, 'page', []], ['voyant1', false, null, undefined, 100, 10, 'ouverte', []],
    ['champ1', false, 'onglets1', 'p1', 10, 10, 'consigne', []], ['courbe1', false, 'onglets1', 'p2', 10, 10, 'position', ['debit']], ['horloge1', true, null, undefined, 250, 0, null, []],
  ]);
  assert.deepEqual(pieces.map((p) => p.set), [
    { w: 240, h: 140 }, { w: 220, h: 120, pages: VANNE.items[2].pages }, { label: 'Ouverte' }, { w: 100, label: 'Consigne' }, { w: 180, h: 60, label: 'Position' }, { w: 40, design: 'soft' },
  ]);
  // Celles que rien ne montre viennent quand même : l'une dit l'onglet, l'autre se trace avec une autre.
  assert.deepEqual(values.map((v) => [v.id, v.seen]), [['ouverte', true], ['position', true], ['consigne', true], ['debit', false], ['page', false]]);
  assert.deepEqual(left, [{ id: 'corps', why: 'kind' }, { id: 'champ2', why: 'again' }, { id: 'groupe1', why: 'type' }, { id: 'voyant2', why: 'kind' }]);
  assert.equal(depth, 2);
  assert.deepEqual(piecesApart({ ...SEUL, items: [] }, takes), { pieces: [], values: [], left: [], depth: 0 });
  // Le nom qu'aurait son bloc : le premier dont aucune variable ne porte le nom.
  const pris = new Set(['vanne_3_voies1 Débit', 'vanne_3_voies3 Page']);
  assert.equal(blockFor(VANNE, (name) => pris.has(name)), 'vanne_3_voies2');
});

essai('garder un groupe d\'une face-avant', () => {
  // Ce qu'elle montre (sheetItems) : une entrée, une sortie, une variable locale, une globale ; un panneau, un texte, une barre de menus.
  const v = (id, name, type, scope, more = {}) => ({ id, name, type, scope, ...more });
  const vars = [v('a', 'Consigne gaz', 'f64', 'in'), v('b', 'mesure', 'f64', 'out', { base: 'hex' }), v('c', 'débit', 'f64', 'local'), v('d', 'article', 'string', 'local'), v('e', 'cachée', 'bool', 'local')];
  const panel = [
    { id: 'd1', kind: 'panel', name: 'Panneau1', x: 0, y: 0, w: 200, h: 200, text: 'Voie' }, { var: 'a', in: 'd1', x: 10, y: 10, design: 'soft', style: 'slider' },
    { var: 'b', in: 'd1', x: 10, y: 60, style: 'chart', more: ['c'], w: 150, h: 90 }, { id: 'd2', kind: 'text', name: 'Texte1', x: 220, y: 5, text: 'Four' },
    { var: 'c', x: 220, y: 40 }, { var: 'd', role: 'control', hidden: true }, { id: 'd3', kind: 'menu', name: 'Menus1', x: 220, y: 90, w: 200, menuVar: 'd', menus: [{ id: 'm', title: 'M' }] },
    { global: 'g', role: 'control', x: 220, y: 130 },
  ];
  const list = sheetItems(vars, panel, (x) => x.type, fields, [v('g', 'arrêt', 'bool', 'global')]);
  const { items, variables, names } = viewLike(list);
  assert.deepEqual([...names], [['d:d1', 'Panneau1'], ['v:a', 'consigne_gaz'], ['v:b', 'mesure'], ['v:c', 'debit'], ['g:g', 'arret'], ['d:d2', 'Texte1'], ['d:d3', 'Menus1']]);
  const { element, left } = captured(items, [...names.values()], { boxes: new Map(items.map((it) => [it.id, { x: it.x, y: it.y, w: it.w || 100, h: it.h || 30 }])), variables, fields });
  assert.deepEqual(left, []);
  assert.deepEqual(element.items, [
    { id: 'Panneau1', kind: 'panel', x: 0, y: 0, w: 200, h: 200, text: 'Voie' },             // les conteneurs, derrière le reste
    { id: 'consigne_gaz', kind: 'slider', x: 10, y: 10, design: 'soft', in: 'Panneau1', var: 'consigne_gaz', role: 'control' },
    { id: 'mesure', kind: 'chart', x: 10, y: 60, w: 150, h: 90, in: 'Panneau1', var: 'mesure', role: 'indicator', base: 'hex', more: ['debit'] },
    { id: 'debit', kind: 'field', x: 220, y: 40, var: 'debit', role: 'indicator' }, { id: 'arret', kind: 'button', x: 220, y: 130, var: 'arret', role: 'control' },
    { id: 'Texte1', kind: 'label', x: 220, y: 5, text: 'Four' },
    { id: 'Menus1', kind: 'menu', x: 220, y: 90, w: 200, menus: [{ id: 'm', title: 'M' }], var: 'article' },
  ]);
  assert.deepEqual(element.values.map((x) => [x.name, x.type, x.role]), [['Consigne gaz', 'f64', 'control'], ['mesure', 'f64', 'indicator'], ['débit', 'f64', 'indicator'], ['arrêt', 'bool', 'control'], ['article', 'string', 'control']]);
});

essai('dans l\'IHM d\'un projet textuel', () => {
  setCodeTable(JSON.parse(readFileSync(new URL('../resources/ihm.elements.json', import.meta.url), 'utf8')).code);
  const modele = {
    key: 'kv', name: 'Vanne', w: 200, h: 150,
    values: [{ id: 'ouverte', name: 'ouverte', type: 'bool', role: 'indicator' }, { id: 'tours', name: 'tours', type: 'i32', role: 'control' },
      { id: 'debit', name: 'débit', type: 'f32', role: 'indicator' }, { id: 'fuite', name: 'fuite', type: 'f64', role: 'indicator' }, { id: 'mode', name: 'mode', role: 'control' }],
    items: [
      { id: 'voyant1', kind: 'led', x: 0, y: 0, var: 'ouverte', role: 'indicator', color: 'green' }, { id: 'champ1', kind: 'field', x: 0, y: 40, var: 'tours', role: 'control' },
      { id: 'champ2', kind: 'field', x: 0, y: 80, var: 'debit', role: 'indicator' }, { id: 'courbe1', kind: 'chart', x: 80, y: 0, w: 100, h: 100, var: 'debit', more: ['fuite'], role: 'indicator' },
      { id: 'liste1', kind: 'select', x: 0, y: 120, var: 'mode', role: 'control' }, { id: 'titre', kind: 'label', x: 80, y: 110, text: 'Vanne' },
    ],
  };
  const avant = clone(modele);
  // Chaque pièce porte sa valeur : du type de celle qu'elle montrait, si sa forme l'admet et que ce n'est pas son type d'office. Son libellé
  // est le nom de cette valeur, comme dans la page de l'élément.
  const choix = [1, 2, 3].map((k) => ({ id: 'Choice' + k, title: 'Choix ' + k }));
  const posee = ownToCode(modele);
  assert.deepEqual(posee, {
    ...modele, values: [],
    items: [
      { id: 'voyant1', kind: 'led', x: 0, y: 0, color: 'green', label: 'ouverte' }, { id: 'champ1', kind: 'field', x: 0, y: 40, role: 'control', type: 'i32', label: 'tours' },
      { id: 'champ2', kind: 'field', x: 0, y: 80, label: 'débit' }, { id: 'courbe1', kind: 'chart', x: 80, y: 0, w: 100, h: 100, curves: ['débit', 'fuite'], label: 'débit' },
      { id: 'liste1', kind: 'select', x: 0, y: 120, choices: choix, label: 'mode' }, { id: 'titre', kind: 'label', x: 80, y: 110, text: 'Vanne' },
    ],
  });
  assert.deepEqual(modele, avant, 'le modèle n\'est pas touché');
  // Posé, il est à jour tant que son modèle ne change pas ; ensuite, il en reprend le dessin, et ce qu'une pièce a pris ici reste.
  const items = newBlock(posee);
  assert.deepEqual(items.map((it) => it.id), ['vanne1', 'vanne1_voyant1', 'vanne1_champ1', 'vanne1_champ2', 'vanne1_courbe1', 'vanne1_liste1', 'vanne1_titre']);
  assert.equal(isStale(items[0], ownToCode(modele)), false);
  Object.assign(items[2], { default: 12, on: 'OnTours' });
  modele.items[1].label = 'Tours par minute';
  assert.equal(isStale(items[0], ownToCode(modele)), true);
  refreshBlock(items, 'vanne1', ownToCode(modele), { variables: [], fields });
  assert.deepEqual(items[2], { id: 'vanne1_champ1', kind: 'field', x: 0, y: 40, in: 'vanne1', piece: 'champ1', role: 'control', type: 'i32', label: 'Tours par minute', default: 12, on: 'OnTours' });
  // Recopié dans l'IHM d'un projet à diagrammes : il attend de nouveau ses valeurs, et n'a plus rien de ce que ses pièces valaient ici.
  const ailleurs = recast(clone(items), false, [modele]);
  assert.deepEqual(ailleurs[0].from, modelOf(modele));
  assert.deepEqual(ailleurs[0].links, {});
  assert.deepEqual(ailleurs[2], { id: 'vanne1_champ1', kind: 'field', x: 0, y: 40, in: 'vanne1', piece: 'champ1', role: 'control', label: 'Tours par minute' });
  assert.equal(isStale(ailleurs[0], modele), false);
  linkBlock(ailleurs, 'vanne1', { tours: 'a' }, [{ id: 'a', name: 'n', type: 'i32', scope: 'local' }]);
  assert.equal(ailleurs[2].var, 'a');
  // De là, dans celle d'un projet textuel, il ne nomme plus aucune variable ; ses pièces y portent leurs valeurs, comme s'il y était posé.
  const revenu = recast(clone(ailleurs), true);
  assert.deepEqual(revenu, newBlock(ownToCode(modele)));
  // Son modèle a changé, ou n'est plus là : d'un projet textuel à un autre, il ne sait plus ce qu'il attendait. Ses pièces restent, séparées.
  for (const elements of [[], [{ ...modele, w: 300 }]]) {
    const seul = recast(clone(items), false, elements);
    assert.deepEqual(seul.map((it) => it.id), items.slice(1).map((it) => it.id));
    assert.ok(seul.every((it) => !it.in && !it.piece && !it.from));
  }
  // Gardé de là : une valeur par élément, à son nom ; ni ce qu'il vaut au départ, ni la fonction qu'il appelle.
  const vue = [
    { id: 'Speed', kind: 'slider', x: 10, y: 10, w: 200, type: 'i32', default: 5, on: 'OnSpeed', label: 'Vitesse' }, { id: 'Trace', kind: 'chart', x: 10, y: 80, w: 200, h: 90, curves: [{ id: 'Real', title: 'Mesure' }, 'Consigne'] },
    { id: 'Mode', kind: 'select', x: 10, y: 180, w: 100, choices: choix }, { id: 'Clock', kind: 'clock', x: 10, y: 220, w: 100, h: 20 },
  ];
  const { types } = codeProject({ items: vue });   // les choix d'une liste, que l'éditeur connaît
  setNamedTypes(() => types);
  const { items: donnees, variables } = codeToOwn(vue);
  const { element } = captured(donnees, vue.map((it) => it.id), { boxes: new Map(vue.map((it) => [it.id, { x: it.x, y: it.y, w: it.w, h: it.h || 40 }])), variables, fields });
  assert.deepEqual(element.items, [
    { id: 'Speed', kind: 'slider', x: 0, y: 0, w: 200, var: 'vitesse', role: 'control' }, { id: 'Trace', kind: 'chart', x: 0, y: 70, w: 200, h: 90, names: 'Mesure\nConsigne', var: 'trace', role: 'indicator', more: ['trace_2'] },
    { id: 'Mode', kind: 'select', x: 0, y: 170, w: 100, var: 'mode', role: 'control' }, { id: 'Clock', kind: 'clock', x: 0, y: 210, w: 100, h: 20, role: 'indicator' },
  ]);
  assert.deepEqual(element.values, [{ id: 'vitesse', name: 'Vitesse', type: 'i32', role: 'control' }, { id: 'trace', name: 'Trace', type: 'f64', role: 'indicator' }, { id: 'trace_2', name: 'Trace 2', type: 'f64', role: 'indicator' },
    { id: 'mode', name: 'Mode', role: 'control' }]);
  setNamedTypes(() => []);
});

essai('ce qui suit une valeur, dans l\'IHM d\'un projet textuel', () => {
  const lignes = [[0, 90], [100, 0]];
  const modele = {
    key: 'kv', name: 'Vanne', w: 100, h: 80,
    values: [{ id: 'position', name: 'position', type: 'f32', role: 'indicator' }, { id: 'ouverte', name: 'ouverte', type: 'bool', role: 'indicator' },
      { id: 'mode', name: 'mode', role: 'control' }, { id: 'champ', name: 'champ', type: 'string', role: 'indicator' }, { id: 'muet', name: 'muet', type: 'i32', role: 'indicator' }],
    items: [
      { id: 'volet', kind: 'shape', x: 10, y: 0, w: 20, h: 60, rules: [{ key: 'angle', var: 'position', map: lignes }, { key: 'fill', var: 'ouverte', map: [[true, 'green']] }] },
      { id: 'champ', kind: 'field', x: 0, y: 60, var: 'position', role: 'indicator', rules: [{ key: 'ink', var: 'mode', map: [['v1', 'red']] }] },
      { id: 'liste', kind: 'select', x: 50, y: 60, var: 'mode', role: 'control' },
      { id: 'titre', kind: 'label', x: 50, y: 0, text: 'V', rules: [{ key: 'text', var: 'champ', map: [['', 'vide']] }] }, { id: 'tours', kind: 'gauge', x: 50, y: 20, var: 'muet', role: 'indicator' },
    ],
  };
  // La pièce qui montrait une valeur la porte ; sinon une de plus, qui ne se voit pas. Une valeur que rien ne suit n'est plus à lier.
  const posee = ownToCode(modele);
  assert.deepEqual(posee.values.map((x) => [x.id, x.piece]), [['position', 'champ'], ['ouverte', 'ouverte'], ['mode', 'liste'], ['champ', 'champ_2']]);
  assert.deepEqual(posee.items.slice(5), [
    { id: 'ouverte', kind: 'led', x: 0, y: 0, w: 20, h: 20, label: 'ouverte', hideLabel: true, invisible: true },
    { id: 'champ_2', kind: 'text', x: 0, y: 0, w: 80, h: 20, label: 'champ', hideLabel: true, invisible: true },
  ]);
  const items = newBlock(posee);
  const par = said(items);
  assert.deepEqual(items[0].links, { position: 'vanne1_champ', ouverte: 'vanne1_ouverte', mode: 'vanne1_liste', champ: 'vanne1_champ_2' });
  assert.deepEqual(par.get('vanne1_volet').rules, [{ key: 'angle', value: 'position', map: lignes, var: 'vanne1_champ' }, { key: 'fill', value: 'ouverte', map: [[true, 'green']], var: 'vanne1_ouverte' }]);
  assert.ok(items.every((it) => !it.var));
  assert.equal(isStale(items[0], ownToCode(modele)), false);
  // Un autre nom, une copie : ce qui suivait une pièce suit la même.
  const names = newNames(items, 'vanne1', 'v');
  const copie = clone(items);
  followNames(copie, names);
  assert.deepEqual(copie[0].links, { position: 'v_champ', ouverte: 'v_ouverte', mode: 'v_liste', champ: 'v_champ_2' });
  assert.equal(copie[1].rules[0].var, 'v_champ');
  // Un autre élément de l'IHM, choisi dans la fiche, y reste quand le modèle change ; une valeur de plus suit sa pièce.
  const ailleurs = [{ id: 'Speed', name: 'Speed', type: 'f64', scope: 'local', role: 'control' }];
  linkBlock(items, 'vanne1', { position: 'Speed' }, ailleurs);
  modele.values.push({ id: 'alarme', name: 'alarme', type: 'bool', role: 'indicator' });
  modele.items[3].rules.push({ key: 'invisible', var: 'alarme', map: [[false, true]] });
  assert.equal(isStale(items[0], ownToCode(modele)), true);
  refreshBlock(items, 'vanne1', ownToCode(modele), { variables: [...ailleurs, ...codeProject({ items }).variables], fields });
  assert.equal(items[0].links.position, 'Speed');
  assert.equal(items[0].links.alarme, 'vanne1_alarme');
  assert.deepEqual(said(items).get('vanne1_titre').rules.map((r) => r.var), ['vanne1_champ_2', 'vanne1_alarme']);
  // Dans l'IHM d'un projet à diagrammes, elles attendent des variables ; de retour, leurs pièces.
  const diagramme = recast(clone(items), false, [modele]);
  assert.deepEqual(diagramme[0].links, {});
  assert.ok(diagramme.every((it) => (it.rules || []).every((r) => !r.var && r.value)));
  const retour = recast(clone(diagramme), true);
  assert.deepEqual(said(retour).get('vanne1_volet').rules.map((r) => r.var), ['vanne1_champ', 'vanne1_ouverte']);
  // Gardé de là : chaque réglage suit la valeur que devient l'élément.
  const vue = [{ id: 'Speed', kind: 'slider', x: 0, y: 0, w: 200, h: 30 }, { id: 'Volet', kind: 'shape', x: 0, y: 40, w: 20, h: 60, rules: [{ key: 'angle', var: 'Speed', map: lignes }] }];
  const { items: donnees, variables } = codeToOwn(vue);
  const { element } = captured(donnees, ['Speed', 'Volet'], { boxes: new Map(vue.map((it) => [it.id, { x: it.x, y: it.y, w: it.w, h: it.h }])), variables, fields });
  assert.deepEqual(element.items[1].rules, [{ key: 'angle', var: element.values[0].id, map: lignes }]);
});

essai('les choix d\'une liste changent de rang : ce qui la suit aussi', () => {
  const items = [{ id: 'Mode', kind: 'select' }, { id: 'Autre', kind: 'label', rules: [{ key: 'ink', var: 'Speed', map: [[0, 'red']] }] },
    { id: 'Titre', kind: 'label', rules: [{ key: 'ink', var: 'Mode', map: [['v0', 'red'], ['v2', 'green']] }, { key: 'text', var: 'Speed', map: [[0, 'a']] }] }];
  const avant = ['a', 'b', 'c'];
  for (const [apres, lignes] of [[['c', 'a', 'b'], [['v1', 'red'], ['v0', 'green']]], [['b', 'c'], [['v1', 'green']]], [avant, [['v0', 'red'], ['v2', 'green']]]]) {
    assert.deepEqual(reranked(items, 'Mode', (r) => apres.indexOf(avant[r])), [['Titre', { rules: [{ key: 'ink', var: 'Mode', map: lignes }, items[2].rules[1]] }]]);
  }
});

console.log(`éléments personnels : ${count} essais du calcul`);
