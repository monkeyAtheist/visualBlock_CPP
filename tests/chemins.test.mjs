// Les entrées qui attendent un chemin du disque, vues de l'éditeur, sans navigateur, sous Node (web/js/paths.js) : ce
// qu'attend la valeur qui nourrit plusieurs entrées — la même règle que le cœur (mergePathKinds, blocks.cpp) —, la
// valeur suivie d'une constante ou d'une variable jusqu'aux entrées (un bloc, un tunnel, un sous-VI), les sortes de
// fichiers et ce que la boîte dit de l'entrée pour qui l'on choisit ; et ce que le navigateur de fichiers fait d'un chemin
// de Windows (web/js/filebrowser.js), que les essais joués sous Linux ne rencontrent pas autrement.
//
//     node tests/chemins.test.mjs     (lancé par tests/test_chemins.py)
import assert from 'node:assert/strict';

const P = await import('../web/js/paths.js');

let checks = 0;
const eq = (a, b, what) => {
  checks++;
  assert.deepEqual(a, b, what);
};

// --- Deux entrées pour une valeur : le chemin qui convient à l'une et à l'autre ---------------------------------------
const KINDS = ['', 'open', 'save', 'folder', 'any'];
const TABLE = {
  '': ['', 'open', 'save', 'folder', 'any'],
  open: ['open', 'open', 'save', 'any', 'any'],
  save: ['save', 'save', 'save', 'any', 'any'],
  folder: ['folder', 'any', 'any', 'folder', 'any'],
  any: ['any', 'any', 'any', 'any', 'any'],
};
for (const a of KINDS) {
  eq(KINDS.map((b) => P.mergeKinds(a, b)), TABLE[a], `« ${a} » avec chacune`);
  for (const b of KINDS) eq(P.mergeKinds(a, b), P.mergeKinds(b, a), 'dans un ordre ou dans l\'autre');
}
eq(P.PATH_KINDS, ['open', 'save', 'folder', 'any']);

// --- Un diagramme, réduit à ce que paths.js demande au document d'un VI ----------------------------------------------
function docOf(root, variables = []) {
  const nodes = new Map();
  const walk = (diagram, owner) => {
    for (const n of diagram.nodes) {
      nodes.set(n.id, { node: n, diagram, owner });
      for (const f of n.frames || []) walk(f, n);
    }
  };
  walk(root, null);
  return {
    node: (id) => nodes.get(id)?.node || null,
    entry: (id) => nodes.get(id) || null,
    variable: (id) => variables.find((v) => v.id === id) || null,
    accesses: (id) => [...nodes.values()].map((e) => e.node).filter((n) => n.type === 'var' && n.props.var === id),
  };
}
const TEXTE = 'Fichiers texte|*.txt;*.csv';
const IMAGES = ['Image PNG|*.png', 'Image BMP|*.bmp'];
const blocks = new Map([
  ['file.read', { id: 'file.read', name: 'Lire un fichier texte', inputs: [{ id: 'p', name: 'chemin', type: 'string', path: 'open', files: TEXTE }], outputs: [{ id: 'out', name: 'texte', type: 'string' }] }],
  ['file.write', {
    id: 'file.write', name: 'Écrire un fichier texte',
    inputs: [{ id: 'p', name: 'chemin', type: 'string', path: 'save', files: TEXTE }, { id: 'text', name: 'texte', type: 'string' }], outputs: [],
  }],
  ['image.write', { id: 'image.write', name: 'Écrire une image', inputs: [{ id: 'path', name: 'chemin', type: 'string', path: 'save', files: IMAGES }], outputs: [] }],
  ['file.list', { id: 'file.list', name: 'Lister un dossier', inputs: [{ id: 'p', name: 'dossier', type: 'string', path: 'folder' }], outputs: [] }],
  ['str.upper', { id: 'str.upper', name: 'Majuscules', inputs: [{ id: 's', name: 'texte', type: 'string' }], outputs: [{ id: 'out', name: 'texte', type: 'string' }] }],
  ['faux', { id: 'faux', name: 'Mal déclaré', inputs: [{ id: 'n', name: 'nombre', type: 'f64', path: 'open' }, { id: 's', name: 'chemin', type: 'string', path: 'ailleurs' }], outputs: [] }],
]);
const ctx = {
  blocks: { byId: blocks },
  analysis: { vis: { Sous: { interface: { inputs: [{ id: 'v1', name: 'fichier', type: 'string', path: 'open', files: ['Fichiers INI|*.ini'] }, { id: 'v2', name: 'titre', type: 'string' }] } } } },
};
const node = (id, type, props = {}) => ({ id, type, props });
const wire = (from, to) => ({ from, to });
const loop = (id, type, tunnels, nodes, wires) => ({ id, type, props: {}, tunnels, frames: [{ nodes, wires }] });

