// Ce que l'éditeur sait des types depuis la 0.39, sans navigateur, sous Node : les entiers de 8 à 64 bits (leur
// texte, leur lecture, leurs bornes, les entiers de 64 bits au-delà de 2^53), le flottant simple, les énumérations
// du projet (web/js/types.js), les cas d'une condition sur une énumération (web/js/structures.js) et les
// constantes typées (web/js/blocks.js, web/js/choices.js). Depuis la 0.40, le champ d'un champ que montrent
// « Assembler » et « Désassembler » (web/js/blocks.js). Depuis la 0.41, les classes : le type d'un objet, les nœuds
// d'une classe, les attributs publics et privés (web/js/types.js, web/js/blocks.js). Depuis la 0.44, l'héritage : la
// chaîne d'une classe, ses interfaces, les portées, les attributs et les méthodes hérités, « Méthode parente ». Depuis
// la 0.48, la fenêtre de la famille Système : une référence, qui part vide. Depuis la 0.50, l'image : une valeur, qui
// part vide aussi. Depuis la 0.57, les types d'un cadre d'une structure de spécialisation (web/js/structures.js).
//
//     node tests/types.test.mjs     (lancé par tests/test_types_editeur.py)
import assert from 'node:assert/strict';

const T = await import('../web/js/types.js');
const S = await import('../web/js/structures.js');
const B = await import('../web/js/blocks.js');
const C = await import('../web/js/choices.js');

let checks = 0;
const eq = (a, b, what) => {
  checks++;
  assert.deepEqual(a, b, what);
};

// --- Entiers : texte, lecture, bornes --------------------------------------------------------------------------------
eq(T.intText(-1, 'hex'), '0xFFFFFFFF', 'un I32 négatif par son motif de 32 bits');
eq(T.intText(-1, 'hex', 'i8'), '0xFF');
eq(T.intText(-1, 'bin', 'i8'), '0b1111_1111');
eq(T.intText(200, '', 'u8'), '200');
eq(T.intText(4095, 'hex', 'u16'), '0x0FFF');
eq(T.intText('18446744073709551615', '', 'u64'), '18446744073709551615');
eq(T.intText('18446744073709551615', 'hex', 'u64'), '0xFFFFFFFFFFFFFFFF');
eq(T.intText(-1, 'hex', 'i64'), '0xFFFFFFFFFFFFFFFF');
eq(T.intText('-9223372036854775808', '', 'i64'), '-9223372036854775808');
for (const [text, type, value] of [
  ['0xFF', 'i8', -1], ['0xFF', 'u8', 255], ['-128', 'i8', -128], ['0b1000_0000', 'i8', -128], ['+0x7F', 'i8', 127], ['0xFFFF', 'i16', -1],
  ['0xFFFFFFFF', 'i32', -1], ['4_000_000_000', 'u32', 4000000000], ['0xFFFFFFFFFFFFFFFF', 'i64', -1],
  ['18446744073709551615', 'u64', '18446744073709551615'], ['9007199254740992', 'i64', 9007199254740992],
  ['9007199254740993', 'i64', '9007199254740993'], ['-9223372036854775808', 'i64', '-9223372036854775808'], ['-0', 'u8', 0],
]) eq(T.parseInteger(text, type), { ok: true, value }, `${text} en ${type}`);
for (const [text, type] of [
  ['256', 'u8'], ['-1', 'u8'], ['-129', 'i8'], ['128', 'i8'], ['0x100', 'u8'], ['+0x80', 'i8'], ['2147483648', 'i32'], ['18446744073709551616', 'u64'],
  ['-9223372036854775809', 'i64'], ['1.5', 'u8'], ['', 'u8'], ['0x', 'u8'], ['4__2', 'u8'],
]) eq(T.parseInteger(text, type).ok, false, `${text} n'est pas un ${type}`);
eq(T.parseInteger('0xFFFFFFFF'), { ok: true, value: -1 }, 'sans type : un I32, comme avant la 0.39');
eq(T.clampInt('u8', 300.4), 255);
eq(T.clampInt('u8', -3), 0);
eq(T.clampInt('i8', -1000), -128);
eq(T.clampInt('i16', 2.5), 3);
eq(T.clampInt('u32', Infinity), 4294967295);
eq(T.clampInt('i32', NaN), 0);
eq(T.clampInt('u64', 1e30), '18446744073709551615');
eq(T.clampInt('i64', '-9223372036854775808'), '-9223372036854775808');

// --- Valeurs saisies et montrées ----------------------------------------------------------------------------------------
eq(T.parseValue('u8', '300'), { ok: true, value: 255 }, 'une saisie hors du type est ramenée à sa borne');
eq(T.parseValue('u8', '2,6'), { ok: true, value: 3 });
eq(T.parseValue('u8[]', '1; 2 0xFF'), { ok: true, value: [1, 2, 255] });
eq(T.parseValue('i8[]', '1 2 0xFF'), { ok: true, value: [1, 2, -1] });
eq(T.parseValue('f32', '2,5'), { ok: true, value: 2.5 });
eq(T.parseValue('u64', '18446744073709551615'), { ok: true, value: '18446744073709551615' });
eq(T.formatValue('u8', 200, 'hex'), '0xC8');
eq(T.formatValue('u64', '18446744073709551615'), '18446744073709551615');
eq(T.formatValue('i16[]', [1, -2]), '[1; -2]');
eq(T.valueText('u16[]', [1, 4095], 'hex'), '0x01; 0x0FFF');
eq(T.defaultValue('u8'), 0);
eq(T.defaultValue('u64[]'), []);
eq(T.convertValue(300, 'u8'), 255, 'un changement de type borne la valeur');
eq(T.convertValue(255, 'i8'), 127);
eq(T.convertValue('9007199254740993', 'i64'), '9007199254740993');
eq(T.convertValue('3', 'f32'), 3);
eq(T.convertValue([1, 300], 'u8[]'), [1, 255]);

// --- Libellés, classes, types C++ -----------------------------------------------------------------------------------------
eq(T.typeClass('u8'), 't-i32 t-u8', 'un entier a la couleur des entiers, et dit son type');
eq(T.typeClass('i32'), 't-i32');
eq(T.typeClass('f32[]'), 't-f64 t-f32 arr');
eq(T.typeClass('f64'), 't-f64');
eq(T.typeLabel('u8'), 'entier (U8)');
eq(T.typeAbbr('f32'), 'SGL');
eq(T.cppType('u16[]'), 'std::vector<uint16_t>');
eq(T.cppType('i64'), 'int64_t');
eq(T.isConcrete('u64'), true);
eq(T.isConcrete('int'), false, '« int » est une broche générique');
eq(T.isIntegerType('u8'), true);
eq(T.isIntegerType('f32'), false);
eq(T.toneOf('u16[]'), 'i32');
eq(T.toneOf('f32'), 'f64');
eq(T.BASE_TYPES.slice(0, 14).map(([type]) => type), ['f64', 'i32', 'bool', 'string', 'c64', 'mat', 'f32', 'i8', 'i16', 'i64', 'u8', 'u16', 'u32', 'u64']);

// --- Énumérations du projet affiché ----------------------------------------------------------------------------------------
const types = [
  { id: 't1', kind: 'enum', name: 'État', values: [{ id: 'v1', name: 'Arrêt', value: 0 }, { id: 'v2', name: 'En marche', value: 1 }, { id: 'v3', name: 'Défaut, grave', value: 5 }] },
  { id: 't2', kind: 'cluster', name: 'Mesure', fields: [{ id: 'f1', name: 'x', type: 'f64' }] },
];
eq(T.isEnum('État'), false, 'sans projet, un nom de type est un cluster');
eq(T.isCluster('État'), true);
T.setNamedTypes(() => types);
eq(T.isEnum('État'), true);
eq(T.isEnum('État[]'), true);
eq(T.isCluster('État'), false);
eq(T.isCluster('Mesure'), true);
eq(T.isEnum('Mesure'), false);
eq(T.typeLabel('État'), 'énumération « État »');
eq(T.typeAbbr('État'), 'ENUM');
eq(T.typeClass('État'), 't-enum enu');
eq(T.typeClass('Mesure[]'), 't-cluster clu arr');
eq(T.toneOf('État'), 'enum');
eq(T.toneOf('Mesure'), 'cluster');
eq(T.defaultValue('État'), 'v1', 'une énumération part de sa première valeur');
eq(T.defaultValue('État[]'), []);
eq(T.defaultValue('Mesure'), null);
eq(T.formatValue('État', 'v2'), 'En marche', 'une valeur se montre par son nom');
eq(T.formatValue('État', null), 'Arrêt');
eq(T.formatValue('État', 'v9'), '? (v9)', 'une valeur que l\'énumération n\'a plus');
eq(T.formatValue('État[]', ['v2', 'v1']), '[En marche; Arrêt]');
eq(T.parseValue('État', 'En marche'), { ok: true, value: 'v2' }, 'et se saisit par son nom');
eq(T.parseValue('État', 'en marche').ok, false);
eq(T.parseValue('État[]', 'En marche; Arrêt'), { ok: true, value: ['v2', 'v1'] });
eq(T.parseValue('État[]', 'En marche\nArrêt;'), { ok: true, value: ['v2', 'v1'] });
eq(T.parseValue('État[]', 'En marche Arrêt').ok, false, 'un nom peut contenir une espace : seul le point-virgule sépare');
eq(T.parseValue('État[]', ''), { ok: true, value: [] });
eq(T.parseValue('État[][]', 'En marche; Arrêt\nArrêt'), { ok: true, value: [['v2', 'v1'], ['v1']] });
eq(T.valueText('État[][]', [['v2', 'v1'], ['v1']]), 'En marche; Arrêt\nArrêt');
eq(T.convertValue('v2', 'État'), 'v2');
eq(T.convertValue(3, 'État'), 'v1', 'ce qui n\'est pas une valeur devient la première');
eq(T.isEditable('État'), true);
eq(T.isEditable('Mesure'), false);
eq(C.fitsType('État', 'v3'), true);
eq(C.fitsType('État', 'v9'), false);
eq(C.fitsType('u8', 255), true);
eq(C.fitsType('u8', 256), false);
eq(C.fitsType('i8', -128), true);
eq(C.fitsType('f32', 0.5), true);

// --- Les cas d'une condition sur une énumération -----------------------------------------------------------------------------
const node = { type: 'case', props: { selector: 'enum', type: 'État' }, frames: [{ values: ['v1'] }, { values: ['v2', 'v3'], default: true }, { values: [] }] };
eq(S.caseKind(node), 'enum');
eq(S.caseEnum(node), 'État');
eq(S.caseEnum({ type: 'case', props: { selector: 'int' }, frames: [] }), null);
eq(S.frameLabel(node, 0), 'Arrêt');
eq(S.frameLabel(node, 1), 'En marche, "Défaut, grave", défaut', 'un nom qui contient une virgule est entre guillemets');
eq(S.frameLabel(node, 2), 'sans valeur');
eq(S.caseValuesText(node.frames[1], 'État'), 'En marche, "Défaut, grave"');
eq(S.parseCaseValues('En marche, "Défaut, grave"', 'enum', 'État'), { ok: true, values: ['v2', 'v3'] }, 'et se relit');
eq(S.parseCaseValues('Arrêt; Arrêt', 'enum', 'État'), { ok: true, values: ['v1'] });
eq(S.parseCaseValues('Panne', 'enum', 'État').ok, false);
assert.match(S.parseCaseValues('Panne', 'enum', 'État').error, /« Panne » n'est pas une valeur de l'énumération « État »/);
eq(S.parseCaseValues('1, 2', 'int'), { ok: true, values: [1, 2] }, 'les autres natures lisent comme avant');
eq(S.parseCaseValues('a, "b, c"', 'string'), { ok: true, values: ['a', 'b, c'] });

// --- Constantes typées, nœuds d'une énumération -------------------------------------------------------------------------------
const constante = { represents: ['i32', 'i8', 'u8'], outputs: [{ id: 'out', name: 'valeur', type: 'i32' }] };
eq(B.representedType(constante, {}), 'i32', 'sans type dit, celui du bloc');
eq(B.representedType(constante, { type: 'u8' }), 'u8');
eq(B.representedType(constante, { type: 'f64' }), 'i32', 'un type que la constante ne propose pas');
eq(B.representedType({ outputs: [] }, { type: 'u8' }), null);
eq(B.blockOutputs(constante, { type: 'u8' }), [{ id: 'out', name: 'valeur', type: 'u8' }]);
eq(B.blockOutputs(constante, {}), [{ id: 'out', name: 'valeur', type: 'i32' }]);
eq(B.enumOf(types, 'État').id, 't1');
eq(B.enumOf(types, 'Mesure'), null);
eq(B.clusterOf(types, 'État'), null, 'une énumération n\'est pas un cluster');
eq(B.clusterOf(types, 'Mesure').id, 't2');
const vers = B.enumDef({ type: 'toenum', props: { type: 'État' } }, types);
eq(vers.name, 'Vers État');
eq(vers.inputs.map((p) => [p.id, p.type, !!p.optional]), [['x', 'any', false], ['fallback', 'État', true]]);
eq(vers.outputs.map((p) => [p.id, p.type]), [['out', 'État'], ['found', 'bool']]);
eq(B.enumDef({ type: 'enum', props: { type: 'État' } }, types).outputs, [{ id: 'out', name: 'État', type: 'État' }]);
eq(B.enumDef({ type: 'toenum', props: { type: 'Mesure' } }, types), null);

// --- Le champ d'un champ (0.40) --------------------------------------------------------------------------------------------
const limites = { id: 't6', kind: 'cluster', name: 'Limites', fields: [{ id: 'f1', name: 'min', type: 'f64' }, { id: 'f2', name: 'max', type: 'f64', description: 'borne haute' }] };
const releve = { id: 't7', kind: 'cluster', name: 'Relevé', fields: [
  { id: 'f1', name: 'valeur', type: 'f64' }, { id: 'f4', name: 'limites', type: 'Limites' },
  { id: 'f5', name: 'toutes', type: 'Limites[]' }, { id: 'f6', name: 'état', type: 'État' }] };
const projet = [types[0], limites, releve];
eq(B.fieldPath(projet, releve, 'f4.f2').map((x) => x.name), ['limites', 'max']);
eq(B.fieldPath(projet, releve, 'f4').map((x) => x.name), ['limites']);
eq(B.fieldPath(projet, releve, 'f4.f9'), null, 'un champ que le sous-cluster n\'a pas');
eq(B.fieldPath(projet, releve, 'f1.f1'), null, 'un nombre n\'a pas de champ');
eq(B.fieldPath(projet, releve, 'f5.f1'), null, 'un tableau de clusters non plus, sans indice');
eq(B.fieldPath(projet, releve, 'f6.v1'), null, 'ni une énumération');
eq(B.fieldPaths(projet, releve).map((q) => [q.id, q.name, q.depth]),
  [['f1', 'valeur', 0], ['f4', 'limites', 0], ['f4.f1', 'limites.min', 1], ['f4.f2', 'limites.max', 1], ['f5', 'toutes', 0], ['f6', 'état', 0]]);