const doc = docOf({
  nodes: [
    node('c1', 'const.string'), node('b1', 'file.read'),
    node('c2', 'const.string'), node('b2', 'file.write'), node('b3', 'file.read'), node('b4', 'image.write'),
    node('c3', 'const.string'), node('b5', 'file.list'), node('b6', 'file.read'),
    node('c4', 'const.string'), node('up', 'str.upper'), node('b7', 'file.read'),
    node('c5', 'const.string'), node('s1', 'subvi', { vi: 'Sous' }), node('c6', 'const.string'), node('c7', 'const.string'), node('s2', 'subvi', { vi: 'Inconnu' }),
    node('c8', 'const.string'), node('c9', 'const.string'), node('c10', 'const.string'),
    loop('w1', 'while', [{ id: 't1', kind: 'in', y: 20 }, { id: 't2', kind: 'in', mode: 'index', y: 40 }, { id: 't3', kind: 'out', y: 60 }, { id: 't4', kind: 'in', y: 80 }],
      [node('b8', 'file.list'), node('b9', 'file.read'), node('c11', 'const.string'),
        loop('f1', 'for', [{ id: 't1', kind: 'in', y: 20 }], [node('b10', 'file.write')], [wire(['f1', 't1'], ['b10', 'p'])])],
      [wire(['w1', 't1'], ['b8', 'p']), wire(['w1', 't2'], ['b9', 'p']), wire(['c11', 'out'], ['w1', 't3']), wire(['w1', 't4'], ['f1', 't1'])]),
    node('r1', 'var', { var: 'v1', access: 'read' }), node('r2', 'var', { var: 'v1', access: 'read' }), node('r3', 'var', { var: 'v1', access: 'write' }),
    node('b11', 'file.read'), node('b12', 'file.list'), node('r4', 'var', { var: 'v2', access: 'read' }), node('c12', 'const.string'), node('b13', 'faux'),
    node('r5', 'var', { var: 'g1', access: 'read' }), node('b14', 'file.read'),
  ],
  wires: [
    wire(['c1', 'out'], ['b1', 'p']),
    wire(['c2', 'out'], ['b2', 'p']), wire(['c2', 'out'], ['b3', 'p']), wire(['c2', 'out'], ['b4', 'path']),
    wire(['c3', 'out'], ['b5', 'p']), wire(['c3', 'out'], ['b6', 'p']),
    wire(['c4', 'out'], ['up', 's']), wire(['up', 'out'], ['b7', 'p']),
    wire(['c5', 'out'], ['s1', 'v1']), wire(['c6', 'out'], ['s1', 'v2']), wire(['c7', 'out'], ['s2', 'v1']),
    wire(['c8', 'out'], ['w1', 't1']), wire(['c9', 'out'], ['w1', 't2']), wire(['c10', 'out'], ['w1', 't4']),
    wire(['r1', 'out'], ['b11', 'p']), wire(['r2', 'out'], ['b12', 'p']), wire(['r4', 'out'], ['b2', 'text']),
    wire(['c12', 'out'], ['b13', 'n']), wire(['c12', 'out'], ['b13', 's']), wire(['r5', 'out'], ['b14', 'p']),
  ],
}, [{ id: 'v1', name: 'chemin', type: 'string' }, { id: 'v2', name: 'texte', type: 'string' }]);

const of = (id) => P.sourcePath(doc, ctx, doc.node(id));
const lire = { pin: 'chemin', block: 'Lire un fichier texte' };
const ecrire = { pin: 'chemin', block: 'Écrire un fichier texte' };