eq(B.fieldPaths(projet, releve)[3].description, 'borne haute');
eq([B.overlaps('f4', 'f4.f1'), B.overlaps('f4.f1', 'f4'), B.overlaps('f4', 'f41'), B.overlaps('f4.f1', 'f4.f2'), B.overlaps('f1', 'f1')], [true, true, false, false, true]);
const lire = { type: 'unbundle', props: { type: 'Relevé', items: ['f4.f1', 'f1', 'f4.f9'] } };
eq(B.bundleDef(lire, projet).outputs.map((p) => [p.id, p.name, p.type, p.gone]),
  [['f4.f1', 'limites.min', 'f64', false], ['f1', 'valeur', 'f64', false], ['f4.f9', 'f4.f9', 'unknown', true]], 'une broche par chemin, nommée par les champs traversés');
const ecrire = { type: 'bundle', props: { type: 'Relevé', items: ['f4.f1'] } };
eq(B.bundleDef(ecrire, projet).inputs.map((p) => [p.id, p.name, p.type]), [['o', 'à partir de', 'Relevé'], ['f4.f1', 'limites.min', 'f64']]);
// La poignée : les champs du type d'abord, puis leurs sous-champs ; « Assembler » saute ce qui en recouvre un autre.
eq(B.resizeItems(['f4.f1'], 4, B.itemsClass(lire, [], projet)), ['f4.f1', 'f1', 'f4', 'f5']);
eq(B.resizeItems(['f4.f1'], 10, B.itemsClass(ecrire, [], projet)), ['f4.f1', 'f1', 'f5', 'f6', 'f4.f2']);
eq(B.itemRange(ecrire, [], projet).max, 5, 'autant que la poignée peut en ajouter');
eq(B.itemRange({ type: 'unbundle', props: { type: 'Relevé', items: ['f1'] } }, [], projet).max, 6, 'tous les chemins');
eq(B.resizeItems(['f4.f9', 'f1', 'f4.f2'], 2, B.itemsClass(lire, [], projet)), ['f1', 'f4.f2'], 'un chemin perdu part le premier');

// --- Les classes (0.41) ------------------------------------------------------------------------------------------------------
const capteur = { id: 't8', kind: 'class', name: 'Capteur', fields: [
  { id: 'f1', name: 'nom', type: 'string', access: 'public' }, { id: 'f2', name: 'gain', type: 'f64' },
  { id: 'f3', name: 'bornes', type: 'Limites', access: 'public' }, { id: 'f4', name: 'suivant', type: 'Capteur' }] };
const avecClasses = [...projet, capteur];
eq(T.isObject('Capteur'), false, 'sans projet, un nom de type est un cluster');
T.setNamedTypes(() => avecClasses);
eq([T.isObject('Capteur'), T.isCluster('Capteur'), T.isEnum('Capteur'), T.isCluster('Limites'), T.isObject('Limites')], [true, false, false, true, false]);
eq(T.typeLabel('Capteur'), 'objet « Capteur »');
eq(T.typeClass('Capteur'), 't-object ref', 'une référence, à la couleur des objets');
eq(T.toneOf('Capteur'), 'object');
eq(T.cppType('Capteur', { Capteur: 'Capteur' }), 'flrt::Ref<flt::Capteur>');
eq(T.splitType('Capteur[]'), { base: 'unknown', rank: 0 }, 'pas de tableau d\'objets');
eq([T.isUnarrayable('Capteur'), T.isHandle('Capteur'), T.isEditable('Capteur')], [true, true, false]);
eq(T.defaultValue('Capteur'), null);
eq(T.formatValue('Capteur', null), 'aucun objet');
eq(B.clusterOf(avecClasses, 'Capteur'), null, 'une classe n\'est pas un cluster');
eq(B.fieldsTypeOf(avecClasses, 'Capteur'), capteur);
// Les attributs : hors de la classe, les publics seuls, avec les champs de leurs clusters ; dans un membre, tous. Un
// attribut objet ne se traverse pas : un objet n'est pas un cluster.
eq(B.fieldPaths(avecClasses, capteur).map((q) => q.id), ['f1', 'f3', 'f3.f1', 'f3.f2']);
eq(B.fieldPaths(avecClasses, capteur, 'Capteur').map((q) => q.id), ['f1', 'f2', 'f3', 'f3.f1', 'f3.f2', 'f4']);
eq(B.fieldPath(avecClasses, capteur, 'f4.f1'), null);
// « Désassembler » sur un objet rend l'objet en tête ; « Assembler » le reçoit sans « à partir de », et le rend.
const lit = { type: 'unbundle', props: { type: 'Capteur', items: ['f1', 'f3.f2'] } };
eq(B.bundleDef(lit, avecClasses).outputs.map((p) => [p.id, p.name, p.type]), [['out', 'Capteur', 'Capteur'], ['f1', 'nom', 'string'], ['f3.f2', 'bornes.max', 'f64']]);
const change = { type: 'bundle', props: { type: 'Capteur', items: ['f1'] } };
eq(B.bundleDef(change, avecClasses).inputs.map((p) => [p.id, p.name, !!p.optional]), [['o', 'Capteur', false], ['f1', 'nom', false]]);
eq(B.itemRange(change, [], avecClasses).min, 1, '« Assembler » sur un objet change au moins un attribut');
eq(B.itemRange(change, [], avecClasses).max, 2, 'hors de la classe, les attributs publics, un sous-champ ne recouvrant pas son cluster');
eq(B.itemRange(change, [], avecClasses, 'Capteur').max, 4, 'dans la classe, tous');
// Les nœuds d'une classe : leurs broches viennent de l'interface du membre qu'ils exécutent.
const membres = { Capteur: [{ name: 'Constructeur', role: 'constructor' }, { name: 'lire', role: 'method' }, { name: 'Fin', role: 'destructor' }] };
const analyse = { vis: {
  'Capteur:Constructeur': { interface: { inputs: [{ id: 'v1', name: 'nom', type: 'string' }], outputs: [] } },
  'Capteur:lire': { interface: { inputs: [{ id: 'v1', name: 'voie', type: 'i32' }], outputs: [{ id: 'v2', name: 'valeur', type: 'f64' }] } },
} };
const pins = (def) => [def.inputs.map((p) => p.id), def.outputs.map((p) => p.id)];
eq(B.isClassNode({ type: 'invoke' }) && B.isClassNode({ type: 'self' }) && !B.isClassNode({ type: 'bundle' }), true);
eq(pins(B.classDef({ type: 'new', props: { type: 'Capteur' } }, avecClasses, analyse, membres)), [['v1'], ['out']]);
eq(B.classDef({ type: 'new', props: { type: 'Capteur' } }, avecClasses, analyse, membres).name, 'Instancier Capteur');
const appel = B.classDef({ type: 'invoke', props: { type: 'Capteur', method: 'lire' } }, avecClasses, analyse, membres);
eq([appel.name, ...pins(appel)], ['Capteur : lire', ['o', 'v1'], ['out', 'v2']], 'l\'objet entre et ressort en tête');
eq(B.classDef({ type: 'invoke', props: { type: 'Capteur', method: 'Fin' } }, avecClasses, analyse, membres).member, null, 'le destructeur ne s\'appelle pas');
eq(pins(B.classDef({ type: 'delete', props: { type: 'Capteur' } }, avecClasses, analyse, membres)), [['o'], []]);
eq(B.classDef({ type: 'delete', props: { type: 'Capteur' } }, avecClasses, analyse, membres).member.name, 'Fin');
eq(pins(B.classDef({ type: 'self', props: { type: 'Capteur' } }, avecClasses, analyse, membres)), [[], ['out']]);
eq(B.classDef({ type: 'new', props: { type: 'Limites' } }, avecClasses, analyse, membres), null, 'un cluster ne s\'instancie pas');
// « Propriétés » (0.42) : une ligne par attribut, « f2 » lu, « =f2 » écrit. Hors de la classe, un attribut privé ne
// s'offre que dans le sens de ses accesseurs reconnus par l'analyse ; dans un membre, tout se lit et s'écrit.
eq([B.objPropItem('=f2'), B.objPropItem('f2'), B.objPropText('f2', true), B.objPropText('f2', false)],
  [{ write: true, id: 'f2' }, { write: false, id: 'f2' }, '=f2', 'f2']);