// Une entrée : ce qu'elle déclare, ses sortes de fichiers en liste, et pour qui l'on choisit.
eq(of('c1'), { kind: 'open', files: [TEXTE], where: [lire] });
eq(P.pathAt(doc, ctx, 'b1', 'p'), { kind: 'open', files: [TEXTE], where: [lire] });
eq(P.pathAt(doc, ctx, 'b2', 'text'), null, 'une entrée qui n\'attend pas de chemin');
eq(P.pathAt(doc, ctx, 'b1', 'absente'), null);
eq(P.pathAt(doc, ctx, 'absent', 'p'), null);
// Trois entrées : un fichier à écrire ; les sortes de fichiers s'ajoutent sans doublon, dans l'ordre des rencontres.
eq(of('c2'), { kind: 'save', files: [TEXTE, ...IMAGES], where: [ecrire, lire, { pin: 'chemin', block: 'Écrire une image' }] });
// Un dossier et un fichier : l'un ou l'autre.
eq(of('c3'), { kind: 'any', files: [TEXTE], where: [{ pin: 'dossier', block: 'Lister un dossier' }, lire] });
// Ce qu'un bloc a transformé n'est plus la valeur.
eq(of('c4'), null);
// L'entrée d'un sous-VI : ce que le cœur y a trouvé ; rien pour une entrée qui n'attend pas de chemin, ni pour un VI inconnu.
eq(of('c5'), { kind: 'open', files: ['Fichiers INI|*.ini'], where: [{ pin: 'fichier', block: 'Sous' }] });
eq(of('c6'), null);
eq(of('c7'), null);
// Un tunnel d'entrée : ce qu'attendent, dans le cadre, les broches qu'il alimente — d'une structure à l'autre.
eq(of('c8'), { kind: 'folder', files: [], where: [{ pin: 'dossier', block: 'Lister un dossier' }] });
eq(of('c9'), null, 'un tunnel qui indexe : la valeur est un tableau, ses éléments vont à l\'entrée');
eq(of('c10'), { kind: 'save', files: [TEXTE], where: [ecrire] });
eq(of('c11'), null, 'vers un tunnel de sortie : rien n\'est attendu');
// Une entrée mal déclarée : ni un nombre, ni une sorte de chemin inconnue.
eq(of('c12'), null);
// Une variable : toutes ses lectures, pas ses écritures ; une lecture, ce qu'elle seule nourrit.
eq(P.variablePath(doc, ctx, 'v1'), { kind: 'any', files: [TEXTE], where: [lire, { pin: 'dossier', block: 'Lister un dossier' }] });
eq(of('r1'), { kind: 'open', files: [TEXTE], where: [lire] });
eq(of('r3'), null);
eq(P.variablePath(doc, ctx, 'v2'), null);
eq(P.variablePath(doc, ctx, 'g1'), null, 'une globale n\'est pas une variable du VI');
eq(of('r5'), { kind: 'open', files: [TEXTE], where: [lire] }, 'mais sa lecture nourrit bien un chemin : au dessin de s\'en abstenir');

// --- Les sortes de fichiers, et ce que la boîte dit -------------------------------------------------------------------
const { kindsOf } = await import('../web/js/files.js');
const sortes = (texte) => kindsOf(texte).map((k) => `${k.name}|${k.patterns.join(';')}`);
eq(sortes('Images|*.png;*.jpg'), ['Images|*.png;*.jpg']);
eq(sortes(' Sons WAV | *.wav ; '), ['Sons WAV|*.wav']);
eq(sortes('Mesures|*.csv;*.txt|Images|*.png'), ['Mesures|*.csv;*.txt', 'Images|*.png'], 'plusieurs sortes dans un seul texte');
eq(sortes('*.csv; *.txt'), ['*.csv;*.txt|*.csv;*.txt'], 'sans nom, une sorte porte celui de ses motifs');
eq(sortes('|*.x'), ['*.x|*.x']);
for (const vide of ['', 'Vide|', 'Vide| ; ', ' ; ', undefined, null]) eq(sortes(vide), []);
eq(sortes('Vide||Images|*.png'), ['Images|*.png']);
eq(P.wishText(null), '');
eq(P.wishText(of('c1')), 'pour l\'entrée « chemin » de « Lire un fichier texte »');
eq(P.wishText(of('c3')), 'pour les entrées « dossier » de « Lister un dossier » et « chemin » de « Lire un fichier texte »');
eq(P.wishText(of('c2')), 'pour 3 entrées, dont « chemin » de « Écrire un fichier texte »');
eq(P.wishSentence(of('c1')), 'Un fichier existant, pour l\'entrée « chemin » de « Lire un fichier texte ».');
eq(P.wishSentence(of('c2')), 'Un fichier à écrire, pour 3 entrées, dont « chemin » de « Écrire un fichier texte ».');
eq(P.wishSentence(of('c8')), 'Un dossier, pour l\'entrée « dossier » de « Lister un dossier ».');
eq(P.wishSentence(of('c3')), 'Un fichier ou un dossier, pour les entrées « dossier » de « Lister un dossier » et « chemin » de « Lire un fichier texte ».');
eq(P.wishSentence(null), '');