const accesseurs = { ...analyse, types: { Capteur: { accessors: { f2: { get: 'get_gain' } } } } };
const vu = (owner, an = accesseurs) => B.objPropChoices(capteur, owner, an).map((c) => [c.id, c.read, c.write, c.get]);
eq(vu(null), [['f1', true, true, null], ['f2', true, false, 'get_gain'], ['f3', true, true, null]], 'un getter : lu seulement');
eq(vu(null, analyse).map((c) => c[0]), ['f1', 'f3'], 'privé sans accesseur : rien');
eq(vu('Capteur').map((c) => c.slice(0, 3)), [['f1', true, true], ['f2', true, true], ['f3', true, true], ['f4', true, true]], 'dans la classe, tout');
// L'accesseur d'abord, même pour un attribut public (0.43) ; dans la classe, aucun.
const publicAvecGetter = { ...analyse, types: { Capteur: { accessors: { f1: { get: 'get_nom', set: 'set_nom' } } } } };
eq([vu(null, publicAvecGetter)[0], vu('Capteur', publicAvecGetter)[0]], [['f1', true, true, 'get_nom'], ['f1', true, true, null]], 'public, par son getter');
const prop = { type: 'objprop', props: { type: 'Capteur', items: ['=f1', 'f2'] } };
const dp = B.classDef(prop, avecClasses, accesseurs, membres);
eq([dp.name, dp.inputs.map((p) => [p.id, p.row]), dp.outputs.map((p) => [p.id, p.name, p.type, p.row])],
  ['Propriétés Capteur', [['o', 0], ['=f1', 1]], [['out', 'Capteur', 'Capteur', 0], ['f2', 'gain', 'f64', 2]]], 'une rangée par ligne');
const cp = B.itemsClass(prop, [], avecClasses, null, accesseurs);
eq(B.itemRange(prop, [], avecClasses, null, accesseurs), { ...B.itemRange(prop, [], avecClasses, null, accesseurs), count: 2, min: 1, max: 5 },
  'lire et écrire nom et bornes, lire gain');
eq(B.resizeItems(['=f1', 'f2'], 5, cp), ['=f1', 'f2', 'f1', 'f3', '=f3'], 'les lectures manquantes, puis les écritures');
eq(B.resizeItems(['f9', '=f1', 'f2'], 2, cp), ['=f1', 'f2'], 'un attribut perdu part le premier');
eq(B.resizeItems(['f2'], 0, cp), ['f2'], 'au moins une ligne');
const tout = (items, write) => B.objPropAllItems(items, cp.choices, write);
eq(tout(['f1', 'f2', 'f3'], true), ['=f1', 'f2', '=f3'], 'tout en écriture : « gain » n\'a pas de setter');
eq(tout(['f1', '=f1'], true), ['f1', '=f1'], 'jamais deux fois la même ligne');
eq(tout(['=f1', 'f2', '=f3', 'f1'], false), ['=f1', 'f2', 'f3', 'f1'], 'tout en lecture');

// --- L'héritage (0.44) : la chaîne d'une classe, ses interfaces, les portées, les attributs et les méthodes hérités,
// « Méthode parente ». Mêmes règles que le cœur (analysis.cpp).
const reglable = { id: 't1', kind: 'class', name: 'Réglable', interface: true, fields: [] };
const appareil = { id: 't2', kind: 'class', name: 'Appareil', fields: [
  { id: 'f1', name: 'nom', type: 'string', access: 'protected' }, { id: 'f2', name: 'série', type: 'i32', access: 'public' }, { id: 'f3', name: 'secret', type: 'i32' }] };
const sonde = { id: 't3', kind: 'class', name: 'Sonde', base: 'Appareil', interfaces: ['Réglable'], fields: [{ id: 'f1', name: 'gain', type: 'f64' }] };
const fine = { id: 't4', kind: 'class', name: 'Fine', base: 'Sonde', fields: [] };
const famille = [reglable, appareil, sonde, fine];
const boucle = [{ id: 'b1', kind: 'class', name: 'X', base: 'Y', fields: [] }, { id: 'b2', kind: 'class', name: 'Y', base: 'X', fields: [] }];
const noms = (list) => list.map((t) => t.name);
eq([B.isInterfaceType(reglable), B.isInterfaceType(appareil), B.isInterfaceType(null)], [true, false, false]);
eq(noms(B.classAncestors(famille, 'Fine')), ['Sonde', 'Appareil'], 'de la base à la racine');
eq(noms(B.classAncestors(boucle, 'X')), ['Y'], 'une boucle s\'arrête');
eq(noms(B.classInterfaces(famille, 'Fine')), ['Réglable'], 'celles des ancêtres aussi');
eq([B.derivesFrom(famille, 'Fine', 'Appareil'), B.derivesFrom(famille, 'Fine', 'Réglable'), B.derivesFrom(famille, 'Appareil', 'Sonde'),
  B.derivesFrom(famille, 'Sonde', 'Sonde')], [true, true, false, true]);
eq(appareil.fields.map(B.fieldAccess), ['protected', 'public', 'private']);
eq([{ private: true }, { protected: true }, {}].map(B.memberAccess), ['private', 'protected', 'public']);
// Protégé : dans les membres de sa classe, et dans ceux des classes qui en dérivent, sur un objet de leur classe.
eq([
  B.reachable(famille, 'Appareil', 'protected', null, 'Sonde'),
  B.reachable(famille, 'Appareil', 'protected', 'Appareil', 'Sonde'),
  B.reachable(famille, 'Appareil', 'protected', 'Sonde', 'Sonde'),
  B.reachable(famille, 'Appareil', 'protected', 'Sonde', 'Fine'),
  B.reachable(famille, 'Appareil', 'protected', 'Sonde', 'Appareil'),
  B.reachable(famille, 'Appareil', 'private', 'Sonde', 'Sonde'),
  B.reachable(famille, 'Appareil', 'public', null, 'Fine'),
], [false, true, true, true, false, false, true], 'les portées');
eq(B.classFields(famille, sonde).map((c) => [c.item, c.field.name, c.owner.name, c.inherited]),
  [['f1', 'gain', 'Sonde', false], ['t2/f1', 'nom', 'Appareil', true], ['t2/f2', 'série', 'Appareil', true], ['t2/f3', 'secret', 'Appareil', true]],
  'les siens, puis ceux de sa base, « t2/f1 »');
eq([B.classField(famille, sonde, 't2/f1')?.field.name, B.classField(famille, sonde, 't3/f1')?.field.name, B.classField(famille, sonde, 'f9')], ['nom', 'gain', null]);
eq(B.fieldPaths(famille, sonde, 'Sonde').map((p) => [p.id, p.inherited]), [['f1', false], ['t2/f1', true], ['t2/f2', true]], 'dans Sonde : pas le privé d\'Appareil');
eq(B.fieldPaths(famille, sonde, null).map((p) => p.id), ['t2/f2'], 'hors des classes : le public');
eq(B.fieldPath(famille, sonde, 't2/f1').map((f) => f.name), ['nom']);
const membresH = {
  Réglable: [{ name: 'régler', role: 'method' }],
  Appareil: [{ name: 'Constructeur', role: 'constructor' }, { name: 'Destructeur', role: 'destructor' },
    { name: 'mesurer', role: 'method', pure: true, protected: true }, { name: 'décrire', role: 'method', virtual: true }],
  Sonde: [{ name: 'mesurer', role: 'method', protected: true }, { name: 'régler', role: 'method' }],
  Fine: [{ name: 'décrire', role: 'method' }],
};
eq(B.findClassMember(famille, membresH, 'Fine', 'mesurer').cls, 'Sonde', 'l\'ancêtre le plus proche');
eq(B.findClassMember(famille, membresH, 'Appareil', 'régler'), null, 'Appareil n\'implémente pas Réglable');
eq(B.classMethods(famille, membresH, 'Fine', null).map((x) => [x.name, x.cls, x.inherited]), [['décrire', 'Fine', false], ['régler', 'Sonde', true]],
  'hors des classes : pas la protégée');
eq(B.classMethods(famille, membresH, 'Fine', 'Fine').map((x) => x.name), ['décrire', 'mesurer', 'régler'], 'dans Fine : la protégée aussi');
eq(B.nearestMember(famille, membresH, 'Fine', 'constructor').cls, 'Appareil');
eq(B.parentMemberOf(famille, membresH, 'Fine', 'décrire', 'method').cls, 'Appareil');
eq(B.parentMemberOf(famille, membresH, 'Sonde', 'Constructeur', 'constructor').cls, 'Appareil');
eq(B.parentMemberOf(famille, membresH, 'Appareil', 'décrire', 'method'), null, 'sans base, rien');
const analyseH = { vis: {
  'Appareil:Constructeur': { interface: { inputs: [{ id: 'v1', name: 'nom', type: 'string' }], outputs: [] } },
  'Appareil:décrire': { interface: { inputs: [], outputs: [{ id: 'v1', name: 'texte', type: 'string' }] } },
} };
const parent = B.classDef({ type: 'parent' }, famille, analyseH, membresH, { cls: 'Fine', member: 'décrire', role: 'method' });
eq([parent.kind, parent.owner, parent.name, pins(parent)], ['parent', 'Appareil', 'Appareil : décrire', [[], ['v1']]], '« Méthode parente »');
eq(B.classDef({ type: 'parent' }, famille, analyseH, membresH, { cls: 'Appareil', member: 'décrire', role: 'method' }), null);
eq(pins(B.classDef({ type: 'new', props: { type: 'Fine' } }, famille, analyseH, membresH)), [['v1'], ['out']], 'le constructeur d\'Appareil');
eq(B.objPropChoices(sonde, null, null, famille).map((c) => c.id), ['t2/f2'], '« Propriétés » hors des classes');
eq(B.objPropChoices(sonde, 'Sonde', null, famille).map((c) => [c.id, c.owner, c.inherited]),
  [['f1', 'Sonde', false], ['t2/f1', 'Appareil', true], ['t2/f2', 'Appareil', true]], '« Propriétés » dans Sonde');
const propH = B.classDef({ type: 'objprop', props: { type: 'Sonde', items: ['t2/f1', '=f1'] } }, famille, analyseH, membresH);
eq([propH.inputs.map((p) => p.id), propH.outputs.map((p) => [p.id, p.name, p.type])], [['o', '=f1'], [['out', 'Sonde', 'Sonde'], ['t2/f1', 'nom', 'string']]]);

// --- La surcharge (0.45) : le nom de fonction d'une méthode, les constructeurs que choisit « Instancier » ou « Méthode
// parente » (props.ctor), le titre d'un nœud « Méthode ».
const membresS = {
  Appareil: [{ name: 'Constructeur', role: 'constructor' }, { name: 'Constructeur (2)', role: 'constructor' },
    { name: 'mesurer', role: 'method', pure: true, protected: true }, { name: 'mesurer (2)', role: 'method', overload: 'mesurer' }],
  Sonde: [{ name: 'Constructeur', role: 'constructor' }],
  Fine: [],
};
eq([B.fnOf(membresS.Appareil[2]), B.fnOf(membresS.Appareil[3]), B.fnOf({ name: 'Créer', role: 'constructor', overload: 'x' }), B.fnOf(null)],
  ['mesurer', 'mesurer', 'Créer', ''], 'le nom de la fonction ; celui d\'un constructeur reste le sien');
eq(B.constructorsOf(famille, membresS, 'Appareil').list.map((m) => m.name), ['Constructeur', 'Constructeur (2)']);
eq(B.constructorsOf(famille, membresS, 'Fine').cls, 'Sonde', 'ceux de l\'ancêtre le plus proche');
eq(B.constructorsOf(famille, membresS, 'Sonde', true).cls, 'Appareil', '« Méthode parente » : ceux d\'un ancêtre');
eq(B.constructorsOf(famille, {}, 'Fine'), null);
const tous = B.constructorsOf(famille, membresS, 'Appareil');
eq([B.chosenConstructor(tous, null).m.name, B.chosenConstructor(tous, 'Constructeur (2)').m.name, B.chosenConstructor(tous, 'Autre'), B.chosenConstructor(null, null)],
  ['Constructeur', 'Constructeur (2)', null, null], 'le premier par défaut ; un choix inconnu, aucun');
eq(B.parentMemberOf(famille, membresS, 'Sonde', 'Constructeur', 'constructor', 'Constructeur (2)').m.name, 'Constructeur (2)');
const analyseS = { vis: {
  'Appareil:Constructeur': { interface: { inputs: [], outputs: [] } },
  'Appareil:Constructeur (2)': { interface: { inputs: [{ id: 'v1', name: 'nom', type: 'string' }], outputs: [] } },
  'Appareil:mesurer (2)': { interface: { inputs: [{ id: 'v1', name: 'brut', type: 'i32' }], outputs: [] } },
} };
eq(pins(B.classDef({ type: 'new', props: { type: 'Appareil' } }, famille, analyseS, membresS)), [[], ['out']], 'le premier constructeur');
eq(pins(B.classDef({ type: 'new', props: { type: 'Appareil', ctor: 'Constructeur (2)' } }, famille, analyseS, membresS)), [['v1'], ['out']], 'le second');
eq(pins(B.classDef({ type: 'new', props: { type: 'Appareil', ctor: 'Absent' } }, famille, analyseS, membresS)), [[], ['out']], 'inconnu : sans entrée');
const choisi = B.classDef({ type: 'parent', props: { ctor: 'Constructeur (2)' } }, famille, analyseS, membresS, { cls: 'Sonde', member: 'Constructeur', role: 'constructor' });
eq([choisi.owner, choisi.member.name, pins(choisi)], ['Appareil', 'Constructeur (2)', [['v1'], []]], '« Méthode parente » dans un constructeur');
eq(B.classDef({ type: 'invoke', props: { type: 'Appareil', method: 'mesurer (2)' } }, famille, analyseS, membresS).name, 'Appareil : mesurer',
  'le titre d\'une surcharge : le nom de sa fonction');