// --- Les chemins de la machine, tels que le navigateur de fichiers les découpe (web/js/filebrowser.js) -----------------
// Le séparateur est celui de la machine dont on parcourt le disque : celle de l'utilisateur est sous Windows, les essais
// tournent sous Linux. Ce qui suit est ce que la boîte fait d'un chemin de Windows.
const F = await import('../web/js/filebrowser.js');
const W = '\\';

eq(F.crumbsOf('C:\\Users\\jerry\\Mes mesures', W), [
  { name: 'C:', path: 'C:\\' }, { name: 'Users', path: 'C:\\Users' }, { name: 'jerry', path: 'C:\\Users\\jerry' }, { name: 'Mes mesures', path: 'C:\\Users\\jerry\\Mes mesures' },
]);
eq(F.crumbsOf('C:\\', W), [{ name: 'C:', path: 'C:\\' }], 'la racine d\'un lecteur');
eq(F.crumbsOf('D:', W), [{ name: 'D:', path: 'D:\\' }]);
eq(F.crumbsOf('\\\\nas\\labo\\2026', W), [{ name: '\\\\nas\\labo', path: '\\\\nas\\labo' }, { name: '2026', path: '\\\\nas\\labo\\2026' }], 'un partage du réseau tient lieu de lecteur');
eq(F.crumbsOf('/home/moi', '/'), [{ name: '/', path: '/' }, { name: 'home', path: '/home' }, { name: 'moi', path: '/home/moi' }]);
eq(F.crumbsOf('/', '/'), [{ name: '/', path: '/' }]);

eq([F.joinPath('C:\\', 'a', W), F.joinPath('C:\\a', 'b c', W), F.joinPath('\\\\nas\\labo', 'x', W), F.joinPath('/', 'a', '/'), F.joinPath('/a', 'b', '/')],
  ['C:\\a', 'C:\\a\\b c', '\\\\nas\\labo\\x', '/a', '/a/b']);
eq(['C:\\x', 'c:/x', '\\\\nas\\labo', 'x\\y', 'C:x', '/x', 'x', ''].map((p) => F.isAbsolute(p, W)), [true, true, true, false, false, false, false, false]);
eq(['/x', 'x/y', 'C:\\x', ''].map((p) => F.isAbsolute(p, '/')), [true, false, false, false]);
eq(['C:\\a\\b.txt', 'C:\\a\\', 'C:\\', '/a/b', 'b'].map((p) => F.baseName(p)), ['b.txt', 'a', 'C:', 'b', 'b']);

// Un chemin tapé ou collé : les guillemets de « Copier en tant que chemin » tombent, un lecteur seul est sa racine.
eq(['"C:\\Mes mesures\\essai.csv"', '  D:  ', 'd:', 'D:\\', 'D:x', '"D:"', ''].map((p) => F.typedPath(p, W)), ['C:\\Mes mesures\\essai.csv', 'D:\\', 'd:\\', 'D:\\', 'D:x', 'D:\\', '']);
eq(['"/home/moi"', ' /tmp ', 'D:'].map((p) => F.typedPath(p, '/')), ['/home/moi', '/tmp', 'D:']);

// Le dossier qui contient un chemin : la racine d'un lecteur garde sa barre, un partage n'a pas de dossier au-dessus.
eq(['C:\\mesures\\essai.csv', 'C:\\essai.csv', 'C:/mesures/essai.csv', '\\\\nas\\labo\\essai.csv', '\\\\nas\\labo', 'essai.csv', 'C:\\mesures\\', 'C:\\'].map((p) => F.parentOf(p, W)),
  ['C:\\mesures', 'C:\\', 'C:/mesures', '\\\\nas\\labo', '', '', '', '']);