// --- Les opérateurs (0.46) : le nom de leur fonction, le bloc qui les applique, et « Méthode » qui ne les propose pas.
eq(B.fnOf({ name: 'Additionner', role: 'method', op: '+' }), 'opérateur +', 'un opérateur : son symbole, quel que soit son fichier');
eq(B.fnOf({ name: 'Additionner (2)', role: 'method', op: '+', overload: 'x' }), 'opérateur +', 'son symbole l\'emporte');
eq(B.OPERATORS.map((o) => [o.op, o.block, o.glyph]), [['+', 'num.add', '+'], ['-', 'num.sub', '−'], ['*', 'num.mul', '×'], ['/', 'num.div', '÷'],
  ['==', 'cmp.eq', '='], ['<', 'cmp.lt', '<']], 'les six opérateurs, et leurs blocs');
eq([B.operatorOf('==').name, B.operatorOf('%')], ['Égal ?', null]);
const membresO = { Appareil: [...membresS.Appareil, { name: 'Égal', role: 'method', op: '==' }, { name: 'Additionner', role: 'method', op: '+' }],
  Sonde: [{ name: 'Inférieur', role: 'method', op: '<' }] };
eq(B.classMethods(famille, membresO, 'Sonde', null).map((x) => x.name), ['mesurer (2)'], '« Méthode » : ni ses opérateurs, ni ceux de sa base');
eq(B.classMethods(famille, membresO, 'Appareil', 'Appareil').map((x) => x.name), ['mesurer', 'mesurer (2)'], 'ses méthodes, sans ses opérateurs');

// --- Les membres de classe (0.47) : la sorte d'un attribut et d'une méthode, « Propriétés de la classe », une méthode de
// classe sans objet, l'instance unique d'une classe.
eq([{}, { static: true }, { const: true }, { static: true, const: true }].map(B.fieldKind), ['object', 'static', 'const', 'const']);
eq([{}, { static: true }, { const: true }].map(B.methodKind), ['object', 'static', 'const']);
eq([B.isClassField({ static: true }), B.isClassField({ const: true }), B.isClassField({}), B.isClassField(null)], [true, true, false, false]);
const compteur = { id: 't9', kind: 'class', name: 'Compteur', base: 'Appareil', fields: [
  { id: 'f1', name: 'valeur', type: 'i32' },
  { id: 'f2', name: 'total', type: 'i32', static: true, access: 'public' },
  { id: 'f3', name: 'maximum', type: 'i32', const: true, access: 'public' },
  { id: 'f4', name: 'secret', type: 'i32', static: true },
] };
const familleC = [...famille, compteur];
eq(B.objPropChoices(compteur, null, null, familleC).map((c) => c.id), ['t2/f2'], 'sur un objet : ni ses attributs de classe, ni ses privés');
eq(B.objPropChoices(compteur, null, null, familleC, true).map((c) => [c.id, c.read, c.write]), [['f2', true, true], ['f3', true, false]],
  'sur la classe : son attribut de classe public, et sa constante, en lecture');
eq(B.objPropChoices(compteur, 'Compteur', null, familleC, true).map((c) => c.id), ['f2', 'f3', 'f4'], 'dans ses membres, aussi le privé');
const largeC = B.classDef({ type: 'objprop', props: { type: 'Compteur', static: true, items: ['f2', '=f2'] } }, familleC, null, {});
eq([largeC.name, largeC.wide, pins(largeC), largeC.inputs[0].row, largeC.outputs[0].row], ['Propriétés de la classe Compteur', true, [['=f2'], ['f2']], 1, 0],
  'sans objet, la première ligne en tête');
eq(B.fieldPaths(familleC, compteur, 'Compteur').map((p) => p.id), ['f1', 't2/f1', 't2/f2'], '« Assembler » : les attributs de l\'objet seulement');
const membresC = { Compteur: [{ name: 'remettre', role: 'method', static: true }, { name: 'lire', role: 'method', const: true },
  { name: 'interne', role: 'method', static: true, private: true }] };
const analyseC = { vis: { 'Compteur:remettre': { interface: { inputs: [{ id: 'v1', name: 'à', type: 'i32' }], outputs: [] } },
  'Compteur:lire': { interface: { inputs: [], outputs: [{ id: 'v1', name: 'v', type: 'i32' }] } } } };
const deClasse = B.classDef({ type: 'invoke', props: { type: 'Compteur', method: 'remettre' } }, familleC, analyseC, membresC);
eq([deClasse.wide, pins(deClasse)], [true, [['v1'], []]], 'une méthode de classe : ni objet à câbler, ni objet rendu');
eq(pins(B.classDef({ type: 'invoke', props: { type: 'Compteur', method: 'lire' } }, familleC, analyseC, membresC)), [['o'], ['out', 'v1']],
  'une méthode constante : sur un objet');
eq(B.classMethods(familleC, membresC, 'Compteur', null).map((x) => x.name), ['remettre', 'lire'], 'hors de la classe, pas la privée');
eq(B.classMethods(familleC, membresC, 'Compteur', 'Compteur').map((x) => x.name), ['remettre', 'lire', 'interne']);
const journal = { id: 't8', kind: 'class', name: 'Journal', singleton: true, fields: [] };
const membresJ = { Journal: [{ name: 'Constructeur', role: 'constructor' }] };
const analyseJ = { vis: { 'Journal:Constructeur': { interface: { inputs: [], outputs: [] } } } };
const instance = B.classDef({ type: 'new', props: { type: 'Journal' } }, [journal], analyseJ, membresJ);
eq([instance.name, instance.single, instance.member.name, pins(instance)], ['Instance Journal', true, 'Constructeur', [[], ['out']]], 'l\'instance unique');

// --- Une fenêtre (0.48) : la référence de la famille Système ----------------------------------------------------------
eq([T.isReference('window'), T.isSystemBase('window'), T.isUnarrayable('window'), T.isHandle('window'), T.isEditable('window')],
  [true, true, true, true, false], 'une référence, qui ne forme pas de tableau et n\'a rien à saisir');
eq([T.typeLabel('window'), T.formatValue('window', null), T.typeClass('window')], ['fenêtre', 'aucune fenêtre', 't-window ref']);
eq(T.valueHint('window'), 'Rien à saisir : « Trouver une fenêtre » la trouve, « Attendre une fenêtre » attend qu\'elle apparaisse.');
eq(T.BASE_TYPES.at(-4), ['window', 'Fenêtre'], 'vers le bout de la liste des types d\'une variable, avant la caméra, la vidéo et l\'appareil BLE');
eq(T.isLinkBase('window') || T.isWebBase('window'), false);

// --- Une image (0.50) : une valeur sans valeur à saisir, qui ne forme pas de tableau ----------------------------------
eq([T.isReference('image'), T.isImage('image'), T.isUnarrayable('image'), T.isHandle('image'), T.isEditable('image'), T.isConcrete('image')],
  [false, true, true, true, false, true]);
eq([T.typeLabel('image'), T.formatValue('image', null), T.typeClass('image'), T.typeAbbr('image'), T.cppType('image')],
  ['image', 'image vide', 't-image img', 'IMG', 'flrt::Image']);
eq(T.defaultValue('image'), null, 'une image part vide');
eq(T.valueHint('image'), 'Rien à saisir : une image part vide. « Lire une image », « Nouvelle image » ou une capture de l\'écran en produisent une.');
eq(T.splitType('image[]'), { base: 'unknown', rank: 0 }, '« image[] » n\'est pas un type, comme « mat[] »');
eq(T.withBase('image', 'f64[][]'), 'image', 'une image ne forme pas de tableau');
eq(T.splitType('queue<image>'), { base: 'queue', rank: 0, item: 'image' }, 'une file d\'images');
eq([T.typeLabel('queue<image>'), T.cppType('queue<image>')], ['file d\'attente d\'images', 'flrt::Queue<flrt::Image>']);
eq(T.BASE_TYPES.some(([b]) => b === 'image') && T.ITEM_TYPES.some(([b]) => b === 'image'), true, 'parmi les types d\'une variable, et des éléments d\'une file');

// --- Une caméra, une vidéo (0.51) : les références de la famille Vidéo ------------------------------------------------
for (const [b, label, ferme, abbr, cpp] of [['camera', 'caméra', 'caméra fermée', 'CAM', 'flrt::Camera'], ['video', 'vidéo', 'vidéo fermée', 'VID', 'flrt::Video']]) {
  eq([T.isReference(b), T.isVideoBase(b), T.isUnarrayable(b), T.isHandle(b), T.isEditable(b), T.isConcrete(b)], [true, true, true, true, false, true], b);
  eq([T.typeLabel(b), T.formatValue(b, null), T.typeClass(b), T.typeAbbr(b), T.cppType(b)], [label, ferme, `t-${b} ref`, abbr, cpp]);
  eq(T.splitType(b + '[]'), { base: 'unknown', rank: 0 }, `pas de tableau de ${label}s`);
  eq(T.splitType(`queue<${b}>`), { base: 'unknown', rank: 0 }, `pas de file de ${label}s`);
  eq(T.isLinkBase(b) || T.isWebBase(b) || T.isSystemBase(b), false);
}
eq(T.BASE_TYPES.slice(-3, -1), [['camera', 'Caméra'], ['video', 'Vidéo']], 'vers le bout de la liste des types d\'une variable, avant l\'appareil BLE');
eq(T.ITEM_TYPES.some(([b]) => T.isVideoBase(b)), false, 'ni parmi les éléments d\'une file');
eq([T.valueHint('camera'), T.valueHint('video')], ['Rien à saisir : elle part fermée. « Ouvrir une caméra » l\'ouvre.',
  'Rien à saisir : elle part fermée. « Créer une vidéo » en écrit une, « Ouvrir une vidéo » en lit une.']);

// --- Un son (0.52) : une valeur comme l'image ----------------------------------------------------------------------------
eq([T.isReference('sound'), T.isSound('sound'), T.isImage('sound'), T.isUnarrayable('sound'), T.isHandle('sound'), T.isEditable('sound'), T.isConcrete('sound')],
  [false, true, false, true, true, false, true]);
eq([T.typeLabel('sound'), T.formatValue('sound', null), T.typeClass('sound'), T.typeAbbr('sound'), T.cppType('sound')],
  ['son', 'son vide', 't-sound snd', 'SON', 'flrt::Sound']);
eq(T.defaultValue('sound'), null, 'un son part vide');
eq(T.valueHint('sound'), 'Rien à saisir : un son part vide. « Lire un son », « Générer un son » ou « Enregistrer un son » en produisent un.');
eq(T.splitType('sound[]'), { base: 'unknown', rank: 0 }, '« sound[] » n\'est pas un type');
eq(T.withBase('sound', 'f64[]'), 'sound', 'un son ne forme pas de tableau');
eq(T.splitType('queue<sound>'), { base: 'queue', rank: 0, item: 'sound' }, 'une file de sons');
eq([T.typeLabel('queue<sound>'), T.cppType('queue<sound>')], ['file d\'attente de sons', 'flrt::Queue<flrt::Sound>']);
eq(T.BASE_TYPES.findIndex(([b]) => b === 'sound'), T.BASE_TYPES.findIndex(([b]) => b === 'image') + 1, 'juste après l\'image, parmi les types d\'une variable');
eq(T.ITEM_TYPES.at(-1), ['sound', 'Son'], 'et au bout des éléments d\'une file');

// --- Un dictionnaire (0.56) : des clés, chaînes ou entières, vers des valeurs d'un type ; ses entrées, une par ligne -------
T.setNamedTypes(() => [{ kind: 'cluster', name: 'Mesure', fields: [] }, { kind: 'class', name: 'Capteur', fields: [] }]);
eq(T.splitType('dict<string,f64>'), { base: 'dict', rank: 0, key: 'string', item: 'f64' });
eq(T.splitType('dict<u8,Mesure[]>'), { base: 'dict', rank: 0, key: 'u8', item: 'Mesure[]' }, 'des tableaux de clusters pour valeurs');
for (const faux of ['dict<string,f64>[]', 'dict<f64,f64>', 'dict<string,dict<string,f64>>', 'dict<string,queue<f64>>', 'dict<string,Capteur>', 'dict<string>', 'dict'])
  eq(T.splitType(faux), { base: 'unknown', rank: 0 }, faux);
eq([T.isConcrete('dict<string,f64>'), T.isConcrete('dict<key,any>'), T.isConcrete('dict<string,any>'), T.isUnarrayable('dict'), T.isDict('dict<i32,bool>')],
  [true, false, false, true, true]);
eq([T.typeLabel('dict<string,f64>'), T.typeLabel('dict<key,any>'), T.typeClass('dict<i32,string>'), T.typeAbbr('dict<i32,string>')],
  ['dictionnaire chaîne → flottant (DBL)', 'dictionnaire clé → quelconque', 't-dict dic', '{ }']);
eq([T.cppType('dict<string,f64[]>'), T.cppType('dict<i64,Mesure>', { Mesure: 'Mesure_' })],
  ['std::map<std::string, std::vector<double>>', 'std::map<int64_t, flt::Mesure_>']);
eq([T.isWritableDict('dict<string,f64>'), T.isWritableDict('dict<i32,bool>'), T.isWritableDict('dict<string,f64[]>'), T.isWritableDict('dict<string,c64>'),
  T.isWritableDict('dict<string,Mesure>')], [true, true, false, false, false], 'des entrées à saisir : des nombres, des booléens, des chaînes');