eq(['/home/moi/a.txt', '/a.txt', 'a.txt', '/home/', '/'].map((p) => F.parentOf(p, '/')), ['/home/moi', '/', '', '', '']);

// Un chemin vu depuis le dossier du projet : sous Windows la casse ne compte pas, et « Projet2 » n'est pas dans « Projet ».
const proj = 'C:\\ws\\Projet';
eq([
  F.relativeTo('C:\\ws\\Projet\\data\\m.csv', proj, W), F.relativeTo('c:\\WS\\projet\\Data\\m.csv', proj, W), F.relativeTo(proj, proj, W),
  F.relativeTo('C:\\ws\\Projet2\\m.csv', proj, W), F.relativeTo('D:\\ws\\Projet\\m.csv', proj, W), F.relativeTo('C:\\m.csv', 'C:\\', W),
], ['data\\m.csv', 'Data\\m.csv', '.', null, null, 'm.csv']);
eq([F.relativeTo('/ws/P/a/b.txt', '/ws/P', '/'), F.relativeTo('/ws/p/a.txt', '/ws/P', '/'), F.relativeTo('/ws/P', '/ws/P', '/'), F.relativeTo('/a.txt', '/', '/')],
  ['a/b.txt', null, '.', 'a.txt']);

eq([0, 1, 1023, 1024, 1536, 18234, 2340112].map((n) => F.sizeText(n)), ['0 octets', '1 octet', '1023 octets', '1\u00a0Ko', '1,5\u00a0Ko', '18\u00a0Ko', '2,2\u00a0Mo']);

// D'où partir pour une valeur déjà écrite, sur un disque de Windows dont on connaît ces dossiers et ces fichiers.
const dirs = ['C:\\', 'C:\\ws', 'C:\\ws\\Projet', 'C:\\ws\\Projet\\data', 'C:\\ws\\Projet\\sorties', '\\\\nas\\labo'];
const files = ['C:\\ws\\Projet\\data\\m.csv', 'C:\\notes.txt', '\\\\nas\\labo\\plan.txt'];
const asked = [];
const disk = {
  list: async (path, opts) => {
    asked.push([path, opts]);
    if (path.startsWith('E:')) throw new Error('lecteur débranché');
    if (dirs.includes(path)) return { ok: true, path };
    if (files.includes(path)) return { ok: true, path: F.parentOf(path, W), file: F.baseName(path) };
    return { ok: false, error: 'Dossier introuvable : ' + path };
  },
};
const from = (value, base = proj) => F.startOf(disk, value, base, W);
eq(await from('C:\\notes.txt'), { start: 'C:\\notes.txt' }, 'un fichier qui existe : lui, la boîte ouvrira son dossier');
eq(asked, [['C:\\notes.txt', { marks: false, hidden: true }]], 'un seul appel, fichiers cachés compris');
eq(await from('  data\\m.csv '), { start: 'C:\\ws\\Projet\\data\\m.csv' }, 'un chemin relatif se lit depuis le dossier du projet');
eq(await from('data'), { start: 'C:\\ws\\Projet\\data' }, 'un dossier');
eq(await from('sorties\\journal.txt'), { start: 'C:\\ws\\Projet\\sorties', name: 'journal.txt' }, 'un fichier à écrire : son dossier, son nom');
eq(await from('C:\\journal.txt'), { start: 'C:\\', name: 'journal.txt' });
eq(await from('\\\\nas\\labo\\neuf.txt'), { start: '\\\\nas\\labo', name: 'neuf.txt' });
eq(await from('journal.txt'), { start: 'C:\\ws\\Projet', name: 'journal.txt' });
eq(await from('absent\\journal.txt'), {}, 'ni le fichier ni son dossier');
eq(await from('C:\\notes.txt\\dedans.txt'), {}, 'ce qui le contiendrait est un fichier');
eq(await from('journal.txt', ''), {}, 'un chemin relatif, sans dossier d\'où le lire');
eq(await from('E:\\mesures\\essai.csv'), {}, 'le disque ne répond pas : la boîte partira d\'ailleurs');
eq([await from(''), await from('   '), await from(null), await from('deux\nlignes')], [{}, {}, {}, {}]);

console.log(`chemins : ${checks} contrôles, réunion, constantes, tunnels, sous-VI, variables, sortes de fichiers, chemins de Windows`);