eq([T.isHandle('dict<string,f64>'), T.isHandle('dict<string,Mesure>'), T.isEditable('dict<string,f64>'), T.isMultiline('dict<string,f64>')], [false, true, true, true]);
eq([T.defaultValue('dict<string,f64>'), T.defaultValue('dict<string,f64[]>')], [{}, null]);
const lu = T.parseValue('dict<string,f64>', 'U_alim = 5\n\n "a=b" = 0,5\n__proto__ = 3');
eq(lu, { ok: true, value: Object.fromEntries([['U_alim', 5], ['a=b', 0.5], ['__proto__', 3]]) }, 'une clé entre guillemets, la virgule décimale, « __proto__ »');
eq(Object.keys(lu.value), ['U_alim', 'a=b', '__proto__'], '« __proto__ » est une entrée');
eq(T.valueText('dict<string,f64>', lu.value), 'U_alim = 5\n__proto__ = 3\n"a=b" = 0.5', 'dans l\'ordre des clés (celui des caractères), la clé qui contient « = » entre guillemets');
eq(T.formatValue('dict<string,f64>', lu.value), '{U_alim = 5; __proto__ = 3; a=b = 0.5}', 'le diagramme, dans le même ordre');
eq(T.formatValue('dict<i64,string>', { 9000000000: 'g', '-3': 'm', 5: 'c' }), '{-3 = "m"; 5 = "c"; 9000000000 = "g"}', 'des clés entières, dans leur ordre');
eq(T.formatValue('dict<string,f64>', {}), '{ }', 'vide');
eq(T.parseValue('dict<u8,string>', '0x10 = " deux "\n1 = un'), { ok: true, value: { 16: ' deux ', 1: 'un' } }, 'une clé en hexadécimal, une valeur entre guillemets');
eq(T.valueText('dict<u8,string>', { 16: ' deux ', 1: 'un' }, 'hex'), '0x01 = un\n0x10 = " deux "');
for (const faux of ['300 = x', 'a = 1\na = 2', 'sans égal', '"ouvert = 1', '1 = 1\n01 = 2'])
  eq(T.parseValue(faux.startsWith('a') || faux.startsWith('sans') || faux.startsWith('"') ? 'dict<string,f64>' : faux.startsWith('300') ? 'dict<u8,string>' : 'dict<i32,f64>', faux),
    { ok: false }, faux);
eq(T.parseValue('dict<string,bool>', 'marche = oui\narrêt = F'), { ok: true, value: { marche: true, 'arrêt': false } });
eq(T.convertValue({ 1: 2.7, x: 1, '01': 3 }, 'dict<i32,i32>'), { 1: 3 }, 'les clés qui conviennent, la première de chaque entier, les valeurs converties');
eq(T.convertValue(5, 'dict<string,f64>'), {}, 'ce qui n\'est pas un dictionnaire part vide');
eq([T.withBase('dict', 'f64[]'), T.withBase('dict', 'queue<i32>'), T.withBase('queue', 'dict<string,f64>'), T.withBase('dict', 'Capteur')],
  ['dict<string,f64[]>', 'dict<string,i32>', 'queue<f64>', 'dict<string,f64>']);
eq([T.namedOf('dict<string,Mesure[]>'), T.namedOf('dict<string,f64>')], ['Mesure', null]);
eq(T.BASE_TYPES.findIndex(([b]) => b === 'dict') + 1, T.BASE_TYPES.findIndex(([b]) => b === 'image'), 'juste avant l\'image, parmi les types d\'une variable');
eq([T.KEY_TYPES[0], T.KEY_TYPES.length, T.DICT_CONSTANT_VALUES.some(([b]) => b === 'c64' || b === 'mat')], [['string', 'Chaîne'], 9, false]);

// La spécialisation (0.57) : les types d'un cadre, saisis, rangés et nommés ; un cadre neuf prend une sorte de type libre ;
// les appels qui gardent un cadre.
T.setNamedTypes(() => [{ kind: 'cluster', name: 'Mesure', fields: [] }, { kind: 'enum', name: 'Mode', values: [] }, { kind: 'class', name: 'Banc', fields: [] }]);
eq(S.parseSpecializeTypes('Entier, flottant ; u8, Mesure[], défaut, ENTIER'), { ok: true, values: ['int', 'float', 'u8', 'Mesure[]'], fallback: true },
  'les sortes de type en toutes lettres, les types précis, « défaut », chacun une fois');
eq(S.parseSpecializeTypes('nombre reel, string, Mode, dict<string,f64>'), { ok: true, values: ['number', 'string', 'Mode', 'dict<string,f64>'], fallback: false },
  'sans accent ; « string » est la sorte « chaîne »');
for (const faux of ['f65', 'Banc', 'Machin', 'queue<f64>', 'num']) eq(S.parseSpecializeTypes('int, ' + faux).ok, false, faux);
eq(S.orderSpecializeTypes(['u8', 'float', 'Mesure', 'int', 'u8']), ['int', 'float', 'u8', 'Mesure'], 'les sortes de type d\'abord, chaque type une fois');
const spe = { id: 'n1', type: 'specialize', props: {}, frames: [{ values: ['int', 'u8'], nodes: [], wires: [] }, { default: true, nodes: [], wires: [] }, { values: [], nodes: [], wires: [] }] };
eq([0, 1, 2].map((k) => S.frameLabel(spe, k)), ['entier, u8', 'défaut', 'sans type']);
eq([S.specializeText(spe.frames[0]), S.freeSpecializeKind(spe)], ['entier, u8', 'float']);
const instances = { instances: [{ type: 'i32', frames: { n1: 0 } }, { type: 'u8', frames: { n1: 0 } }, { type: 'bool', frames: { n1: 1 } }] };
eq([S.frameUsers(spe, 0, instances), S.frameUsers(spe, 2, instances), S.frameUsers(spe, 0, { instances: [] })], [['i32', 'u8'], [], null],
  'les types qui gardent le cadre ; aucun ; un VI sans appel n\'en dit rien');

T.setNamedTypes(() => []);
eq(T.isEnum('État'), false, 'un autre projet, d\'autres énumérations');

// --- Un appareil BLE (0.58) : la référence de la connexion GATT, dans la famille Bluetooth ---------------------------------
eq([T.isReference('ble'), T.isBluetoothBase('ble'), T.isUnarrayable('ble'), T.isHandle('ble'), T.isEditable('ble'), T.isConcrete('ble')],
  [true, true, true, true, false, true], 'une référence, qui ne forme pas de tableau et n\'a rien à saisir');
eq([T.typeLabel('ble'), T.formatValue('ble', null), T.typeClass('ble'), T.typeAbbr('ble'), T.cppType('ble')],
  ['appareil BLE', 'appareil non connecté', 't-ble ref', 'BLE', 'flrt::BleDevice']);
for (const faux of ['ble[]', 'queue<ble>', 'notifier<ble>', 'dict<string,ble>']) eq(T.splitType(faux), { base: 'unknown', rank: 0 }, faux);
eq(T.withBase('ble', 'f64[]'), 'ble', 'un appareil ne forme pas de tableau');
eq([T.isLinkBase('ble'), T.isWebBase('ble'), T.isSystemBase('ble'), T.isVideoBase('ble'), T.isBluetoothBase('camera')], [false, false, false, false, false]);
eq(T.BASE_TYPES.at(-1), ['ble', 'Appareil BLE'], 'au bout de la liste des types d\'une variable');
eq(T.ITEM_TYPES.some(([b]) => T.isBluetoothBase(b)), false, 'ni parmi les éléments d\'une file');
eq([T.valueHint('ble'), T.defaultValue('ble')], ['Rien à saisir : il part non connecté. « Connecter un appareil BLE » le connecte.', null]);
console.log(`types : ${checks} contrôles, entiers, énumérations, conditions, constantes, classes, héritage, surcharge, opérateurs, membres de classe, fenêtres, images, caméra et vidéo, sons, dictionnaires, spécialisation, appareil BLE`);
