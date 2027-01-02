// L'éditeur de code de la 0.31, ses parties sans DOM, sous Node : le découpage du C++ (web/js/cpp.js),
// l'expansion des macros (web/js/preproc.js), comparée à celle de g++ -E quand il est là, et les contrôles
// des macros et du code (web/js/macrocheck.js) ; les langages d'une vue web — sa feuille de style, son script, sa
// page — (web/js/weblang.js) ; ce que l'onglet « IHM » calcule sans la page : le programme simulé de l'aperçu
// (web/js/simulation.js), la page d'une vue reprise à la main (web/js/viewpage.js), la géométrie d'un dessin —
// aligner, répartir, donner la même taille, l'ordre de lecture, les lignes des menus — (web/js/viewgeom.js) ; l'échelle
// d'un élément gradué — ses bornes, ses graduations, ses zones de couleur, l'arc d'un cadran — et l'apparence réglée d'un
// élément — sa police, l'encre qui se lit sur son fond, les classes et les variables qu'elle pose — (web/js/scale.js) ;
// ce que l'éditeur retient d'une face-avant : l'ID d'un élément, les onglets d'un décor (web/js/doc.js) ; les chiffres
// d'un afficheur 7 segments, l'heure et les aiguilles d'une horloge (web/js/shapes.js) ; les lignes et les colonnes d'un
// tableur, ce qu'il copie et ce qu'il colle (web/js/table.js) ; les branches d'un arbre (web/js/tree.js) ; ce qu'on fait
// choisir sur le disque et ce qu'on voit d'un dossier (web/js/files.js) ; la valeur d'un fil, telle qu'un programme débogué
// la donne (web/js/debugvalue.js) ; l'IHM d'un projet textuel : ce que porte un élément, les fonctions que l'IHM appelle, une
// constante de ui.h qui change de nom (web/js/codeui.js).
//
//     node tests/editeur.test.mjs     (lancé par tests/test_editeur.py)
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const { tokenize, significant, classify, coloredLines, bracketPairs } = await import('../web/js/cpp.js');
const { compileDefs, expand, ppTokens, stringify } = await import('../web/js/preproc.js');
const { problems, closest } = await import('../web/js/macrocheck.js');

// --- Découpage --------------------------------------------------------------------------------------

const samples = [
  '#include <cmath>\n#define X 1\nint a = u8"é"s + L\'c\' + 1\'000.5e-3f; // fin\n',
  'R"x(a)"b)x" uR"(z)" r /* ouvert',
  'a->b::c<<=d>>=e<=>f...g',
  'x = "non fermé\ny = \'z',
  '#  if defined(A) && B > 0x1F\n#endif',
  '@ $ `',
  'p\\\nq',
];
for (const text of samples) {
  const toks = tokenize(text);
  assert.equal(toks.map((t) => t.text).join(''), text, 'le découpage couvre tout le texte');
  toks.forEach((t, k) => assert.equal(t.start, k ? toks[k - 1].end : 0));
}
const types = (text, o) => significant(tokenize(text, o)).map((t) => `${t.type}:${t.text}`);
assert.deepEqual(types('#define X(a) #a ## b'), ['directive:#define', 'ident:X', 'punct:(', 'ident:a', 'punct:)', 'hash:#', 'ident:a', 'hashhash:##', 'ident:b']);
assert.deepEqual(types('#a ## b', { directives: false }), ['hash:#', 'ident:a', 'hashhash:##', 'ident:b']);
assert.deepEqual(types('1\'000 0x1F.p-3 .5 2e+10 10ms'), ['number:1\'000', 'number:0x1F.p-3', 'number:.5', 'number:2e+10', 'number:10ms']);
assert.deepEqual(types('R"d(x)"y)d" u8"a" L\'b\''), ['string:R"d(x)"y)d"', 'string:u8"a"', 'char:L\'b\'']);
assert.deepEqual(types('#include <vector>'), ['directive:#include', 'string:<vector>']);
assert.equal(tokenize('"abc').find((t) => t.type === 'string').open, true);
assert.equal(tokenize('/* x').find((t) => t.type === 'comment').open, true);
assert.equal(tokenize('"a\\"b"').find((t) => t.type === 'string').text, '"a\\"b"');
// « \ » au bout d'une ligne prolonge une chaîne, et un commentaire, sur la suivante.
assert.deepEqual(['f("a\\\nb");', 'f("a\\\r\nb");', '// a \\\nb\nc', '// a\nb', '"a\nb"', '"a\\\\\nb"'].map((t) => tokenize(t).filter((x) => x.type !== 'space' && x.type !== 'punct').map((x) => x.text)),
  [['f', '"a\\\nb"'], ['f', '"a\\\r\nb"'], ['// a \\\nb', 'c'], ['// a', 'b'], ['"a', 'b', '"'], ['"a\\\\', 'b', '"']]);

const cls = (text, ctx) => {
  const toks = tokenize(text);
  const c = classify(toks, ctx);
  return Object.fromEntries(toks.map((t, k) => [t.text, c[k]]).filter(([, v]) => v));
};
assert.deepEqual(cls('return x + y.x + std::sqrt(NB) + FL_DEBUG', { params: new Set(['x']), macros: new Set(['NB']) }),
  { return: 'tk-keyword', x: 'tk-param', std: 'tk-ns', sqrt: 'tk-std', NB: 'tk-macro', FL_DEBUG: 'tk-macro' });
assert.deepEqual(cls('double tension = vi_Mesure(1);', { pins: new Set(['tension']), vi: true }),
  { double: 'tk-type', tension: 'tk-pin', vi_Mesure: 'tk-vi', 1: 'tk-number' });
assert.deepEqual(coloredLines('a /* x\ny */ b').map((l) => l.map((p) => p.text).join('|')), ['a| |/* x', 'y */| |b']);

const sig = significant(tokenize('f((a)[b] { ) ]'));
const pairs = bracketPairs(sig);
assert.equal(pairs.get(1), 9);     // f ( ( a ) [ b ] { ) ] : la première « ( » et la « ) »
assert.equal(pairs.get(2), 4);
assert.equal(pairs.get(8), -1);    // « { » jamais fermée
assert.equal(pairs.get(10), -1);   // « ] » sans ouvrante

// --- Expansion --------------------------------------------------------------------------------------

// Chaque cas : des définitions, un texte, et ce qu'en fait le préprocesseur. Les exemples de la norme
// (C11 6.10.3.5, repris par C++ [cpp.scope]) y sont, tels quels.
const STD = [
  { name: 'x', body: '2' }, { name: 'f', params: ['a'], body: 'f(x * (a))' }, { name: 'g', body: 'f' }, { name: 'z', body: 'z[0]' },
  { name: 'h', body: 'g(~' }, { name: 'm', params: ['a'], body: 'a(w)' }, { name: 'w', body: '0,1' }, { name: 't', params: ['a'], body: 'a' },
  { name: 'p', params: [], body: 'int' }, { name: 'q', params: ['x'], body: 'x' }, { name: 'r', params: ['x', 'y'], body: 'x ## y' },
  { name: 'str', params: ['x'], body: '# x' },
];
const cases = [
  { defs: [{ name: 'CARRE', params: ['x'], body: '((x) * (x))' }], text: 'CARRE(a + 1)', want: '((a + 1) * (a + 1))' },
  { defs: [{ name: 'CARRE', params: ['x'], body: 'x * x' }], text: 'CARRE(a + 1)', want: 'a + 1 * a + 1' },
  { defs: [{ name: 'DOUBLE', params: ['x'], body: '(2 * (x))' }, { name: 'QUAD', params: ['x'], body: 'DOUBLE(DOUBLE(x))' }], text: 'QUAD(n)', want: '(2 * ((2 * (n))))' },
  { defs: [{ name: 'STR', params: ['x'], body: '#x' }, { name: 'XSTR', params: ['x'], body: 'STR(x)' }, { name: 'NB', body: '4' }],
    text: 'STR(NB) XSTR(NB) STR( a  +   "b\\n" ) STR(\'"\')', want: '"NB" "4" "a + \\"b\\\\n\\"" "\'\\"\'"' },
  { defs: [{ name: 'CAT', params: ['a', 'b'], body: 'a ## b' }, { name: 'XCAT', params: ['a', 'b'], body: 'CAT(a, b)' }, { name: 'N', body: '2' }],
    text: 'CAT(x, N) XCAT(x, N) CAT(,y) CAT(z,) [CAT(,)] CAT(-, >) CAT(1, e) CAT(<, <=)', want: 'xN x2 y z [] -> 1e <<=' },
  { defs: [{ name: 'LOG', params: ['fmt', '...'], body: 'printf(fmt "\\n", __VA_ARGS__)' }], text: 'LOG("x=%d", x); LOG("a=%d b=%d", a, (b, c));',
    want: 'printf("x=%d" "\\n", x); printf("a=%d b=%d" "\\n", a, (b, c));' },
  { defs: [{ name: 'LOG2', params: ['fmt', '...'], body: 'printf(fmt __VA_OPT__(,) __VA_ARGS__)' }, { name: 'E', body: '' }],
    text: 'LOG2("a") LOG2("b", 1, 2) LOG2("c", E)', want: 'printf("a") printf("b" , 1, 2) printf("c")' },
  { defs: [{ name: 'F', params: ['a', '...'], body: 'f(a __VA_OPT__(, g(__VA_ARGS__)))' }], text: 'F(1) F(1, 2, 3)', want: 'f(1) f(1 , g(2, 3))' },
  { defs: [{ name: 'f', params: ['x'], body: 'x+f(x)' }], text: 'f(f(1))', want: '1+f(1)+f(1+f(1))' },
  { defs: [{ name: 'f', params: ['a'], body: 'a*g' }, { name: 'g', params: ['a'], body: 'f(a)' }], text: 'f(2)(9)', want: '2*9*g' },
  { defs: STD, text: 'f(y+1) + f(f(z)) % t(t(g)(0) + t)(1);', want: 'f(2 * (y+1)) + f(2 * (f(2 * (z[0])))) % f(2 * (0)) + t(1);' },
  { defs: STD, text: 'g(x+(3,4)-w) | h 5) & m\n(f)^m(m);', want: 'f(2 * (2+(3,4)-0,1)) | f(2 * (~ 5)) & f(2 * (0,1))^m(0,1);' },
  { defs: STD, text: 'p() i[q()] = { q(1), r(2,3), r(4,), r(,5), r(,) };', want: 'int i[] = { 1, 23, 4, 5, };' },
  { defs: STD, text: 'char c[2][6] = { str(hello), str() };', want: 'char c[2][6] = { "hello", "" };' },
  { defs: [{ name: 'hash_hash', body: '# ## #' }, { name: 'mkstr', params: ['a'], body: '# a' }, { name: 'in_between', params: ['a'], body: 'mkstr(a)' },
    { name: 'join', params: ['c', 'd'], body: 'in_between(c hash_hash d)' }], text: 'char p[] = join(x, y);', want: 'char p[] = "x ## y";' },
  { defs: [{ name: 'debug', params: ['...'], body: 'fprintf(stderr, __VA_ARGS__)' }, { name: 'showlist', params: ['...'], body: 'puts(#__VA_ARGS__)' },
    { name: 'report', params: ['test', '...'], body: '((test)?puts(#test): printf(__VA_ARGS__))' }],
    text: 'debug("Flag"); debug("X = %d\\n", x); showlist(The first, second, and third items.); report(x>y, "x is %d but y is %d", x, y);',
    want: 'fprintf(stderr, "Flag"); fprintf(stderr, "X = %d\\n", x); puts("The first, second, and third items."); ((x>y)?puts("x>y"): printf("x is %d but y is %d", x, y));' },
  { defs: [{ name: 'RAZ', params: ['x'], body: 'x = 0;', statement: true }], text: 'if (c) RAZ(a); else RAZ(b);', want: 'if (c) do { a = 0; } while (0); else do { b = 0; } while (0);' },
  { defs: [{ name: 'TAILLE', body: '(NB * 2)' }, { name: 'NB', body: '4' }], text: 'int t[TAILLE];', want: 'int t[(4 * 2)];' },
  { defs: [{ name: 'F', params: ['x'], body: '[x]' }], text: 'F((a, b)) F() F( )', want: '[(a, b)] [] []' },
  { defs: [{ name: 'CARRE', params: ['x'], body: '((x) * (x))' }], text: 'CARRE + 1, CARRE\n(2)', want: 'CARRE + 1, ((2) * (2))' },
  { defs: [{ name: 'A', body: 'B' }, { name: 'B', body: 'A' }], text: 'A B', want: 'A B' },
  { defs: [{ name: 'OBJ', body: 'FN' }, { name: 'FN', params: ['x'], body: '<x>' }], text: 'OBJ(1) OBJ', want: '<1> FN' },
];
for (const c of cases) {
  const r = expand(c.text, compileDefs(c.defs));
  assert.deepEqual(r.errors, [], c.text);
  assert.deepEqual(ppTokens(r.text).map((t) => t.t), ppTokens(c.want).map((t) => t.t), `${c.text} → ${r.text}`);
}

// Ce que le préprocesseur refuse : dit, et l'appel laissé tel quel.
const refused = [
  [[{ name: 'CARRE', params: ['x'], body: '((x) * (x))' }], 'CARRE(1, 2)', 'CARRE attend 1 argument, et en reçoit 2'],
  [[{ name: 'P', params: [], body: 'int' }], 'P(1)', 'P n\'attend pas d\'argument : P()'],
  [[{ name: 'F', params: ['a', 'b', '...'], body: 'a' }], 'F(1)', 'F attend au moins 2 arguments, et en reçoit 1'],
  [[{ name: 'F', params: ['a'], body: 'a' }], 'F(1', 'l\'appel de F n\'a pas sa parenthèse fermante'],
  [[{ name: 'CAT', params: ['a', 'b'], body: 'a ## b' }], 'CAT(+, -)', '## colle « + » et « - » : « +- » n\'est pas un seul symbole du C++'],
  [[{ name: 'CAT', params: ['a', 'b'], body: 'a ## b' }], 'CAT(/, /)', '## colle « / » et « / » : « // » n\'est pas un seul symbole du C++'],
  [[{ name: 'LOOP', params: ['x'], body: 'LOOP2(x) LOOP2(x)' }, { name: 'LOOP2', params: ['x'], body: 'x x x x x x x x x x x x x x x x LOOP3(x) LOOP3(x)' },
    { name: 'LOOP3', params: ['x'], body: 'LOOP4(x x x x x x x x x x x x x x x x x x x x) LOOP4(x x x x x x x x x x x x x x x x x x x x)' },
    { name: 'LOOP4', params: ['x'], body: 'x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x x' }],
  'LOOP(LOOP(LOOP(y)))', 'l\'expansion ne s\'arrête pas : une macro en appelle d\'autres sans fin'],
];
for (const [defs, text, message] of refused) {
  const r = expand(text, compileDefs(defs));
  assert.ok(r.errors.includes(message), `${text} : ${JSON.stringify(r.errors)}`);
}
assert.equal(stringify(ppTokens(' a  "b\\n"  \'c\' ')), '"a \\"b\\\\n\\" \'c\'"');

// Les mêmes cas, passés par g++ -E : mêmes morceaux, dans le même ordre.
let compared = 0;
try {
  execFileSync(process.env.CXX || 'g++', ['--version'], { stdio: 'ignore' });
  let source = '';
  cases.forEach((c, k) => {
    for (const d of c.defs) {
      const params = Array.isArray(d.params) ? `(${d.params.join(', ')})` : '';
      const body = d.statement ? `do { ${d.body} } while (0)` : d.body;
      source += `#define ${d.name}${params} ${body}\n`;
    }
    source += `FL_DEBUT_${k} ${c.text} FL_FIN_${k}\n`;
    for (const d of c.defs) source += `#undef ${d.name}\n`;
  });
  const gcc = execFileSync(process.env.CXX || 'g++', ['-E', '-P', '-std=c++20', '-x', 'c++', '-'], { input: source, encoding: 'utf8' });
  cases.forEach((c, k) => {
    const m = new RegExp(`FL_DEBUT_${k}\\b([\\s\\S]*?)\\bFL_FIN_${k}\\b`).exec(gcc);
    assert.ok(m, `g++ : cas ${k} introuvable`);
    const ours = expand(c.text, compileDefs(c.defs)).text;
    assert.deepEqual(ppTokens(ours).map((t) => t.t), ppTokens(m[1]).map((t) => t.t), `g++ : ${c.text}\n  g++ : ${m[1].trim()}\n  ici : ${ours}`);
    compared++;
  });
} catch (err) {
  if (err.code !== 'ENOENT') throw err;
}

// --- Contrôles --------------------------------------------------------------------------------------

const MACROS = new Map([['NB_VOIES', { params: null }], ['CARRE', { params: ['x'], variadic: false }], ['LOG', { params: ['fmt', '...'], variadic: true }]]);
const check = (text, ctx) => problems(text, { macros: MACROS, standard: 'c++17', ...ctx });
const says = (list, severity, part) => list.some((p) => p.severity === severity && p.message.includes(part));
const where = (list, part) => list.find((p) => p.message.includes(part));

let p = check('x * x', { mode: 'body', name: 'C2', params: ['x'] });
assert.ok(says(p, 'warning', 'entourez x de parenthèses, (x) : C2(a + 1) donnerait a + 1 * a + 1'));
assert.ok(says(p, 'warning', 'entourez le corps de parenthèses : 2 * C2(x) donnerait 2 * x * x'));
assert.deepEqual([where(p, 'entourez x').from, where(p, 'entourez x').to], [0, 1]);
assert.ok(says(p, 'info', 'x est évalué 2 fois'));
p = check('((x) * (x))', { mode: 'body', name: 'C', params: ['x'] });
assert.deepEqual(p.map((x) => x.severity), ['info']);   // seulement : évalué deux fois
assert.deepEqual(check('((a) < (b) ? (a) : (b))', { mode: 'body', name: 'MIN', params: ['a', 'b'] }).map((x) => x.severity), ['info', 'info']);
assert.deepEqual(check('(sizeof(a) / sizeof((a)[0]))', { mode: 'body', name: 'NB', params: ['a'] }), []);
assert.deepEqual(check('printf(fmt "\\n", __VA_ARGS__)', { mode: 'body', name: 'P', params: ['fmt', '...'] }), []);
assert.deepEqual(check('x ## _fin', { mode: 'body', name: 'NOM', params: ['x'] }), []);
assert.deepEqual(check('if (!(x)) echec(#x);', { mode: 'body', name: 'VERIFIE', params: ['x'], statement: true }), []);
assert.ok(says(check('((x) * (x));', { mode: 'body', name: 'C3', params: ['x'] }), 'warning', 'ce « ; » serait recopié'));
assert.ok(says(check('(a)', { mode: 'body', name: 'F', params: ['a', 'b'] }), 'warning', 'le paramètre b n\'est pas employé'));
assert.ok(says(check('f(a)', { mode: 'body', name: 'F', params: ['a', '...'] }), 'warning', 'les arguments de « ... » ne sont pas employés'));
p = check('#y ## x __VA_ARGS__ # 2', { mode: 'body', name: 'S', params: ['x', 'y'] });
assert.ok(says(p, 'error', '« __VA_ARGS__ » ne s\'emploie que dans une macro variadique'));
assert.ok(says(p, 'error', '« # » change un paramètre en chaîne'));
assert.equal(where(p, '« # » change').from, 20);
assert.ok(says(check('## x', { mode: 'body', name: 'S', params: ['x'] }), 'error', '« ## » colle deux morceaux'));
assert.ok(says(check('printf(fmt __VA_OPT__(,) __VA_ARGS__)', { mode: 'body', name: 'P', params: ['fmt', '...'] }), 'error', '« __VA_OPT__ » demande le C++20'));
assert.deepEqual(check('printf(fmt __VA_OPT__(,) __VA_ARGS__)', { mode: 'body', name: 'P', params: ['fmt', '...'], standard: 'c++20' }), []);
assert.ok(says(check('f(x) \\\n g(x)', { mode: 'body', name: 'F', params: ['x'] }), 'error', 'une ligne finit par « \\ »'));
assert.ok(says(check('f(x); // a\ng(x);', { mode: 'body', name: 'F', params: ['x'], statement: true }), 'error', 'ce commentaire « // » emporterait la suite'));
p = check('if (x) break; total += x; return', { mode: 'body', name: 'I', params: ['x'], statement: true });
assert.ok(says(p, 'error', 'une instruction se termine par « ; »'));
assert.ok(says(p, 'warning', 'break sortirait du do { … } while (0)'));
assert.ok(says(p, 'warning', 'return quitterait la fonction'));
assert.deepEqual(check('for (int i = 0; i < 3; i++) { if (i) break; } y = x;', { mode: 'body', name: 'I2', params: ['x', 'y'], statement: true }), []);
assert.ok(says(check('DOUBLE(x)', { mode: 'body', name: 'DOUBLE', params: ['x'] }), 'warning', 'DOUBLE ne se rappelle pas'));
assert.ok(says(check('((f(x)', { mode: 'body', name: 'F', params: ['x'] }), 'warning', '« ( » sans sa « ) »'));

assert.ok(says(check('2 + 3', { mode: 'value', name: 'N' }), 'warning', 'entourez la valeur de parenthèses : 2 * N donnerait 2 * 2 + 3'));
assert.deepEqual(check('-1', { mode: 'value', name: 'NEG' }), []);
assert.deepEqual(check('std::numeric_limits<int>::max()', { mode: 'value', name: 'MAXI' }), []);
assert.deepEqual(check('(double)NB_VOIES', { mode: 'value', name: 'D' }), []);
assert.ok(says(check('NB_VOIE', { mode: 'value', name: 'T' }), 'info', 'NB_VOIE n\'est pas une macro connue : vouliez-vous dire NB_VOIES ?'));
assert.ok(says(check('4;', { mode: 'value', name: 'N' }), 'warning', 'ce « ; » serait recopié'));

p = check('defined(SIMU) && NB_VOIES > 4 && CARRE(2) && X & 1 && 2.5 && "a"', { mode: 'condition' });
assert.ok(says(p, 'error', 'CARRE est une macro-fonction : elle n\'a pas sa place dans une condition'));
assert.ok(says(p, 'info', 'X n\'est pas définie ici : elle vaut 0 dans la condition'));
assert.ok(says(p, 'error', 'Filaire ne calcule pas « & »'));
assert.ok(says(p, 'error', '« 2.5 » : une condition calcule sur des entiers'));
assert.ok(says(p, 'error', 'une condition compare des entiers, pas des textes'));
assert.ok(!says(p, 'info', 'SIMU'));
assert.deepEqual(check('NB_VOIES > 4 || !defined(FL_DEBUG)', { mode: 'condition' }), []);
assert.ok(says(check('(NB_VOIES > 4', { mode: 'condition' }), 'error', '« ( » sans sa « ) »'));

assert.deepEqual(check('NB_VOIES', { mode: 'name' }), []);
assert.ok(says(check('NB_VOIE', { mode: 'name' }), 'info', 'vouliez-vous dire NB_VOIES ?'));
assert.ok(says(check('2X', { mode: 'name' }), 'error', '« 2X » n\'est pas un nom de macro'));

p = check('y = CARRE(a, b) + CARRE;\nLOG();\n#if NB_VOIES\n#endif\nz = "ouvert', { mode: 'code' });
assert.ok(says(p, 'error', 'CARRE attend 1 argument, et en reçoit 2'));
assert.ok(says(p, 'warning', 'CARRE est une macro-fonction : appelez-la avec ses parenthèses'));
assert.ok(says(p, 'error', 'LOG attend au moins 1 argument, et en reçoit 0'));
assert.ok(says(p, 'error', 'chaîne sans son guillemet fermant'));
assert.ok(says(check('if (a) { b(); ', { mode: 'code' }), 'error', '« { » sans sa « } »'));
assert.deepEqual(check('y = CARRE(x) + std::sqrt(x); // ok', { mode: 'code' }), []);

assert.equal(closest('NB_VOIE', ['NB_VOIES', 'AUTRE']), 'NB_VOIES');
assert.equal(closest('TOUT', ['NB_VOIES']), '');

// --- Les langages d'une vue web ------------------------------------------------------------------------

// La feuille de style, le script et la page d'une vue, dans le même éditeur : leur découpage couvre tout le texte, quoi
// qu'on y écrive ; chaque morceau a sa couleur ; ce qui manque se dit ; la liste propose ce que la vue a.
const { webLanguage, cssRehomed, cssLoads, FILAIRE, BEFORE } = await import('../web/js/weblang.js');
const css = webLanguage('perso.css');
const js = webLanguage('perso.js');
const html = webLanguage('index.html');
assert.deepEqual([css.name, js.name, html.name, webLanguage('css').name, webLanguage('a.mjs').name, webLanguage('x.json').name, webLanguage('a.HTM').name, webLanguage('logo.svg').name],
  ['css', 'js', 'html', 'css', 'js', 'js', 'html', 'html']);
assert.equal(webLanguage('main.cpp'), null);
assert.equal(webLanguage('notes.txt'), null);

const lu = (chemin) => readFileSync(new URL('../' + chemin, import.meta.url), 'utf8');
const pages = {
  css: [lu('examples/DemoVueDessinee/ihm/principale/perso.css'), lu('examples/DemoVueWeb/ihm/principale/banc.css'), lu('web/vue.css'),
    '/* x */ a:hover > b::before, input[type="text"] { color: #c00 !important; margin: -4px auto 0 .5em; background: url(img/a.png) no-repeat, var(--paper); width: calc(100% - 2 * var(--pas, 8px)); }',
    '@media (max-width: 600px) and (prefers-reduced-motion) { .a { --pas: 4px; & .b { top: 0 } } }\n@import url("x.css") screen;\n@keyframes k { from { opacity: 0 } 50% { opacity: .5 } to { opacity: 1 } }',
    'a { color: red', '#tension.hors', 'a { content: "ouvert\n}', '/* jamais fermé', 'a { b: c; } }', ':root { --accent: #1b52a8; }\n.x:nth-child(2n+1) { transform: translate(-50%, +3px) rotate(1.5e2deg); }', '', '\\', 'a{b:url(', '@', '#', 'é { ü: "ñ" }'],
  js: [lu('examples/DemoVueDessinee/ihm/principale/perso.js'), lu('examples/DemoVueWeb/ihm/principale/banc.js'), lu('web/js/filaire.js'), lu('web/js/weblang.js'),
    'const a = `x ${ b ? `y${c}` : {d: 1}.d } z`; let r = /[/\\]]+/gi.test(s) ? a / 2 / 3 : 0x1F + 1_000n + .5e-3;', 'if (x) { y(); ',
    's = \'ouvert\nt = `ouvert', 'class A extends B { static #p = 1; get x() { return this.#p ?? null; } }\nfor (const k of o) { delete o[k]; } // fin',
    'x = { default: 1, class: 2 }; y.default; a++ / 2; return /re/;', '', '/', '`${', '/* ouvert', '"\\', 'a = b /', '#!/usr/bin/env node\nx'],
  html: [lu('resources/vue/index.html'), lu('examples/DemoVueWeb/ihm/principale/index.html'), lu('web/vue.html'), lu('web/index.html'),
    '<!DOCTYPE html><p class=a id="b" hidden>Un &amp; deux &#233; <br/> <a href=\'x\'>y</a></p><!-- c --><script type="application/json">{"a": 1}</script><style>p { color: red; }</style><script>let x = `</p>`; if (a < b) { }</script>',
    '<div class="a', '<p <b>x</b> <!-- ouvert', '<script>function f() {</script><style>a { color: red;</style>', '', '<', '</', '<a b=', '<script>', '<style>a{', 'a < b & c', '<svg viewBox="0 0 1 1"><path d="M0 0"/></svg>'],
};
let decoupes = 0;
for (const [nom, textes] of Object.entries(pages)) {
  for (const text of textes) {
    const toks = webLanguage(nom).tokens(text);
    assert.equal(toks.map((t) => t.text).join(''), text, `${nom} : le découpage couvre tout le texte`);
    toks.forEach((t, k) => assert.deepEqual([t.start, t.end], [k ? toks[k - 1].end : 0, (k ? toks[k - 1].end : 0) + t.text.length]));
    assert.ok(toks.every((t) => t.text.length > 0), `${nom} : aucun morceau vide`);
    webLanguage(nom).problems(text, {});   // quoi qu'on écrive, le contrôle rend sa liste
    decoupes++;
  }
}
// Les fichiers de l'outil et des exemples sont sans reproche.
for (const [nom, combien] of [['css', 3], ['js', 4], ['html', 4]]) {
  for (const text of pages[nom].slice(0, combien)) assert.deepEqual(webLanguage(nom).problems(text, {}), [], nom);
}

// Les couleurs : celles de l'éditeur de code (les mêmes classes), et pour une feuille de style le rôle de chaque morceau.
const peint = (lang, text) => lang.tokens(text).filter((t) => t.type !== 'space').map((t) => `${t.text.trim()}${t.cls ? '→' + t.cls.slice(3) : ''}`).join(' ');
assert.equal(peint(css, '#titre .fd-text { padding-bottom: 2px; color: var(--err) !important; }'),
  '#titre→macro .fd-text→type { padding-bottom→type : 2px→number ; color→type : var→pre ( --err→param ) !→pp important→pp ; }');
assert.equal(peint(css, '/* x */ a:hover, input[type="text"] { background: url(img/a.png) #c00; }'),
  '/* x */→comment a→keyword : hover→param , input→keyword [ type = "text"→string ] { background→type : url→pre ( img/a.png→string ) #c00→number ; }');
assert.equal(peint(css, '@media (max-width: 600px) { .a { --pas: 4px; } }'), '@media→keyword ( max-width→type : 600px→number ) { .a→type { --pas→param : 4px→number ; } }');
assert.deepEqual(css.tokens('a { b: c }').filter((t) => t.type !== 'space').map((t) => t.role), ['selector', 'selector', 'property', 'value', 'value', 'value']);
assert.equal(peint(js, 'const a = `x ${ b } z`; let r = /[/\\]]+/gi.test(s) ? a / 2 : 0x1F + 1_000n; // fin'),
  'const→keyword a = `x $→string { b } z`→string ; let→keyword r = /[/\\]]+/gi→pre . test ( s ) ? a / 2→number : 0x1F→number + 1_000n→number ; // fin→comment');
assert.equal(peint(js, 'x = { default: 1 }; y.class; return /re/;'), 'x = { default : 1→number } ; y . class ; return→keyword /re/→pre ;');
assert.equal(peint(html, '<p class=a id="b" hidden>Un &amp; deux<br/></p><!-- c -->'),
  '<→ns p→keyword class→type = a→string id→type = "b"→string hidden→type >→ns Un &amp;→number deux <→ns br→keyword />→ns </→ns p→keyword >→ns <!-- c -->→comment');
// Dans une page, une feuille de style et un script sont lus dans leur langage.
assert.equal(peint(html, '<style>p { color: red; }</style><script>let x = `</p>`;</script>'),
  '<→ns style→keyword >→ns p→keyword { color→type : red ; } </→ns style→keyword >→ns <→ns script→keyword >→ns let→keyword x = `</p>`→string ; </→ns script→keyword >→ns');

// Ce qui manque. Une feuille de style ou une page fautive s'affiche quand même : un avertissement ; un script fautif ne
// tourne pas : une faute.
const dit = (lang, text, ctx = {}) => lang.problems(text, ctx).map((x) => `${x.severity} ${x.from}-${x.to} ${x.message}`);
assert.deepEqual(dit(css, 'a { color: red'), ['warning 2-3 « { » sans sa « } »']);
assert.deepEqual(dit(css, 'a { b: c; } }'), ['warning 12-13 « } » sans sa « { » qui l\'ouvre']);
assert.deepEqual(dit(css, 'a { content: "ouvert\n}'), ['warning 13-20 chaîne sans son guillemet fermant']);
assert.deepEqual(dit(css, '/* jamais fermé'), ['warning 0-2 commentaire /* sans sa fin */ : la suite de la feuille n\'est pas lue']);
assert.deepEqual(dit(js, 'if (x) { y(); '), ['error 7-8 « { » sans sa « } »']);
assert.deepEqual(dit(js, 's = \'ouvert\nt = `ouvert'), ['error 4-11 chaîne sans son guillemet fermant', 'error 16-23 gabarit sans son accent grave fermant']);
assert.deepEqual(dit(html, '<div class="a'), ['warning 0-4 balise « <div » sans son « > »', 'warning 11-12 valeur sans son guillemet fermant']);
assert.deepEqual(dit(html, '<p <b>x</b> <!-- ouvert'), ['warning 0-2 balise « <p » sans son « > »', 'warning 12-16 commentaire <!-- sans sa fin -->']);
assert.deepEqual(dit(html, '<script>function f() {</script><style>a { color: red;</style>'), ['error 21-22 « { » sans sa « } »', 'warning 40-41 « { » sans sa « } »']);
// « filaire » : une fonction qu'il n'a pas, une variable que la vue ne lie pas — par son nom ou son identifiant. Ce qui
// n'est pas un texte écrit là (une variable, un gabarit) n'est pas jugé ; sans la liste des variables, rien ne l'est.
const vue = { variables: [{ name: 'dans la tolérance', id: 'v6' }, { name: 'tension', id: 'v5' }] };
assert.deepEqual(dit(js, 'filaire.lisen("tension"); filaire.set(\'Inconnue\', 1); filaire.get(`g`); x.filaire.zzz; filaire.ready.then(() => filaire.get(nom)); filaire.listen("v6", f);', vue), [
  'warning 8-13 filaire.lisen n\'existe pas : vouliez-vous dire filaire.listen ?', 'warning 38-48 la vue ne lie pas de variable « Inconnue »']);
assert.deepEqual(dit(js, 'filaire.set(\'Inconnue\', 1); filaire.zzz();'), ['warning 36-39 filaire.zzz n\'existe pas']);
assert.deepEqual(dit(html, '<script>filaire.get("x")</script>', vue), ['warning 20-23 la vue ne lie pas de variable « x »']);
// Un écran, une autre fenêtre qu'elle n'a pas : ce que nomment « showScreen », « open » et « close », et pas une variable.
const lieux = { ...vue, screens: [{ id: 'mesures' }], windows: [{ id: 'Reglages' }] };
assert.deepEqual(dit(js, 'filaire.showScreen("mesures"); filaire.open("Reglages"); filaire.close(); filaire.close("Reglages");', lieux), []);
assert.deepEqual(dit(js, 'filaire.showScreen("tension"); filaire.open("mesures");', lieux), [
  'warning 19-28 la vue n\'a pas d\'écran « tension »', 'warning 44-53 la vue n\'a pas de fenêtre « mesures »']);
assert.deepEqual(dit(js, 'filaire.showScreen("mesures"); filaire.open("Reglages");', vue), []);
// Les noms d'avant, en français : aussi bien compris. Un nom qui leur ressemble mène au nouveau.
assert.deepEqual(dit(js, 'filaire.pret.then(() => filaire.lire("tension")); filaire.afficher("mesures"); filaire.ouvrir("Reglages"); filaire.fermer(); filaire.fini.then(f);', lieux), []);
assert.deepEqual(dit(js, 'filaire.lir("tension"); filaire.ecrire(\'Inconnue\', 1); filaire.afficher("tension"); filaire.fermer("mesures");', lieux), [
  'warning 8-11 filaire.lir n\'existe pas : vouliez-vous dire filaire.get ?', 'warning 39-49 la vue ne lie pas de variable « Inconnue »',
  'warning 72-81 la vue n\'a pas d\'écran « tension »', 'warning 99-108 la vue n\'a pas de fenêtre « mesures »']);

// Ce que la liste propose, selon l'endroit : [le mot sous le curseur, ce qu'il est, les premières propositions].
const ici = { elements: [{ id: 'titre', what: 'texte' }, { id: 'tension', what: 'champ' }], variables: [{ name: 'dans la tolérance', id: 'v6', what: 'indicateur' }],
  properties: ['color', 'column-gap', 'top'], theme: [{ name: '--paper', what: 'le fond' }], screens: [{ id: 'mesures', what: 'écran' }], windows: [{ id: 'Reglages', what: 'fenêtre' }] };
const propose = (lang, texte) => {
  const k = texte.indexOf('|');
  const t = texte.replace('|', '');
  const w = lang.word(t, k);
  return [t.slice(w.from, w.to), w.what, lang.candidates(ici, w, t).slice(0, 3).map((x) => `${x.label} → ${x.insert}`)];
};
assert.deepEqual(propose(css, '#ti| { }'), ['#ti', 'element', ['#titre → #titre', '#tension → #tension']]);
assert.deepEqual(propose(css, 'a { co| }'), ['co', 'property', ['color → color: ', 'column-gap → column-gap: ', 'top → top: ']]);
assert.deepEqual(propose(css, 'a { co|: red }')[2].slice(0, 1), ['color → color']);                  // les deux-points sont déjà là
assert.deepEqual(propose(css, 'a { color: var(--p|) }'), ['--p', 'variable', ['--paper → --paper']]);
assert.deepEqual(propose(css, 'a { --moi: 1; b: var(--|) }'), ['--', 'variable', ['--paper → --paper', '--moi → --moi']]);   // et celles que la feuille déclare
assert.deepEqual(propose(css, 'a { color: #f|ff }'), ['#fff', '', []]);                              // une couleur n'est pas un élément
assert.deepEqual(propose(css, '/* #ti| */'), ['#ti', '', []]);                                       // rien dans un commentaire
assert.deepEqual(propose(js, 'filaire.li|'), ['li', 'filaire', ['filaire.ready → ready', 'filaire.finished → finished', 'filaire.variables → variables']]);
assert.deepEqual(propose(js, 'filaire.get(\'da|\')'), ['da', 'variable', ['dans la tolérance → dans la tolérance']]);
assert.deepEqual(propose(js, 'filaire.lire(\'da|\')'), ['da', 'variable', ['dans la tolérance → dans la tolérance']]);     // sous son nom d'avant aussi
// Une chaîne pas encore fermée : ce qu'on choisit remplace ce qui précède le curseur, pas la suite de la ligne, et la ferme.
assert.deepEqual(propose(js, 'filaire.listen(\'|'), ['', 'variable', ['dans la tolérance → dans la tolérance\'']]);
assert.deepEqual(propose(js, 'filaire.listen("da|)'), ['da', 'variable', ['dans la tolérance → dans la tolérance"']]);
assert.deepEqual(propose(js, 'filaire.showScreen(\'|\')'), ['', 'screen', ['mesures → mesures']]);
assert.deepEqual(propose(js, 'filaire.open(\'R|\')'), ['R', 'window', ['Reglages → Reglages']]);
assert.deepEqual(propose(js, 'filaire.ouvrir(\'R|\')'), ['R', 'window', ['Reglages → Reglages']]);
assert.deepEqual(propose(js, 'document.getElementById(\'ti|).hidden = true;'), ['ti', 'id', ['titre → titre\'', 'tension → tension\'']]);
assert.deepEqual(propose(js, 'document.getElementById(\'|\')'), ['', 'id', ['titre → titre', 'tension → tension']]);
assert.deepEqual(propose(js, 'fil|'), ['fil', 'word', ['filaire → filaire', 'async → async', 'await → await']]);
assert.deepEqual(propose(js, 'x.fil|'), ['fil', '', []]);                                            // le membre d'un autre objet
assert.deepEqual(propose(js, '// fil|'), ['', '', []]);
assert.deepEqual([css.opens('#'), css.opens('-'), css.opens('a'), js.opens('.'), js.opens('\''), js.opens('a')].map(Boolean), [true, true, false, true, true, false]);
// L'aide de signature : la fonction de « filaire » dont on écrit les arguments, et lequel.
const regle = { params: ['name', 'value'], what: 'Règle une commande ; une promesse, rompue si le programme refuse la valeur.', arg: 1 };
assert.deepEqual(js.call('filaire.set(\'a\', ', 17), { name: 'filaire.set', ...regle });
assert.deepEqual(js.call('filaire.ecrire(\'a\', ', 20), { name: 'filaire.ecrire', ...regle });
assert.equal(js.call('filaire.listen(\'a\', (v) => { f(v, ', 30), null);                             // dans l'appel d'une autre fonction
assert.equal(js.call('f(', 2), null);
assert.equal(css.call('a { b: var(', 11), null);

// Ce que la liste dit de « filaire » est ce que filaire.js donne à la page : les mêmes noms, dans le même ordre.
const source = lu('web/js/filaire.js');
const entre = (debut, fin) => source.slice(source.indexOf(debut), source.indexOf(fin));
const noms = (texte) => [...texte.matchAll(/^ {4}(?:get |async )?([a-zA-Z]+)[,(:]/gm)].map((m) => m[1]);
const neuf = entre('  const api = {', '  const avant = {');
const donne = noms(neuf);
assert.deepEqual(FILAIRE.map(([nom]) => nom), donne);
assert.equal(donne.length, 19);
for (const [nom, params] of FILAIRE) {
  if (params) assert.ok(new RegExp(`^ {4}(?:async )?${nom}(?:\\(\\w|: \\()`, 'm').test(neuf), `${nom} est une fonction de filaire.js`);
  else assert.ok(new RegExp(`^ {4}(?:get ${nom}\\(\\)|${nom}: (?!\\())`, 'm').test(neuf), `${nom} est une valeur de filaire.js`);
}
// Ses noms d'avant, en français : filaire.js les garde tous, et une fonction y est la nouvelle, sous l'autre nom.
const vieux = entre('  const avant = {', '  Object.defineProperties(api,');
assert.deepEqual(Object.keys(BEFORE), noms(vieux));
assert.deepEqual(new Set(Object.values(BEFORE)), new Set(donne.filter((nom) => nom !== 'variables' && nom !== 'image')));   // les deux mêmes mots dans les deux langues
for (const [nom, params] of FILAIRE) {
  const autre = Object.keys(BEFORE).find((x) => BEFORE[x] === nom);
  if (params && autre) assert.ok(vieux.includes(`    ${autre}: api.${nom},\n`), `${autre} est ${nom}`);
}

// Une feuille de style, pour un autre lieu que sa page (le canevas de l'onglet « IHM ») : ses adresses y deviennent ce
// qu'on en dit — rien : elles ne mènent nulle part —, et elle n'importe plus rien.
const vues = [];
const ailleurs = cssRehomed('@import "a.css";\n@import url(b.css) screen;\n#a { background: url( img/a.png ) no-repeat, url("b \\"c\\".png"), url(\'data:image/png;base64,AA==\'), url(#g); }\n'
  + '@font-face { src: url(f.woff2) format("woff2"); }\na { color: red } @import', (adresse) => {
  vues.push(adresse);
  return adresse.startsWith('data:') || adresse.startsWith('#') ? adresse : adresse.includes('a.png') ? 'blob:x/1' : '';
});
assert.deepEqual(vues, ['img/a.png', 'b "c".png', 'data:image/png;base64,AA==', '#g', 'f.woff2']);
assert.equal(ailleurs, '\n\n#a { background: url("blob:x/1") no-repeat, url("about:invalid"), url("data:image/png;base64,AA=="), url("#g"); }\n'
  + '@font-face { src: url("about:invalid") format("woff2"); }\na { color: red } ');
assert.equal(cssRehomed('a { b: url(x) }', () => 'c"d\\e\nf'), 'a { b: url("c\\"d\\\\e\\a f") }');   // ce qu'on en dit ne sort pas de ses guillemets
assert.equal(cssRehomed('a { b: u\\72l(x.png) u\\52L( "y.png" ) }', (adresse) => 'blob:' + adresse), 'a { b: u\\72l("blob:x.png") u\\52L( "blob:y.png" ) }');   // « u\72l » est « url »

// Ce qu'une valeur, ou une règle, chargerait d'ailleurs : le canevas le retire (designer.js). Une adresse est ce qu'entoure
// « url( » ou « src( », et une chaîne dans une fonction d'image ; elle se lit ses échappements défaits, quelle que soit
// la façon dont elle est écrite, et ce qui ne se lit pas — une variable à la place d'une adresse — compte pour elle.
const sienne = (adresse) => /^(?:blob:|data:image\/|#)/i.test(adresse);
const charge = (texte) => cssLoads(texte, sienne);
for (const texte of [
  'url(http://ailleurs.example/a.png)', 'url( "http://ailleurs.example/a.png" )', 'URL(\'//ailleurs.example/a.png\')', 'url(a.png)', 'url(/a.png)', 'url("")', 'url(about:invalid)',
  'u\\72l(http://ailleurs.example/a.png)', 'u\\000072 l(a.png)', '\\55RL("a.png")', 'url(blo\\62 x:1) url(a\\)b)',          // des échappements
  'url("blob:x/1"), url(a.png)', 'linear-gradient(red, blue), url(a.png)', 'url(data:text/html,x)', 'url(javascript:void 0)',
  'src("a.png")', 'src(var(--a))', 'url(var(--a))',
  'image-set("a.png" 1x)', 'image-set(url("blob:x/1") 1x, "a.png" 2x)', '-webkit-image-set("a.png" 1x)', 'image("a.png")', 'cross-fade("a.png", red)',
  'image-set(url("data:image/png;base64,AA==") 1x, "a.png" 2x)',                                       // le « ; » d'une image écrite dans le texte
  'image-set(var(--a) 1x)', 'image-set(env(a) 1x)', 'image-set(attr(data-a) 1x)', 'image-set(calc(1 * var(--a)) 1x)',
  'image-set(type("image/png") "a.png")', 'image-set("#type(" 1x, ")a.png" 2x)', 'image-set(type(g("a.png")) 1x)',   // seul le type annoncé n'est pas une adresse
  'image-set(/* " */ "a.png" 2x /* " */)', 'image-set("\\"" 1x, "a.png" 2x)', 'image-set(\'a.png\' 1x)',
  '@property --p { syntax: "<image>"; inherits: false; initial-value: url("http://ailleurs.example/a.png"); }',
  '@counter-style c { system: cyclic; symbols: url("a.png"); }',
]) assert.equal(charge(texte), true, texte);
for (const texte of [
  '', 'red', '1px solid #06c', 'url("blob:http://127.0.0.1:1/x")', 'url(blob:x/1) no-repeat, url( #g )', 'URL("data:image/png;base64,AA==")', 'url()',
  'linear-gradient(to right, red 10%, blue)', 'var(--a)', 'calc(1px + var(--a))', 'translate(1px, 2px)', '"a.png"', '"url(a.png)"', '\'image-set("a.png")\'',
  '/* url(a.png) */ red', 'image-set(url("blob:x/1") 1x, url(data:image/png;base64,AA==) 2x)', 'image-set(url("blob:x/1") type("image/png") 1x)',
  'image-set(linear-gradient(red, blue) 1x)', 'image-set("#a" 1x, "blob:x/2" 2x)', 'counter(a) "a.png"', 'ur\\6c\\28 a.png)', 'url\\(a.png\\)', 'url (a.png)',
  '@property --p { syntax: "<color>"; inherits: false; initial-value: red; }', '@counter-style c { system: cyclic; symbols: "a" "b"; }',
]) assert.equal(charge(texte), false, texte);
// L'adresse est donnée telle qu'elle se lit : ses échappements défaits, sans ses guillemets.
const lues = [];
cssLoads('url( a\\ b.png ) url("c\\"d") src(\'e\\\n f\') image-set("g" 1x, type("h") url(i\\29 ) 2x)', (adresse) => lues.push(adresse));
assert.deepEqual(lues, ['a b.png', 'c"d', 'e f', 'g', 'i)']);

// --- L'aperçu d'une vue web : le programme simulé ------------------------------------------------------
// simulation.js répond à la page comme le programme (resources/panel_transport.cpp) : mêmes demandes, mêmes refus.
{
  const { newProgram, answer, refusal, zeroOf, wave, varies } = await import('../web/js/simulation.js');
  let t = 1000;
  const vue = { end: 'close', variables: [
    { id: 'v1', name: 'consigne', role: 'control', type: 'f64', shape: 'n' },
    { id: 'v2', name: 'relever', role: 'control', type: 'bool', shape: 'b' },
    { id: 'v3', name: 'tension', role: 'indicator', type: 'f64', shape: 'n' },
    { id: 'v4', name: 'tours', role: 'indicator', type: 'i32', shape: 'n' },
    { id: 'g1', name: 'mode', role: 'control', type: 'bool', shape: 'b', scope: 'global' },
    { id: 'v5', name: 'état', role: 'indicator', type: 'Etat', shape: { e: [['arrêt', 0], ['marche', 1]] } },
  ] };
  const p = newProgram(vue, { now: () => t, initial: (v) => (v.id === 'v1' ? 5 : undefined) });
  const events = [];
  p.listen((e) => events.push(e));
  // La page se présente, puis demande l'état : toutes les variables, à leur valeur de départ.
  assert.deepEqual(p.hello('{"page":"a","n":0,"traced":{"v3":300},"dialogs":true}'), { ok: true });
  let s = await p.state(0);
  assert.equal(s.version, 6);
  assert.deepEqual(s.values, { v1: 5, v2: false, v3: 0, v4: 0, g1: false, v5: 0 });
  assert.equal(s.done, false);
  // Rien n'a changé : l'état attend.
  let got = null;
  p.state(s.version).then((x) => {
    got = x;
  });
  await null;
  assert.equal(got, null);
  t += 50;
  p.tick();
  await null;
  assert.equal(got, null);
  // Un réglage : la page reçoit la version où il est pris, et l'état qui attendait le donne.
  assert.deepEqual(p.set('{"id":"v1","value":7.5,"latch":false,"held":false}'), { ok: true, version: 7 });
  t += 50;
  p.tick();
  await null;
  await null;
  assert.deepEqual(got.values, { v1: 7.5 });
  assert.equal(got.version, 7);
  // Les refus du programme, mot pour mot.
  assert.equal(p.set('{"id":"v3","value":1}').error, '« tension » est un indicateur : il ne se règle pas');
  assert.equal(p.set('{"id":"v1","value":"abc"}').error, 'un nombre est attendu');
  assert.equal(p.set('{"id":"zz","value":1}').error, 'cette commande n\'existe pas, ou n\'existe plus');
  assert.match(p.set('{"id":"g1","value":true,"latch":true}').error, /variable globale/);
  assert.equal(p.set('[1]').error, 'la demande n\'est pas un objet JSON');
  assert.equal(p.set('{"value":1}').error, 'la demande ne dit pas quelle commande régler');
  assert.equal(p.set('{"id":"v1"}').error, 'la demande ne donne pas de valeur');
  // Un bouton armé : vrai, puis faux une fois lu par le diagramme ; tenu, il reste vrai jusqu'à ce qu'on le relâche.
  assert.equal(p.set('{"id":"v2","value":true,"latch":true,"held":false}').ok, true);
  assert.equal(p.read('v2'), true);
  t += 120;
  p.tick();
  assert.equal(p.read('v2'), false);
  p.set('{"id":"v2","value":true,"latch":true,"held":true}');
  t += 120;
  p.tick();
  assert.equal(p.read('v2'), true);
  p.set('{"id":"v2","release":true}');
  assert.equal(p.read('v2'), false);
  // Un indicateur tracé : chaque écriture est gardée, même sans changement ; ce qui n'est pas un nombre fini voyage nul.
  const before = p.version;
  p.write('v3', 1.5);
  p.write('v3', 1.5);
  p.write('v3', 'NaN');
  t += 40;
  s = await p.state(before);
  assert.equal(s.trails.v3.at, 0);
  assert.equal(s.trails.v3.p.length, 6);
  assert.deepEqual([s.trails.v3.p[1], s.trails.v3.p[3], s.trails.v3.p[5]], [1.5, 1.5, null]);
  assert.equal(s.values.v3, 'NaN');
  // Une écriture qui ne change rien d'un indicateur que rien ne trace ne fait pas avancer la version.
  const v = p.version;
  p.write('v4', 0);
  assert.equal(p.version, v);
  p.write('v4', 3);
  assert.equal(p.version, v + 1);
  // Ce qui varie de soi-même : un nombre, un entier, une énumération.
  assert.deepEqual([p.animate('v3', true), p.animate('v4', true), p.animate('v5', true)], [true, true, true]);
  t += 1000;
  p.tick();
  assert.equal(typeof p.read('v3'), 'number');
  assert.equal(Number.isInteger(p.read('v4')), true);
  assert.ok([0, 1].includes(p.read('v5')));
  // La fin du diagramme : la page l'apprend, et que la fenêtre se fermerait.
  p.finish(0);
  t += 40;
  s = await p.state(p.version - 1);
  assert.deepEqual([s.done, s.code, s.closing], [true, 0, true]);
  assert.equal(p.set('{"id":"v1","value":1}').ok, true);   // le programme répond encore ; la page, elle, ne règle plus rien
  // answer : ce que le pont rend à la page pour chaque demande — et rien d'autre que les siennes.
  assert.equal(JSON.parse((await answer(p, 'set', '?t=', '{"id":"v1","value":1}')).text).ok, true);
  assert.equal((await answer(p, 'hello', '', '{}')).status, 200);
  assert.equal((await answer(p, 'rien', '', '')).status, 404);
  assert.ok(events.some((e) => e.cause === 'page' && e.id === 'v1') && events.some((e) => e.cause === 'refused') && events.some((e) => e.cause === 'done'));
  // Ses fenêtres : ouvertes ou fermées, par la page comme par l'éditeur ; en fermer une ferme celles qui en dépendent. Elles
  // ne sont pas des variables, et la page n'en sait rien tant qu'elles n'ont pas bougé.
  const w = newProgram({ variables: vue.variables.slice(0, 1), items: [
    { id: 'Un', kind: 'popup', text: 'La première', parent: '!main' }, { id: 'Deux', kind: 'popup', parent: 'Un' }, { id: 'Trois', kind: 'popup', parent: 'Deux' },
    { id: 'Seule', kind: 'popup', shown: true }, { id: 'v1', kind: 'field', var: 'v1' },
  ] }, { now: () => t });
  assert.deepEqual((await w.state(0)).values, { v1: 0, '#Seule.shown': true });
  assert.deepEqual(w.variables().map((v) => v.id), ['v1']);
  assert.deepEqual(w.windows().slice(0, 2), [{ id: '#Un.shown', name: 'Un', title: 'La première', shown: false }, { id: '#Deux.shown', name: 'Deux', title: 'Deux', shown: false }]);
  const ouvertes = () => w.windows().filter((f) => f.shown).map((f) => f.name);
  w.write('#Un.shown', true);
  assert.equal(w.set('{"id":"#Deux.shown","value":true}').ok, true);
  assert.equal(w.set('{"id":"#Trois.shown","value":true}').ok, true);
  assert.deepEqual(ouvertes(), ['Un', 'Deux', 'Trois', 'Seule']);
  assert.equal(w.set('{"id":"#Un.shown","value":1}').error, 'un booléen est attendu');
  assert.equal(w.set('{"id":"#Deux.shown","value":false}').ok, true);
  assert.deepEqual(ouvertes(), ['Un', 'Seule']);
  w.set('{"id":"#Deux.shown","value":true}');
  w.write('#Un.shown', false);
  assert.deepEqual(ouvertes(), ['Seule']);
  t += 40;
  assert.deepEqual((await w.state(1)).values, { '#Seule.shown': true, '#Un.shown': false, '#Deux.shown': false, '#Trois.shown': false });
  // Une fois l'aperçu arrêté, plus rien n'est rendu.
  p.dispose();
  assert.equal(await p.state(0), null);
  // Les valeurs telles qu'elles voyagent : ce qui convient à une forme, sa valeur nulle, ce qui varie.
  assert.equal(refusal('b', 1), 'un booléen est attendu');
  assert.equal(refusal('g', 1.5), 'un entier est attendu');
  assert.equal(refusal('n', 1.5, 'i32'), 'un entier est attendu');
  assert.equal(refusal('i', 1), 'une image ne se règle pas depuis une page');
  assert.equal(refusal('s', 1), 'un texte est attendu');
  assert.equal(refusal({ t: 'n' }, [1, 'x']), 'un nombre est attendu');
  assert.equal(refusal({ t: 'n' }, 3), 'un tableau est attendu');
  assert.equal(refusal({ o: [['a', 'x', 'b']] }, { a: 1 }), 'un booléen est attendu');
  assert.equal(refusal('n', 2.5), '');
  assert.deepEqual(zeroOf({ o: [['a', 'x', 'b'], ['c', 'y', { t: 'n' }]] }), { a: false, c: [] });
  assert.deepEqual(zeroOf('i'), { w: 320, h: 240, v: 1 });                          // une image : la mire que l'aperçu montre
  assert.deepEqual([varies('s'), varies('n'), varies('b'), varies({ t: 'n' }), varies('i')], [false, true, true, true, false]);
  assert.equal(wave({ t: 'c' }, '', 1).length, 64);
  const lo = wave('n', 'f64', 0, 0, [2, 4]);
  assert.ok(lo >= 2 && lo <= 4);
  // Le nombre que montre une horloge varie comme l'heure : l'instant qu'il est, en secondes, entier pour un entier.
  let ici = 1798657927250;
  const montre = newProgram({ variables: [{ id: 'h', role: 'indicator', type: 'f64', shape: 'n' }, { id: 'k', role: 'indicator', type: 'i64', shape: 'g' }] }, { now: () => ici, range: () => 'clock' });
  assert.deepEqual([montre.read('h'), montre.animate('h', true), montre.animate('k', true)], [0, true, true]);
  montre.tick();
  assert.deepEqual([montre.read('h'), montre.read('k')], [1798657927.25, 1798657927]);
  ici += 1000;
  montre.tick();
  assert.deepEqual([montre.read('h'), montre.read('k')], [1798657928.25, 1798657928]);
  montre.dispose();
}

// --- La page d'une vue reprise à la main ----------------------------------------------------------------
// viewpage.js écrit la page d'après le dessin : les décors tels que la page du programme les dessinait, une boîte par
// élément lié, qui dit ce qu'elle montre ; et, pour une vue à plusieurs écrans, l'écran de chaque boîte.
{
  const { KIT_MODULE, saidOf, pageOf } = await import('../web/js/viewpage.js');
  assert.equal(KIT_MODULE, 'filaire/js/vue.js');
  // Ce que dit une boîte : l'élément du modèle sans sa place ; sa variable par le nom donné ; le rôle, pour un élément sans variable.
  const curseur = { id: 'consigne', kind: 'slider', var: 'v1', role: 'control', x: 40, y: 160, w: 210, min: 0, max: 10, unit: 'V', tab: 2 };
  assert.deepEqual(saidOf(curseur, { variable: 'consigne' }), { kind: 'slider', var: 'consigne', min: 0, max: 10, unit: 'V', tab: 2 });
  assert.deepEqual(saidOf({ id: 'c', kind: 'chart', var: 'v9', more: ['v5'], x: 0, y: 0, history: 300 }, { variable: 'évolution', more: ['tension'] }),
    { kind: 'chart', var: 'évolution', history: 300, more: ['tension'] });
  assert.deepEqual(saidOf({ id: 'b', kind: 'button', role: 'control', x: 0, y: 0, text: 'Go' }, { role: 'control' }), { kind: 'button', role: 'control', text: 'Go' });
  // Une fenêtre dit aussi sa taille et la place où elle s'ouvre ; sa place sur la planche de l'éditeur, non.
  assert.deepEqual(saidOf({ id: 'Un', kind: 'popup', x: 700, y: 20, w: 300, h: 180, at: [40, 60], text: 'La première', parent: '!main' }),
    { kind: 'popup', text: 'La première', parent: '!main', x: 40, y: 60, w: 300, h: 180 });
  assert.deepEqual(saidOf({ id: 'Un', kind: 'popup', x: 700, y: 20, w: 300, h: 180, modal: true }), { kind: 'popup', modal: true, w: 300, h: 180 });
  const html = pageOf([
    { id: 'titre', decor: 'label', item: { text: 'A < B & "C"', size: 20, bold: false, align: 'center', color: '#c00' }, x: 20, y: 14, w: 0, h: 0 },
    { id: 'cadre', decor: 'frame', item: { text: 'Mesures' }, x: 10, y: 40, w: 250, h: 360 },
    { id: 'nu', decor: 'frame', item: {}, x: 0, y: 0, w: 240, h: 160 },
    { id: 'logo', decor: 'image', item: { src: 'un "logo".png', alt: 'L\'atelier' }, x: 440, y: 5, w: 0, h: 0 },
    { id: 'vide', decor: 'image', item: {}, x: 0, y: 0, w: 0, h: 0 },
    { id: 'bloc', decor: 'html', item: {}, html: '<p id="mot">Bonjour <b>vous</b></p>', x: 260, y: 250, w: 220, h: 60 },
    { id: 'consigne', item: curseur, x: 40, y: 160, w: 210, h: 0, said: saidOf(curseur, { variable: 'l\'été <1>' }) },
    { id: 'loin', item: {}, x: 900, y: 900, w: 150, h: 0, outside: true, said: { kind: 'field', var: 'total' } },
    { id: 'seul', item: {}, x: 0, y: 0, w: 170, h: 40, loose: true, said: { kind: 'bar', role: 'indicator' } },
  ]);
  const ligne = (id) => html.split('\n').find((l) => l.includes(`<div id="${id}"`));
  assert.equal(ligne('titre'), '  <div id="titre" class="face-item vue-item decor decor-label fl-size fl-regular" style="left: 20px; top: 14px; --fl-size: 20px">'
    + '<div class="fd fd-text" style="font-size: 20px; font-weight: 400; text-align: center; color: #c00">A &lt; B &amp; "C"</div></div>');
  assert.equal(ligne('cadre'), '  <div id="cadre" class="face-item vue-item decor decor-frame sized" style="left: 10px; top: 40px; width: 250px; height: 360px">'
    + '<div class="fd fd-frame"><span class="fd-title">Mesures</span></div></div>');
  assert.ok(ligne('nu').endsWith('<div class="fd fd-frame"></div></div>'));
  // La couleur d'un texte : un nom, que le thème teint, ou un code ; rien d'autre n'entre dans la page.
  const couleur = (color) => pageOf([{ id: 't', decor: 'label', item: { text: 'x', color }, x: 0, y: 0, w: 0, h: 0 }]).split('\n').find((l) => l.includes('<div id="t"'));
  assert.ok(couleur('red').endsWith('<div class="fd fd-text" style="color: var(--err)">x</div></div>'));
  assert.ok(couleur('#C00000').endsWith('<div class="fd fd-text" style="color: #C00000">x</div></div>'));
  for (const refusee of ['rouge', 'red; background: url(x)', '#12', 12, null]) assert.ok(couleur(refusee).endsWith('<div class="fd fd-text">x</div></div>'), String(refusee));
  assert.ok(ligne('logo').endsWith('<img class="fd fd-image" src="un &quot;logo&quot;.png" alt="L\'atelier" draggable="false"></div>'));
  assert.ok(ligne('vide').endsWith('<div class="fd fd-image fd-empty">Image</div></div>'));
  assert.ok(ligne('bloc').endsWith('style="left: 260px; top: 250px; width: 220px; height: 60px"><div class="fd fd-html"><p id="mot">Bonjour <b>vous</b></p></div></div>'));
  // L'état et l'apparence d'un décor : ses classes et ses variables sur sa boîte, comme sur une vue dessinée ; grisé ou
  // invisible, son corps est inerte.
  const regle = (decor, item) => pageOf([{ id: 'd', decor, item, x: 0, y: 0, w: 0, h: 0 }]).split('\n').find((l) => l.includes('<div id="d"'));
  assert.equal(regle('frame', { text: 'Zone', fill: '#fff3b0', border: 'red', borderWidth: 2, radius: 8, dimmed: true }),
    '  <div id="d" class="face-item vue-item decor decor-frame fl-dimmed fl-fill fl-on-light fl-edge fl-edge-w fl-round" '
    + 'style="left: 0px; top: 0px; --fl-fill: #fff3b0; --fl-edge: var(--err); --fl-edge-w: 2px; --fl-round: 8px"><div class="fd fd-frame" inert><span class="fd-title">Zone</span></div></div>');
  assert.equal(regle('label', { text: 'x', size: 20, bold: false, italic: true, font: 'Segoe UI', invisible: true }),
    '  <div id="d" class="face-item vue-item decor decor-label fl-invisible fl-font fl-size fl-regular fl-italic" style="left: 0px; top: 0px; --fl-font: &quot;Segoe UI&quot;, var(--font); --fl-size: 20px">'
    + '<div class="fd fd-text" style="font-size: 20px; font-weight: 400" inert>x</div></div>');
  assert.ok(regle('goto', { to: '+1', dimmed: true }).includes('data-goto="+1" inert>') && regle('image', { src: 'a.png', invisible: true }).endsWith('draggable="false" inert></div>'));
  assert.ok(regle('nav', { invisible: true }).includes('aria-label="Écrans" inert>') && regle('html', { dimmed: true }).includes('<div class="fd fd-html" inert>'));
  // Ce qui n'est pas un réglage n'entre pas dans la page : une police qui n'est pas un nom, une couleur qui n'en est pas une.
  assert.equal(regle('frame', { font: 'x; } body { display: none', fill: 'url(x)', border: 'red; color: blue', radius: 'x', borderWidth: -1 }),
    '  <div id="d" class="face-item vue-item decor decor-frame" style="left: 0px; top: 0px"><div class="fd fd-frame"></div></div>');
  // Un décor tourné l'est dans la page aussi ; ce qui suit une valeur (« rules ») n'y entre pas : elle ne l'appliquerait pas.
  const suit = [{ key: 'invisible', var: 'v1', map: [[true, true]] }];
  assert.equal(regle('label', { text: 'Débit', angle: -90, rules: suit }),
    '  <div id="d" class="face-item vue-item decor decor-label" style="left: 0px; top: 0px; width: max-content; transform: rotate(-90deg)"><div class="fd fd-text">Débit</div></div>');
  assert.ok(pageOf([{ id: 'd', decor: 'image', item: { src: 'a.png', angle: 450 }, x: 5, y: 6, w: 40, h: 30 }]).includes('style="left: 5px; top: 6px; width: 40px; height: 30px; transform: rotate(90deg)"'));
  assert.ok(!regle('frame', { angle: 30 }).includes('rotate'), 'un cadre ne se tourne pas');
  assert.deepEqual(saidOf({ id: 'e', kind: 'led', var: 'v1', x: 0, y: 0, rules: suit }, { variable: 'marche' }), { kind: 'led', var: 'marche' });
  // La boîte d'un élément lié ne porte rien : ce qu'il a réglé est dans ce qu'elle dit, et le module le pose en le dessinant.
  assert.equal(pageOf([{ id: 'e', item: {}, x: 0, y: 0, w: 0, h: 0, said: saidOf({ id: 'e', kind: 'field', var: 'v1', x: 0, y: 0, dimmed: true, fill: 'red' }, { variable: 'gain' }) }])
    .split('\n').find((l) => l.includes('<div id="e"')), '  <div id="e" class="face-item vue-item" style="left: 0px; top: 0px" data-filaire=\'{"kind":"field","var":"gain","dimmed":true,"fill":"red"}\'></div>');
  // Ce que dit un élément est du JSON entre apostrophes : celles du texte, « & » et « < » y sont écrits autrement.
  assert.equal(ligne('consigne'), '  <div id="consigne" class="face-item vue-item" style="left: 40px; top: 160px; width: 210px" '
    + 'data-filaire=\'{"kind":"slider","var":"l&#39;été &lt;1&gt;","min":0,"max":10,"unit":"V","tab":2}\'></div>');
  assert.ok(ligne('loin').includes('style="left: 900px; top: 900px; width: 150px" hidden data-filaire='));
  assert.ok(ligne('seul').includes('class="face-item vue-item loose sized"') && ligne('seul').includes('{"kind":"bar","role":"indicator"}'));
  // La page : celle du programme — sa zone, sa feuille —, le module des éléments chargé une fois, après filaire.js, qui l'attend.
  assert.ok(html.startsWith('<!DOCTYPE html>\n<html lang="fr" translate="no">\n') && html.endsWith('</body>\n</html>\n'));
  for (const texte of ['<title></title>', '<link rel="stylesheet" href="filaire/style.css">\n<link rel="stylesheet" href="filaire/vue.css">', '<body class="filaire-vue">',
    '<div id="filaire-zone">\n<div class="face-sheet" id="filaire-feuille">', '<script src="filaire.js" data-dessin></script>\n<script type="module" src="filaire/js/vue.js"></script>']) {
    assert.equal(html.split(texte).length, 2, texte);
  }
  assert.equal(html.includes('--') && /<!--(?:(?!-->)[\s\S])*--(?!>)/.test(html), false, 'un commentaire ne contient pas « -- »');
  assert.equal(pageOf([]).includes('id="filaire-feuille">\n\n</div>'), true);
  // Une vue à plusieurs écrans : chaque boîte dit le sien (data-screen), la barre d'écrans a un onglet par écran, chaque
  // onglet et chaque bouton d'écran dit où il mène (data-goto), et l'en-tête de la page l'explique.
  const ecrans = [{ id: 'accueil', title: 'Accueil <1>' }, { id: 'mesures' }];
  const pose = (id, decor, item, plus = {}) => ({ id, decor, item, x: 10, y: 20, w: 0, h: 0, ...plus });
  const aEcrans = pageOf([
    pose('barre', 'nav', {}, { w: 480, h: 32 }),
    pose('colonne', 'nav', { dir: 'v' }),
    pose('suite', 'goto', { to: '+1' }),
    pose('retour', 'goto', { to: '-1' }),
    pose('voir', 'goto', { to: 'mesures' }, { screen: 'accueil' }),
    pose('depart', 'goto', { to: 'accueil' }, { screen: 'mesures' }),
    pose('dit', 'goto', { to: 'mesures', text: 'Aux <mesures>' }),
    pose('perdu', 'goto', { to: 'nulle' }),
    pose('muet', 'goto', {}),
    { id: 'champ', item: {}, screen: 'mesures', x: 20, y: 60, w: 120, h: 0, said: saidOf({ id: 'champ', kind: 'field', var: 'v3', screen: 'mesures', x: 20, y: 60 }, { variable: 'saisie' }) },
    { id: 'cache', item: {}, screen: 'mesures', x: 900, y: 60, w: 150, h: 0, outside: true, said: { kind: 'field', var: 'total' } },
  ], ecrans);
  const ligneDe = (id) => aEcrans.split('\n').find((l) => l.includes(`<div id="${id}"`));
  const onglets = '<button type="button" class="fd-nav-tab" data-goto="accueil">Accueil &lt;1&gt;</button><button type="button" class="fd-nav-tab" data-goto="mesures">mesures</button>';
  assert.equal(ligneDe('barre'), '  <div id="barre" class="face-item vue-item decor decor-nav sized" style="left: 10px; top: 20px; width: 480px; height: 32px">'
    + `<div class="fd fd-nav" role="navigation" aria-label="Écrans">${onglets}</div></div>`);
  assert.ok(ligneDe('colonne').endsWith(`<div class="fd fd-nav vertical" role="navigation" aria-label="Écrans">${onglets}</div></div>`));
  assert.equal(ligneDe('suite'), '  <div id="suite" class="face-item vue-item decor decor-goto" style="left: 10px; top: 20px"><button type="button" class="fd fd-goto" data-goto="+1">Suivant</button></div>');
  assert.ok(ligneDe('retour').endsWith('<button type="button" class="fd fd-goto" data-goto="-1">Précédent</button></div>'));
  // Sans texte à lui, un bouton porte le titre de l'écran où il mène — à défaut, son nom ; « Écran » s'il ne mène nulle part.
  assert.ok(ligneDe('voir').endsWith('style="left: 10px; top: 20px" data-screen="accueil"><button type="button" class="fd fd-goto" data-goto="mesures">mesures</button></div>'));
  assert.ok(ligneDe('depart').endsWith('data-screen="mesures"><button type="button" class="fd fd-goto" data-goto="accueil">Accueil &lt;1&gt;</button></div>'));
  assert.ok(ligneDe('dit').endsWith('<button type="button" class="fd fd-goto" data-goto="mesures">Aux &lt;mesures&gt;</button></div>'));
  assert.ok(ligneDe('perdu').endsWith('data-goto="nulle">Écran</button></div>') && ligneDe('muet').endsWith('data-goto="">Écran</button></div>'));
  // L'écran d'une boîte est écrit sur elle, et n'est pas redit dans ce qu'elle montre ; hors de la fenêtre, elle est cachée.
  assert.equal(ligneDe('champ'), '  <div id="champ" class="face-item vue-item" style="left: 20px; top: 60px; width: 120px" data-screen="mesures" data-filaire=\'{"kind":"field","var":"saisie"}\'></div>');
  assert.ok(ligneDe('cache').includes('style="left: 900px; top: 60px; width: 150px" data-screen="mesures" hidden data-filaire='));
  for (const texte of ['Cette vue a plusieurs écrans (« screens », dans vue.ihm.json)', 'data-screen', 'filaire.showScreen(name)', '« filaire-screen »']) assert.ok(aEcrans.includes(texte), texte);
  assert.equal(/<!--(?:(?!-->)[\s\S])*--(?!>)/.test(aEcrans), false, 'un commentaire ne contient pas « -- »');
  // Sans écrans : l'en-tête n'en dit rien, et une barre d'écrans n'a rien à montrer.
  const sansEcrans = pageOf([pose('barre', 'nav', {}), pose('suite', 'goto', { to: 'mesures' })]);
  assert.equal(sansEcrans.includes('plusieurs écrans'), false);
  assert.ok(sansEcrans.includes('<div class="fd fd-nav" role="navigation" aria-label="Écrans"><span class="fd-nav-none">Barre d\'écrans</span></div>'));
  assert.ok(sansEcrans.includes('<button type="button" class="fd fd-goto" data-goto="mesures">Écran</button>'));
  // Un panneau, des onglets : une boîte qui dit ce qu'elle est, et les boîtes de ce qu'ils contiennent écrites dans la
  // leur, une par ligne, en retrait ; dans des onglets, chacune dit le sien (data-tab). Ni ce qui le contient ni son
  // onglet ne sont redits dans ce que montre une boîte, et l'apparence d'un conteneur est dite dans data-filaire, pas
  // écrite sur sa boîte. L'en-tête de la page l'explique.
  const classeur = { id: 'vues', kind: 'tabs', x: 220, y: 40, w: 270, h: 300, var: 'v1', pages: [{ id: 'mesures', title: 'Mesures' }, { id: 'reglages' }], side: 'left', fill: 'blue' };
  const membre = { id: 'recu', kind: 'field', var: 'v8', in: 'vues', page: 'mesures', x: 12, y: 12, w: 120 };
  assert.deepEqual(saidOf(classeur, { variable: 'écran' }), { kind: 'tabs', var: 'écran', pages: classeur.pages, side: 'left', fill: 'blue' });
  assert.deepEqual(saidOf(membre, { variable: 'reçu' }), { kind: 'field', var: 'reçu' });
  const aConteneurs = pageOf([
    {
      id: 'vues', decor: 'tabs', item: classeur, x: 220, y: 40, w: 270, h: 300, said: saidOf(classeur, { variable: 'écran' }), inside: [
        { id: 'recu', item: membre, page: 'mesures', x: 12, y: 12, w: 120, h: 0, said: saidOf(membre, { variable: 'reçu' }) },
        { id: 'note', decor: 'label', item: { text: 'Note' }, page: 'reglages', x: 10, y: 10, w: 0, h: 0 },
        {
          id: 'dedans', decor: 'panel', item: { text: 'Dedans' }, page: 'reglages', x: 10, y: 40, w: 240, h: 120, said: { kind: 'panel', text: 'Dedans' },
          inside: [{ id: 'vu', item: {}, x: 10, y: 10, w: 200, h: 0, said: { kind: 'text', var: 'vu' } }],
        },
      ],
    },
    { id: 'vide', decor: 'panel', item: {}, x: 0, y: 0, w: 240, h: 160, said: { kind: 'panel' }, inside: [] },
  ]);
  const ecrites = aConteneurs.split('\n');
  const debut = ecrites.findIndex((l) => l.includes('<div id="vues"'));
  assert.deepEqual(ecrites.slice(debut, debut + 8), [
    '  <div id="vues" class="face-item vue-item decor decor-tabs sized" style="left: 220px; top: 40px; width: 270px; height: 300px" '
      + 'data-filaire=\'{"kind":"tabs","var":"écran","pages":[{"id":"mesures","title":"Mesures"},{"id":"reglages"}],"side":"left","fill":"blue"}\'>',
    '    <div id="recu" class="face-item vue-item" style="left: 12px; top: 12px; width: 120px" data-tab="mesures" data-filaire=\'{"kind":"field","var":"reçu"}\'></div>',
    '    <div id="note" class="face-item vue-item decor decor-label" style="left: 10px; top: 10px" data-tab="reglages"><div class="fd fd-text">Note</div></div>',
    '    <div id="dedans" class="face-item vue-item decor decor-panel sized" style="left: 10px; top: 40px; width: 240px; height: 120px" data-tab="reglages" '
      + 'data-filaire=\'{"kind":"panel","text":"Dedans"}\'>',
    '      <div id="vu" class="face-item vue-item" style="left: 10px; top: 10px; width: 200px" data-filaire=\'{"kind":"text","var":"vu"}\'></div>',
    '    </div>',
    '  </div>',
    '  <div id="vide" class="face-item vue-item decor decor-panel sized" style="left: 0px; top: 0px; width: 240px; height: 160px" data-filaire=\'{"kind":"panel"}\'></div>',
  ]);
  for (const texte of ['Un panneau, des onglets sont une boîte qui dit ce qu\'elle est', 'data-tab', '« filaire-tab »']) assert.ok(aConteneurs.includes(texte), texte);
  assert.equal(/<!--(?:(?!-->)[\s\S])*--(?!>)/.test(aConteneurs), false, 'un commentaire ne contient pas « -- »');
  assert.equal(aEcrans.includes('Un panneau, des onglets'), false);
  // Une fenêtre en plus : une boîte cachée, qui dit sa place et sa taille — la page ne lui en donne pas —, et ce qu'elle contient
  // écrit dans la sienne. Ce qui y mène, ce qui la ferme le dit d'un mot (data-goto), et porte son titre s'il n'a pas de texte.
  const fenetre = { id: 'Reglages', kind: 'popup', text: 'Réglages <1>', parent: '!main', x: 700, y: 20, w: 300, h: 180, at: [40, 60], modal: true };
  const aFenetres = pageOf([
    pose('ouvre', 'goto', { to: '#Reglages' }),
    pose('autre', 'goto', { to: '#Journal' }),
    pose('nulle', 'goto', { to: '#' }),
    {
      id: 'Reglages', decor: 'popup', item: fenetre, x: 700, y: 20, w: 300, h: 180, outside: true, said: saidOf(fenetre), inside: [
        { id: 'nom', item: {}, x: 10, y: 10, w: 160, h: 0, said: { kind: 'text', var: 'nom' } }, pose('finit', 'goto', { to: '!close' }),
      ],
    },
    { id: 'Journal', decor: 'popup', item: { id: 'Journal', kind: 'popup' }, x: 0, y: 0, w: 0, h: 0, said: { kind: 'popup' }, inside: [] },
  ]);
  const vues = aFenetres.split('\n').filter((l) => l.includes('<div id='));
  assert.deepEqual(vues.slice(1).map((l) => l.replace(/ class="[^"]*" style="[^"]*"/, '')), [
    '  <div id="ouvre"><button type="button" class="fd fd-goto" data-goto="#Reglages">Réglages &lt;1&gt;</button></div>',
    '  <div id="autre"><button type="button" class="fd fd-goto" data-goto="#Journal">Journal</button></div>',
    '  <div id="nulle"><button type="button" class="fd fd-goto" data-goto="#">Fenêtre</button></div>',
    '  <div id="Reglages" hidden data-filaire=\'{"kind":"popup","text":"Réglages &lt;1&gt;","parent":"!main","modal":true,"x":40,"y":60,"w":300,"h":180}\'>',
    '    <div id="nom" data-filaire=\'{"kind":"text","var":"nom"}\'></div>',
    '    <div id="finit"><button type="button" class="fd fd-goto" data-goto="!close">Fermer</button></div>',
    '  <div id="Journal" hidden data-filaire=\'{"kind":"popup"}\'></div>',
  ]);
  for (const texte of ['Une autre fenêtre est une boîte', 'filaire.open(name)', '« filaire-window »']) assert.ok(aFenetres.includes(texte), texte);
  assert.equal(/<!--(?:(?!-->)[\s\S])*--(?!>)/.test(aFenetres), false, 'un commentaire ne contient pas « -- »');
  assert.equal(aEcrans.includes('Une autre fenêtre'), false);
}

// --- La géométrie d'un dessin : une vue web, une face-avant ----------------------------------------------
{
  const { spread, readingOrder, aligned, sized, axisOf, stepOnGrid, arrangeGroups, arrangeItems, SIDES } = await import('../web/js/viewgeom.js');
  const r = (key, x, y, w, h) => ({ key, x, y, w, h });
  // Aligner : trois repères en X, trois en Y, sur le rectangle qui entoure les éléments. Seuls ceux qui bougent sont rendus.
  const trois = [r('a', 10, 40, 100, 20), r('b', 60, 10, 80, 40), r('c', 30, 90, 30, 60)];           // ils tiennent dans 10..140 × 10..150
  assert.deepEqual(SIDES.map(([side]) => side), ['left', 'center', 'right', 'top', 'middle', 'bottom']);
  assert.deepEqual(SIDES.map(([side]) => axisOf(side)), ['x', 'x', 'x', 'y', 'y', 'y']);
  assert.deepEqual(aligned(trois, 'left'), [['b', 10], ['c', 10]]);
  assert.deepEqual(aligned(trois, 'right'), [['a', 40], ['c', 110]]);
  assert.deepEqual(aligned(trois, 'center'), [['a', 25], ['b', 35], ['c', 60]]);                    // les centres sur la verticale 75
  assert.deepEqual(aligned(trois, 'top'), [['a', 10], ['c', 10]]);
  assert.deepEqual(aligned(trois, 'bottom'), [['a', 130], ['b', 110]]);
  assert.deepEqual(aligned(trois, 'middle'), [['a', 70], ['b', 60], ['c', 50]]);                    // les centres sur l'horizontale 80
  assert.deepEqual(aligned(aligned(trois, 'left').reduce((l, [key, x]) => l.map((e) => (e.key === key ? { ...e, x } : e)), trois), 'left'), []);   // déjà alignés
  assert.deepEqual(aligned([r('a', 0, 0, 11, 10), r('b', 0, 50, 20, 10)], 'center'), [['a', 5]]);   // un demi-pixel s'arrondit
  // Avec plusieurs éléments, le cadre de la fenêtre ne compte pas : c'est entre eux qu'ils s'alignent.
  assert.deepEqual(aligned(trois, 'left', { x: 0, y: 0, w: 640, h: 480 }), [['b', 10], ['c', 10]]);
  // Un seul : il se centre dans le cadre — la fenêtre —, et ne s'aligne sur aucun bord ; sans cadre, rien.
  const seul = [r('a', 10, 20, 120, 35)];
  assert.deepEqual(aligned(seul, 'center', { x: 0, y: 0, w: 640, h: 480 }), [['a', 260]]);
  assert.deepEqual(aligned(seul, 'middle', { x: 0, y: 0, w: 640, h: 480 }), [['a', 223]]);
  assert.deepEqual(aligned(seul, 'center', { x: 20, y: 10, w: 540, h: 420 }), [['a', 230]]);         // une zone qui ne part pas de zéro
  assert.deepEqual(aligned(seul, 'middle', { x: 20, y: 10, w: 540, h: 420 }), [['a', 203]]);
  assert.deepEqual(aligned([r('a', 260, 223, 120, 35)], 'center', { x: 0, y: 0, w: 640, h: 480 }), []);   // il y est déjà
  assert.deepEqual(['left', 'right', 'top', 'bottom'].map((side) => aligned(seul, side, { x: 0, y: 0, w: 640, h: 480 })), [[], [], [], []]);
  assert.deepEqual([aligned(seul, 'center'), aligned(seul, 'middle', null), aligned([], 'center', { x: 0, y: 0, w: 640, h: 480 })], [[], [], []]);
  assert.deepEqual(aligned([r('a', 0, 0, 800, 20)], 'center', { x: 0, y: 0, w: 640, h: 480 }), []);  // plus large que la fenêtre : jamais avant le bord
  // La même taille : la plus grande des éléments choisis ; il en faut deux.
  assert.deepEqual(sized(trois, 'w'), [['b', 100], ['c', 100]]);
  assert.deepEqual(sized(trois, 'h'), [['a', 60], ['b', 60]]);
  assert.deepEqual([sized(seul, 'w'), sized([], 'h'), sized([r('a', 0, 0, 50, 20), r('b', 9, 9, 50, 30)], 'w')], [[], [], []]);
  // Déplacer ce qu'on a rangé : un seul pas pour tout le groupe, celui qui mène son repère sur la grille. Un repère déjà
  // sur la grille avance du pas demandé ; un repère rangé au pixel (65) y vient — et ce qui le suit garde son écart.
  assert.deepEqual(stepOnGrid({ x: 40, y: 30 }, 10, 0, 10), [10, 0]);
  assert.deepEqual(stepOnGrid({ x: 65, y: 96 }, 10, 0, 10), [15, 4]);                                 // 65 + 10 -> 80 ; 96 -> 100
  assert.deepEqual(stepOnGrid({ x: 65, y: 96 }, 0, -20, 10), [5, -16]);                               // 65 -> 70 ; 96 - 20 -> 80
  assert.deepEqual(stepOnGrid({ x: 64, y: 13 }, -10, 10, 10), [-14, 7]);                              // 54 -> 50 ; 23 -> 20
  {
    const centres = [r('a', 25, 0, 100, 20), r('b', 35, 30, 80, 20), r('c', 60, 60, 30, 20)];        // centrés sur 75
    const [pas] = stepOnGrid(centres[1], 20, 0, 10);                                                  // on tire « b » de 20
    assert.deepEqual([pas, ...centres.map((e) => e.x + pas + e.w / 2)], [25, 100, 100, 100]);         // « b » à 60, les centres ensemble
  }
  // Les lignes des menus : leurs clés, leurs noms, ce qui est grisé d'après ce qui est choisi, et ce qu'elles font.
  const faits = [];
  const gestes = { align: (side) => faits.push('align ' + side), spread: (way) => faits.push('spread ' + way), size: (dim) => faits.push('size ' + dim) };
  const lignes = (chosen, key = 'm-view') => arrangeItems(chosen, gestes, key).map((l) => (l === '-' ? '-' : `${l.key}|${l.label}${l.disabled ? '|grisée' : ''}`));
  assert.deepEqual(lignes({ count: 3 }), ['m-view-align-left|À gauche', 'm-view-align-center|Centrer en X', 'm-view-align-right|À droite', '-',
    'm-view-align-top|En haut', 'm-view-align-middle|Centrer en Y', 'm-view-align-bottom|En bas', '-',
    'm-view-spread-h|Répartir en largeur', 'm-view-spread-v|Répartir en hauteur', '-', 'm-view-size-w|Même largeur', 'm-view-size-h|Même hauteur']);
  const grisees = (chosen) => arrangeItems(chosen, gestes, 'k').filter((l) => l !== '-' && l.disabled).map((l) => l.key.slice(2));
  assert.deepEqual(grisees({ count: 2 }), ['spread-h', 'spread-v']);                                  // répartir en veut trois
  assert.deepEqual(grisees({ count: 2, tall: 1 }), ['spread-h', 'spread-v', 'size-h']);               // un seul dont la hauteur se règle
  assert.deepEqual(grisees({ count: 3, tall: 0, framed: true }), ['size-h']);
  assert.equal(grisees({ count: 0, framed: true }).length, 10);
  assert.equal(grisees({ count: 1 }).length, 10);                                                     // un seul, sans fenêtre : rien à faire
  assert.deepEqual(lignes({ count: 1, framed: true }, 'fb').filter((l) => !l.endsWith('|grisée') && l !== '-'),
    ['fb-align-center|Centrer en X dans la fenêtre', 'fb-align-middle|Centrer en Y dans la fenêtre']);
  // Un élément seul, posé dans un panneau ou des onglets : il s'y centre, et la ligne le dit.
  assert.deepEqual(lignes({ count: 1, framed: true, held: true }, 'vc').filter((l) => !l.endsWith('|grisée') && l !== '-'),
    ['vc-align-center|Centrer en X dans son conteneur', 'vc-align-middle|Centrer en Y dans son conteneur']);
  const groupes = arrangeGroups({ count: 3 }, gestes, 'vw');
  assert.deepEqual([groupes.sides.length, groupes.spreads.length, groupes.sizes.length], [6, 2, 2]);
  for (const l of [groupes.sides[1], groupes.sides[5], groupes.spreads[1], groupes.sizes[0], groupes.sizes[1]]) l.action();
  assert.deepEqual(faits, ['align center', 'align bottom', 'spread v', 'size w', 'size h']);
  // Répartir : les deux du bout restent, les autres se rangent entre eux, le même vide entre voisins.
  assert.deepEqual(spread([r('a', 0, 0, 10, 10), r('b', 12, 0, 10, 10), r('c', 90, 0, 10, 10)], 'h'), [['b', 45]]);
  assert.deepEqual(spread([r('c', 0, 200, 10, 20), r('a', 0, 0, 10, 40), r('b', 0, 50, 10, 20), r('d', 0, 60, 10, 20)], 'v'), [['b', 80], ['d', 140]]);
  assert.deepEqual(spread([r('a', 0, 0, 10, 10), r('b', 45, 0, 10, 10), r('c', 90, 0, 10, 10)], 'h'), []);                 // déjà répartis
  assert.deepEqual(spread([r('a', 0, 0, 10, 10), r('b', 45, 0, 10, 10)], 'h'), []);                                         // il en faut trois
  assert.deepEqual(spread([r('a', 0, 0, 40, 10), r('b', 5, 0, 40, 10), r('c', 60, 0, 40, 10)], 'h'), [['b', 30]]);          // ils ne tiennent pas : même recouvrement
  // L'ordre de lecture : de haut en bas, de gauche à droite sur une ligne ; un cadre et les siens se suivent.
  const libres = [r('d', 200, 105, 80, 30), r('a', 10, 10, 80, 30), r('c', 10, 100, 80, 30), r('b', 200, 14, 80, 20)];
  assert.deepEqual(readingOrder(libres), ['a', 'b', 'c', 'd']);
  const gauche = r('G', 0, 0, 150, 300);
  const droite = r('D', 160, 0, 150, 300);
  const colonnes = [r('g2', 10, 100, 100, 30), r('d1', 170, 10, 100, 30), r('g1', 10, 10, 100, 30), r('d2', 170, 100, 100, 30), r('bas', 10, 320, 100, 30)];
  assert.deepEqual(readingOrder(colonnes), ['g1', 'd1', 'g2', 'd2', 'bas']);                         // sans cadre : ligne par ligne
  assert.deepEqual(readingOrder(colonnes, [droite, gauche]), ['g1', 'g2', 'd1', 'd2', 'bas']);       // avec : un cadre après l'autre
  const dedans = r('P', 5, 90, 140, 100);                                                             // un cadre dans un cadre tient sa place dans le grand
  assert.deepEqual(readingOrder([r('x', 10, 250, 50, 20), r('y', 10, 100, 50, 20), r('z', 10, 10, 50, 20)], [gauche, dedans]), ['z', 'y', 'x']);
  // À côté d'un cadre, des éléments libres se lisent de haut en bas, même en retrait ; un cadre vide ne compte pas.
  const cote = [r('g1', 10, 10, 100, 30), r('g2', 10, 100, 100, 30), r('haut', 240, 10, 60, 30), r('bas', 170, 100, 60, 30)];
  assert.deepEqual(readingOrder(cote, [gauche]), ['g1', 'g2', 'haut', 'bas']);
  assert.deepEqual(readingOrder(cote, [gauche, r('V', 165, 0, 20, 300)]), ['g1', 'g2', 'haut', 'bas']);
  assert.deepEqual(readingOrder([r('a', 0, 0, 40, 48), r('b', 100, 20, 40, 30), r('c', 200, 4, 40, 48)]), ['a', 'b', 'c']);   // une ligne, malgré ses écarts
  assert.deepEqual(readingOrder([]), []);
}

// --- L'échelle d'un élément gradué ----------------------------------------------------------------------
{
  const { numberOf, rangeOf, partOf, stepped, divisionsOf, ticksOf, tickText, COLORS, colorOf, zonesOf, zoneAt, stopsOf, SWEEP, angleOf, pointAt, arcPath, partAt } = await import('../web/js/scale.js');
  // Un nombre réglé, ou rien.
  assert.deepEqual([3, '2.5', ' -4 ', '', '  ', 'abc', NaN, Infinity, null, undefined, true].map(numberOf), [3, 2.5, -4, null, null, null, null, null, null, null, null]);
  // Les bornes : 0 et 100 d'office ; un bas au-dessus de 100 pousse le haut ; une échelle à l'envers ou sans étendue est plate.
  const r = (from, to) => ({ from, to, flat: !(to > from) });
  assert.deepEqual(rangeOf({}), r(0, 100));
  assert.deepEqual(rangeOf(), r(0, 100));
  assert.deepEqual(rangeOf({ min: 20 }), r(20, 100));
  assert.deepEqual(rangeOf({ min: 250 }), r(250, 350));
  assert.deepEqual(rangeOf({ min: '1', max: '4' }), r(1, 4));
  assert.deepEqual([rangeOf({ min: 5, max: 5 }).flat, rangeOf({ max: -10 }).flat, rangeOf({ min: -10, max: -5 }).flat], [true, true, false]);
  // La part de l'échelle : de 0 à 1, bornée ; rien ne se mesure sur une échelle plate.
  assert.deepEqual([27.5, -3, 80, '11', NaN, 'x'].map((v) => partOf(r(0, 55), v)), [0.5, 0, 1, 0.2, 0, 0]);
  assert.equal(partOf(r(5, 5), 5), 0);
  // Une valeur réglée : dans les bornes, à un pas compté depuis le bas, entière pour un entier, sans queue de flottant.
  assert.deepEqual([stepped(r(0, 10), 3.26, 0.5), stepped(r(0, 10), 99, 0.5), stepped(r(0, 10), -3, 1), stepped(r(0, 10), 3.6, 0, true)], [3.5, 10, 0, 4]);
  assert.deepEqual([stepped(r(1, 10), 4, 2), stepped(r(1, 10), 10, 2), stepped(r(0, 1), 0.1 + 0.2, 0), stepped(r(0, 1), 'x', 0)], [5, 10, 0.3, 0]);
  // Le nombre de divisions : un pas rond, des graduations qui en sont des multiples ; à défaut 4.
  const divisions = [[0, 100, 5], [0, 10, 5], [0, 1, 5], [0, 120, 6], [0, 60, 6], [20, 80, 6], [-50, 50, 4], [10, 35, 5], [3, 13, 5], [0, 55, 4], [0, 255, 4]];
  for (const [from, to, n] of divisions) assert.equal(divisionsOf(r(from, to)), n, `${from}..${to}`);
  // Entre des entiers, un pas est entier tant que l'échelle s'y prête : une division par unité jusqu'à dix, sinon la
  // première qui tombe sur des entiers ; une échelle qui ne se partage pas (23 est premier) garde ses quatre divisions.
  const entieres = [[0, 1, 1], [0, 2, 2], [0, 3, 3], [0, 4, 4], [0, 5, 5], [0, 6, 6], [0, 7, 7], [0, 8, 4], [0, 9, 9], [0, 10, 5], [1, 12, 4], [0, 15, 3], [0, 20, 4], [0, 23, 4],
    [0, 24, 4], [0, 55, 5], [0, 60, 6], [0, 100, 5], [0, 255, 5], [0, 1023, 3], [-50, 50, 4], [0, 0.5, 5], [0.5, 3.5, 6]];
  for (const [from, to, n] of entieres) assert.equal(divisionsOf(r(from, to), true), n, `entiers, ${from}..${to}`);
  // Les graduations : les deux bouts toujours, le haut à sa valeur exacte ; de petits traits entre les grands.
  const dites = (range, count, integer) => { const t = ticksOf(range, count, integer); return t.major.map((v) => tickText(v, t.step)).join(' '); };
  assert.equal(dites(r(0, 55)), '0 13.8 27.5 41.3 55');
  assert.equal(dites(r(0, 100)), '0 20 40 60 80 100');
  assert.equal(dites(r(0, 120)), '0 20 40 60 80 100 120');
  assert.equal(dites(r(-50, 50)), '-50 -25 0 25 50');
  assert.equal(dites(r(0, 1)), '0 0.2 0.4 0.6 0.8 1');
  assert.equal(dites(r(0, 120), 1), '0 120');
  assert.equal(dites(r(0, 120), 3), '0 40 80 120');
  assert.equal(dites(r(0, 120), 51), dites(r(0, 120)));
  assert.equal(dites(r(0, 120), 2.5), dites(r(0, 120)));
  assert.deepEqual([dites(r(0, 3), 0, true), dites(r(0, 3)), dites(r(0, 7), 0, true), dites(r(0, 255), 0, true), dites(r(0, 255))],
    ['0 1 2 3', '0 0.5 1 1.5 2 2.5 3', '0 1 2 3 4 5 6 7', '0 51 102 153 204 255', '0 63.8 127.5 191.3 255']);
  assert.equal(ticksOf(r(0, 0.3), 3).major[3], 0.3);
  assert.deepEqual(ticksOf(r(0, 55)).minor.length, 16);                                              // quatre petits traits entre deux grands
  assert.deepEqual(ticksOf(r(0, 100)).minor.slice(0, 4), [5, 10, 15, 25]);
  assert.deepEqual(ticksOf(r(0, 10), 0, true).minor, [1, 3, 5, 7, 9]);                               // entre des entiers : des entiers
  assert.deepEqual(ticksOf(r(0, 5), 0, true), { major: [0, 1, 2, 3, 4, 5], minor: [], step: 1 });    // aucun entre deux entiers qui se suivent
  assert.deepEqual(ticksOf(r(5, 5)), { major: [], minor: [], step: 0 });
  // Une graduation écrite : trois chiffres significatifs du pas, sans zéro de trop.
  assert.deepEqual([[13.75, 13.75], [41.25, 13.75], [20, 20], [0.2, 0.2], [1000, 250], [2.5, 2.5], [-0.0001, 1], [NaN, 1]].map(([v, step]) => tickText(v, step)),
    ['13.8', '41.3', '20', '0.2', '1000', '2.5', '0', '']);
  // Une couleur : un nom, « #rgb » ou « #rrggbb » ; rien d'autre.
  assert.deepEqual(Object.keys(COLORS), ['green', 'red', 'amber', 'blue']);
  assert.deepEqual(['green', 'red', '#c00', '#C00000', 'rouge', '#12', '#12345g', 'constructor', 12, null].map(colorOf), ['var(--t-bool)', 'var(--err)', '#c00', '#C00000', '', '', '', '', '', '']);
  // Les zones : rangées, bornées à l'échelle ; chacune va jusqu'à la suivante, la dernière jusqu'en haut.
  const rouge = COLORS.red;
  const orange = COLORS.amber;
  assert.deepEqual(zonesOf({ zones: [{ from: 45, color: 'red' }] }, r(0, 55)), [{ from: 45, to: 55, color: rouge }]);
  assert.deepEqual(zonesOf({ zones: [{ from: 45, color: 'red' }, { from: '30', color: 'amber' }] }, r(0, 55)), [{ from: 30, to: 45, color: orange }, { from: 45, to: 55, color: rouge }]);
  assert.deepEqual(zonesOf({ zones: [{ from: -10, color: '#123' }, { from: 60, color: 'red' }, { from: 20, color: 'rose' }, { from: 'x', color: 'red' }, null] }, r(0, 55)), [{ from: 0, to: 55, color: '#123' }]);
  assert.deepEqual(zonesOf({ zones: [{ from: 10, color: 'red' }, { from: 10, color: 'blue' }] }, r(0, 55)), [{ from: 10, to: 55, color: COLORS.blue }]);   // la dernière écrite
  assert.deepEqual([zonesOf({}, r(0, 55)), zonesOf({ zones: 'x' }, r(0, 55)), zonesOf({ zones: [{ from: 1, color: 'red' }] }, r(5, 5))], [[], [], []]);
  const deux = zonesOf({ zones: [{ from: 30, color: 'amber' }, { from: 45, color: 'red' }] }, r(0, 55));
  assert.deepEqual([10, 30, 44.9, 45, 99, NaN].map((v) => zoneAt(deux, v)), ['', orange, orange, rouge, rouge, '']);
  // Ce qui est rempli, peint par ses zones : chacune à sa place, ou fondues ; sous la première, la couleur de l'élément
  // (vide). Rien quand il n'y a pas de zone, ou que la valeur seule donne la couleur.
  const arrets = (paint, zones, range = r(0, 100)) => stopsOf({ paint }, zonesOf({ zones }, range), range).map((x) => `${x.at} ${x.color || '-'}`);
  const jeu = [{ from: 0, color: 'green' }, { from: 60, color: 'amber' }, { from: 85, color: 'red' }];
  const vert = COLORS.green;
  assert.deepEqual(arrets('zones', jeu), [`0 ${vert}`, `0.6 ${vert}`, `0.6 ${orange}`, `0.85 ${orange}`, `0.85 ${rouge}`, `1 ${rouge}`]);
  assert.deepEqual(arrets('blend', jeu), [`0 ${vert}`, `0.6 ${orange}`, `0.85 ${rouge}`, `1 ${rouge}`]);
  assert.deepEqual(arrets('zones', jeu.slice(1)), ['0 -', '0.6 -', `0.6 ${orange}`, `0.85 ${orange}`, `0.85 ${rouge}`, `1 ${rouge}`]);
  assert.deepEqual(arrets('blend', jeu.slice(1)), ['0 -', `0.6 ${orange}`, `0.85 ${rouge}`, `1 ${rouge}`]);
  assert.deepEqual(arrets('blend', [{ from: 50, color: 'red' }], r(-50, 150)), ['0 -', `0.5 ${rouge}`, `1 ${rouge}`]);
  assert.deepEqual([arrets('value', jeu), arrets(undefined, jeu), arrets('arc-en-ciel', jeu), arrets('zones', []), arrets('blend', jeu, r(5, 5)), stopsOf(null, deux, r(0, 55))], [[], [], [], [], [], []]);
  // Un cadran : 240° autour du haut ; un point, un arc, et la part que désigne un point autour du centre.
  assert.deepEqual([SWEEP, angleOf(0), angleOf(0.5), angleOf(1)], [240, -120, 0, 120]);
  const rond = ([x, y]) => [Math.round(x * 100) / 100, Math.round(y * 100) / 100];
  assert.deepEqual([rond(pointAt(100, 100, 50, 0)), rond(pointAt(100, 100, 50, 90)), rond(pointAt(100, 100, 50, -90)), rond(pointAt(100, 96, 86, -120))], [[100, 50], [150, 100], [50, 100], [25.52, 139]]);
  assert.equal(arcPath(100, 96, 86, -120, 120), 'M25.52 139A86 86 0 1 1 174.48 139');
  assert.equal(arcPath(100, 96, 86, -120, 0), 'M25.52 139A86 86 0 0 1 100 10');
  assert.deepEqual([[100, 0], [0, 100], [200, 100], [99, 200], [101, 200]].map(([x, y]) => partAt(100, 100, x, y)), [0.5, 0.125, 0.875, 0, 1]);
  assert.ok(Math.abs(partAt(100, 100, ...pointAt(100, 100, 40, angleOf(0.3))) - 0.3) < 1e-9);        // l'aller et le retour
}

// --- L'apparence et l'état réglés d'un élément ----------------------------------------------------------
// scale.js dit ce que les réglages d'un élément posent sur sa boîte : une classe par réglage, sa valeur dans une
// variable ; rien pour ce qui n'est pas un réglage. La feuille de style fait le reste (tests/test_ui_apparence.py).
{
  const { lookOf, fontOf, lightOf, LOOK_CLASSES, LOOK_VARS, FONTS, FAMILIES, COLORS } = await import('../web/js/scale.js');
  // Une police : un des trois noms qui ne désignent aucun fichier, ou des noms de polices du PC, la première qu'il a ;
  // celle de la fenêtre la remplace là où elle manque. Une famille de CSS s'écrit sans guillemets.
  assert.deepEqual(Object.keys(FONTS), ['sans', 'serif', 'mono']);
  assert.deepEqual(['sans', 'serif', 'mono'].map(fontOf), ['var(--font)', 'Georgia, "Times New Roman", Times, serif', 'var(--mono)']);
  assert.equal(fontOf('Segoe UI'), '"Segoe UI", var(--font)');
  assert.equal(fontOf(' Consolas ,  "Courier New", monospace '), '"Consolas", "Courier New", monospace, var(--font)');
  assert.equal(fontOf("'Trebuchet MS'"), '"Trebuchet MS", var(--font)');
  assert.equal(fontOf('Système-2 d.x_y'), '"Système-2 d.x_y", var(--font)');
  assert.ok(FAMILIES.includes('monospace') && fontOf('MONOSPACE') === 'monospace, var(--font)');
  // Ce qui est écrit là entre dans une feuille de style : rien qui puisse en sortir.
  for (const refusee of ['', '   ', ',', 'a"b', 'x; color: red', 'x) url(y', 'a\\b', '-x', 'x'.repeat(65), '<b>', 'var(--font)', 12, null, undefined, ['Arial']]) assert.equal(fontOf(refusee), '', String(refusee));
  // La clarté d'une couleur écrite : sa luminance relative, de 0 à 1.
  assert.deepEqual([lightOf('#000'), lightOf('#ffffff'), lightOf('#FFF')], [0, 1, 1]);
  assert.ok(Math.abs(lightOf('#808080') - 0.2159) < 1e-4 && Math.abs(lightOf('#c00') - 0.1283) < 1e-4);
  // Sans réglage, rien ; et rien pour ce qui n'est pas un objet.
  for (const rien of [{}, null, undefined, 'x', 12, { dimmed: 'oui', invisible: 1, bold: 'x', italic: 0, size: 'x', ink: 'rouge', labelInk: 12, fill: '#12', border: '', borderWidth: 'x', radius: null, font: 7 }]) {
    assert.deepEqual(lookOf(rien), { classes: [], vars: {}, off: false });
  }
  // L'état : grisé, invisible ; l'un ou l'autre, l'élément ne se règle pas.
  assert.deepEqual(lookOf({ dimmed: true }), { classes: ['fl-dimmed'], vars: {}, off: true });
  assert.deepEqual(lookOf({ invisible: true }), { classes: ['fl-invisible'], vars: {}, off: true });
  assert.deepEqual(lookOf({ dimmed: false, invisible: false }), { classes: [], vars: {}, off: false });
  // Les lettres. « Gras » se dit dans les deux sens : une forme aux lettres grasses d'office les perd à « faux ».
  assert.deepEqual(lookOf({ font: 'mono', size: 18, bold: true, italic: true, ink: 'blue', labelInk: '#c00' }), {
    classes: ['fl-font', 'fl-size', 'fl-bold', 'fl-italic', 'fl-ink', 'fl-label-ink'], off: false,
    vars: { '--fl-font': 'var(--mono)', '--fl-size': '18px', '--fl-ink': COLORS.blue, '--fl-label-ink': '#c00' } });
  assert.deepEqual(lookOf({ bold: false }).classes, ['fl-regular']);
  // Une taille, une épaisseur, un arrondi : des entiers dans leurs bornes ; hors d'elles, le réglage est ignoré.
  assert.deepEqual([5, 6, 17.6, '24', 400, 401].map((size) => lookOf({ size }).vars['--fl-size'] ?? null), [null, '6px', '18px', '24px', '400px', null]);
  assert.deepEqual([-1, 0, 20, 21].map((borderWidth) => lookOf({ borderWidth }).vars['--fl-edge-w'] ?? null), [null, '0px', '20px', null]);
  assert.deepEqual([-1, 0, 100, 101].map((radius) => lookOf({ radius }).vars['--fl-round'] ?? null), [null, '0px', '100px', null]);
  // Le fond et la bordure.
  assert.deepEqual(lookOf({ fill: '#fff3b0', border: 'red', borderWidth: 2, radius: 8 }), {
    classes: ['fl-fill', 'fl-on-light', 'fl-edge', 'fl-edge-w', 'fl-round'], off: false, vars: { '--fl-fill': '#fff3b0', '--fl-edge': COLORS.red, '--fl-edge-w': '2px', '--fl-round': '8px' } });
  // Sur un fond réglé, sans couleur de lettres, l'encre qui s'y lit : sombre sur un fond clair, claire sur un fond
  // sombre — la bascule est là où l'une se lit mieux que l'autre —, et sur une couleur nommée celle des couleurs.
  const encre = (fill, ink) => lookOf({ fill, ink }).classes.filter((c) => c.startsWith('fl-on-'));
  assert.deepEqual(['#ffffff', '#fff3b0', '#808080', '#767676', '#101820', '#000', 'green', 'amber'].map((fill) => encre(fill)),
    [['fl-on-light'], ['fl-on-light'], ['fl-on-light'], ['fl-on-dark'], ['fl-on-dark'], ['fl-on-dark'], ['fl-on-tint'], ['fl-on-tint']]);
  assert.deepEqual([encre('#fff3b0', 'red'), encre('green', '#000'), encre('#000', 'rouge')], [[], [], ['fl-on-dark']]);   // une encre réglée l'emporte ; une qui n'en est pas une, non
  // Un panneau sans fond — celui d'une vue, d'une face-avant : on voit au travers ; sans bordure non plus, rien ne coupe ce qu'il
  // contient. Une forme « sans fond » n'a pas de classe à elle : c'est son dessin qui le dit.
  assert.deepEqual([{ kind: 'panel' }, { decor: 'panel' }, { kind: 'shape' }].map((it) => lookOf({ ...it, hollow: true }).classes), [['fl-hollow'], ['fl-hollow'], []]);
  assert.deepEqual([0, 1].map((borderWidth) => lookOf({ kind: 'panel', hollow: true, borderWidth }).classes), [['fl-edge-w', 'fl-hollow', 'fl-open'], ['fl-edge-w', 'fl-hollow']]);
  // Tout ce que lookOf peut poser est dans les deux listes : qui pose une apparence retire ce qu'elle ne dit plus.
  const tout = [lookOf({ dimmed: true, invisible: true, font: 'serif', size: 12, bold: true, italic: true, ink: 'red', labelInk: 'red', fill: 'red', border: 'red', borderWidth: 1, radius: 1 }),
    lookOf({ bold: false, fill: '#fff' }), lookOf({ fill: '#000' }), lookOf({ fill: 'green' }), lookOf({ kind: 'panel', hollow: true, borderWidth: 0 })];
  assert.deepEqual([...new Set(tout.flatMap((l) => l.classes))].sort(), [...LOOK_CLASSES].sort());
  assert.deepEqual([...new Set(tout.flatMap((l) => Object.keys(l.vars)))].sort(), [...LOOK_VARS].sort());
}

// --- Une face-avant, comme l'éditeur la lit (web/js/doc.js) ----------------------------------------
{
  const { Doc, isItemName, idProblem } = await import('../web/js/doc.js');
  // Un nom d'élément, d'écran, d'onglet, d'entrée de menu : la règle du cœur (isItemName, src/view.cpp).
  assert.deepEqual(['a', 'Texte1', 'x-1_b', 'a'.repeat(40)].map(isItemName), [true, true, true, true]);
  assert.deepEqual(['', '1a', 'été', 'a b', '_a', 'a'.repeat(41), 'filaire', 'Filaire-x'].map(isItemName), [false, false, false, false, false, false, false, false]);
  assert.deepEqual([idProblem('Texte1', ['Cadre1']), idProblem('', [])], ['', 'Un élément a toujours un ID.']);
  assert.match(idProblem('deux mots', []), /^Un ID : une lettre, puis des lettres sans accent/);
  assert.equal(idProblem('Cadre1', ['Cadre1']), "Un autre élément a déjà l'ID « Cadre1 ».");
  // Des onglets : un nom qui ne convient pas, ou déjà pris, est écarté ; ce qui était posé dessus revient au premier.
  const pages = [{ id: 'mesures', title: 'Mesures' }, { id: '2x' }, { id: 'été' }, { id: 'filaire-page' }, { id: 'mesures', title: 'Encore' }, { id: '' }, 'x', { id: 'reglages', title: '' }];
  const lu = new Doc('Essai', 'Main', { panel: { items: [{ id: 'd1', kind: 'tabs', name: 'Onglets1', x: 0, y: 0, pages },
    { id: 'd2', kind: 'text', name: 'Texte1', in: 'd1', page: '2x', x: 0, y: 0 }, { id: 'd3', kind: 'text', name: 'Texte2', in: 'd1', page: 'reglages', x: 0, y: 0 }] } });
  assert.deepEqual(lu.panel[0].pages, [{ id: 'mesures', title: 'Mesures' }, { id: 'reglages' }]);
  assert.deepEqual(lu.panel.map((it) => [it.name, it.in ?? '', it.page ?? '']), [['Onglets1', '', ''], ['Texte1', 'd1', ''], ['Texte2', 'd1', 'reglages']]);
}

// --- Des chiffres à sept segments, une horloge ------------------------------------------------------------
// shapes.js calcule ce que dessinent un afficheur 7 segments et une horloge ; la fenêtre de bureau fait les mêmes calculs
// (tests/test_vue_bureau_indicateurs.py les compare).
{
  const { SEGMENTS, CELL, cellsOf, cellsWidth, unitRoom, clockFrame, clockOf } = await import('../web/js/shapes.js');
  const dit = (cells) => cells.map((c) => (c.colon ? ':' : (c.lit || '_') + (c.dot ? '.' : ''))).join(' ');
  const cases_ = (...a) => dit(cellsOf(...a));
  // Chaque chiffre : ses segments. Le point va à la case du chiffre qu'il suit ; sans chiffre avant lui, à une case à lui.
  assert.equal(cases_('0123456789'), 'abcdef bc abdeg abcdg bcfg acdfg acdefg abc abcdefg abcdfg');
  assert.equal(cases_('-12.50'), 'g bc abdeg. acdfg abcdef');
  assert.equal(cases_('.5'), '_. acdfg');
  // L'hexadécimal, le binaire : sans leur « 0x », leur « 0b » ni leurs « _ ». Une puissance de dix garde son E et son signe moins.
  assert.equal(cases_('0xBEEF'), 'cdefg adefg adefg aefg');
  assert.equal(cases_('-0x1A'), 'g bc abcefg');
  assert.equal(cases_('0b1100_1000'), cases_('11001000'));
  assert.equal(cases_('1.5e-7'), 'bc. acdfg adefg g abc');
  assert.equal(cases_('1e+21'), 'bc adefg abdeg bc');
  // Un nombre de cases : à droite, derrière des cases éteintes ou des zéros, le signe restant devant.
  assert.equal(cases_('42', 4), '_ _ bcfg abdeg');
  assert.equal(cases_('42', 4, true), 'abcdef abcdef bcfg abdeg');
  assert.equal(cases_('-42', 5, true), 'g abcdef abcdef bcfg abdeg');
  assert.equal(cases_('-42', 5), '_ _ g bcfg abdeg');
  assert.equal(cases_('42', 0, true), 'bcfg abdeg');                                        // sans nombre de cases, rien à remplir
  // Ce qui n'y tient pas, ce qui n'est pas un nombre : des tirets. Un nombre de cases hors de 1 à 16 ne compte pas.
  assert.equal(cases_('12345', 4), 'g g g g');
  assert.deepEqual(['NaN', '+∞', '−∞', '', 'abc xyz'].map((t) => cases_(t)), Array(5).fill('g g g'));
  assert.equal(cases_('NaN', 5), 'g g g g g');
  assert.deepEqual([17, -1, 2.5].map((n) => cases_('42', n)), Array(3).fill('bcfg abdeg'));
  assert.equal(cases_('12:34'), 'bc abdeg : abcdg bcfg');
  assert.equal(cases_('--:--:--'), 'g g : g g : g g');
  // Leur largeur : onze et demi par chiffre, cinq par deux-points, et ce dont le haut d'une case penche. Tout tient dedans.
  assert.ok(Math.abs(cellsWidth(cellsOf('00:00:00')) - (6 * 11.5 + 2 * 5 + 18 * 0.0875)) < 1e-9);
  assert.equal(unitRoom(''), 0);
  assert.ok(unitRoom('km/h') > unitRoom('V') && unitRoom('V') > 0);
  assert.equal(unitRoom('\u{1D6C0}'), unitRoom('V'));                            // un signe que JavaScript compte pour deux
  assert.deepEqual(Object.keys(SEGMENTS).join(''), 'abcdefg');
  const points = [...Object.values(SEGMENTS).flat(), [CELL.dot[0] + CELL.dotR, CELL.dot[1] + CELL.dotR]];
  assert.ok(points.every(([x, y]) => x >= 0 && x <= CELL.step && y >= 0 && y <= CELL.high));
  // Une heure, dans le fuseau du poste : l'angle de chaque aiguille, l'heure et la date écrites. Le premier du mois est le « 1er ».
  const fuseau = process.env.TZ;
  process.env.TZ = 'Europe/Paris';
  const midi = Date.UTC(2026, 11, 30, 14, 30, 15) / 1000;                                    // 15:30:15, à Paris
  assert.deepEqual(clockOf(midi), { hour: 105, minute: 181.5, second: 90, time: '15:30:15', date: 'mercredi 30 décembre 2026' });
  assert.equal(clockOf(midi + 0.9, false).time, '15:30');
  assert.equal(clockOf(Date.UTC(2027, 7, 1, 0, 0, 0) / 1000).date, 'dimanche 1er août 2027');
  assert.equal(clockOf(Date.UTC(2027, 7, 1, 0, 0, 0) / 1000).time, '02:00:00');              // l'heure d'été
  assert.equal(clockOf(-1).date, 'jeudi 1er janvier 1970');
  if (fuseau === undefined) delete process.env.TZ;
  else process.env.TZ = fuseau;
  // Pas d'heure : ce que vaut une variable que rien n'a encore écrite, ce qui n'est pas un nombre, ce qui sort du calendrier.
  assert.deepEqual([0, NaN, Infinity, '', null, undefined, 1e15, -1e12].map((v) => clockOf(v)), Array(8).fill(null));
  // Le dessin : plus large avec les secondes ou la date, plus haut avec la date.
  for (const cadran of ['hands', 'digits', 'seven']) {
    const [nu, date] = [clockFrame(cadran, true, false), clockFrame(cadran, true, true)];
    assert.ok(date.h > nu.h && date.w === nu.w && date.dateY < date.h, cadran);
    assert.ok(clockFrame(cadran, false, false).w <= nu.w, cadran);
  }
  assert.ok(Math.abs(clockFrame('seven').w - cellsWidth(cellsOf('00:00:00'))) < 1e-9);
}

// --- Le tableur d'une IHM ------------------------------------------------------------------------------
// table.js range une valeur en lignes et en colonnes, la rend une case ou une ligne changées, sans jamais toucher à celle
// qu'on lui donne, et lit ce qu'un autre tableur met au presse-papiers. Son dessin, son clavier et sa souris s'essaient
// dans la page (tests/test_ui_vue_tableur.py).
{
  const {
    tableKind, gridWidth, columnsOf, linesOf, cellOf, blankOf, freeKey, withCell, withNewLines, withoutLines, withMovedLines, withNewColumns, withoutColumns,
    withBlankCells, cellsText, parseCells, copyOf, readCell, pasteCells, changedCells, lineHeight, layoutOf, shownColumns, KEY_COLUMN, ONLY_COLUMN,
  } = await import('../web/js/table.js');
  const { setNamedTypes } = await import('../web/js/types.js');
  const projet = [{ kind: 'enum', name: 'Etat', values: [{ id: 'e1', name: 'Arrêt', value: 0 }, { id: 'e2', name: 'Marche', value: 1 }] }, { kind: 'class', name: 'Moteur' }];
  setNamedTypes(() => projet);
  // Un cluster « Voie » : un nom, une mesure et sa valeur de départ, un état, un cluster dans le cluster ; et un objet, qui
  // ne va sur aucune face-avant.
  const champs = {
    Voie: [{ id: 'f1', name: 'nom', type: 'string' }, { id: 'f2', name: 'mesure', type: 'f64', default: 1.5 }, { id: 'f3', name: 'état', type: 'Etat' },
      { id: 'f4', name: 'place', type: 'Point' }, { id: 'f5', name: 'objet', type: 'Moteur' }],
    Point: [{ id: 'f1', name: 'x', type: 'i32' }, { id: 'f2', name: 'y', type: 'i32', default: 7 }],
  };
  const fields = (name) => champs[name] || [];
  const noms = (type, value, props) => columnsOf(type, value, fields, props).map((c) => `${c.id}:${c.title}${c.hidden ? '-' : ''}`).join(' ');
  // Ce qui se range en lignes : un tableau, une grille, une matrice, un dictionnaire ; pas un scalaire, un texte, un
  // cluster seul, ni trois dimensions.
  assert.deepEqual(['Voie[]', 'f64[]', 'string[]', 'Etat[]', 'f64[][]', 'bool[][]', 'mat', 'dict<string,f64>', 'dict<i32,Voie>'].map(tableKind),
    ['records', 'list', 'list', 'list', 'grid', 'grid', 'grid', 'dict', 'dict']);
  assert.deepEqual(['f64', 'string', 'Voie', 'Etat', 'bool', 'f64[][][]', 'c64', 'image'].map(tableKind), ['', '', '', '', '', '', '', '']);

  // Les colonnes : les champs du cluster qui vont sur une face-avant ; une seule ; les rangs d'une grille ; la clé, puis la
  // valeur ou ses champs.
  assert.equal(noms('Voie[]', []), 'f1:nom f2:mesure f3:état f4:place');
  assert.equal(noms('f64[]', [1, 2]), `${ONLY_COLUMN}:Valeur`);
  assert.equal(noms('f64[][]', [[1], [1, 2, 3], []]), '0:0 1:1 2:2');
  assert.deepEqual([noms('mat', []), noms('f64[][]', null)], ['', '']);
  assert.equal(noms('dict<string,f64>', {}), `${KEY_COLUMN}:Clé ${ONLY_COLUMN}:Valeur`);
  assert.equal(noms('dict<i32,Voie>', {}), '@:Clé f1:nom f2:mesure f3:état f4:place');
  assert.deepEqual(columnsOf('dict<i32,f64>', {}, fields).map((c) => [c.type, c.at]), [['i32', 'key'], ['f64', 'self']]);
  assert.deepEqual([noms('f64', 1), noms('Inconnu[]', [])], ['', '']);
  // La fiche en règle l'ordre, le titre, la largeur, les décimales, si on les voit ; celles qu'elle ne nomme pas viennent
  // après ; ce qui n'est pas un réglage est ignoré.
  const cols = [{ id: 'f3', title: ' État ' }, { id: 'f1', w: 90, hidden: true }, { id: 'zz' }, null, { title: 'x' }, { id: 'f3', title: 'Deux fois' }];
  assert.equal(noms('Voie[]', [], { cols }), 'f3:Deux fois f1:nom- f2:mesure f4:place');
  assert.deepEqual(columnsOf('Voie[]', [], fields, { cols: [{ id: 'f1', w: 19 }, { id: 'f2', w: 80, digits: 3 }, { id: 'f3', w: '80', digits: 13 }], digits: 1 }).map((c) => [c.w, c.digits]),
    [[null, 1], [80, 3], [null, 1], [null, 1]]);
  // Une page écrite à la main peut nommer la colonne par son champ ; un identifiant l'emporte sur un nom.
  assert.equal(noms('Voie[]', [], { cols: [{ id: 'mesure', title: 'M' }, { id: 'f1', title: 'N' }] }), 'f2:M f1:N f3:état f4:place');
  assert.equal(columnsOf('Double[]', [], () => [{ id: 'a', name: 'b', type: 'f64' }, { id: 'b', name: 'c', type: 'f64' }], { cols: [{ id: 'b', title: 'X' }] }).map((c) => c.title).join(), 'X,b');
  // Une grille montre au moins les colonnes qu'on lui nomme, chacune à son rang.
  assert.equal(noms('f64[][]', [[1, 2]], { cols: [{ id: '2', title: 'Z' }, { id: '0', title: 'X' }] }), '0:X 1:1 2:Z');
  assert.deepEqual([gridWidth([[1, 2]], { cols: [{ id: '2' }] }), gridWidth([], { cols: [{ id: '01' }, { id: '1000' }, { id: '-1' }, { id: 'x' }] }), gridWidth(null)], [3, 0, 0]);

  // Les lignes et leurs cases : un champ que la ligne ne dit pas a sa valeur de départ ; une rangée plus courte n'a pas la
  // case. Les clés d'un dictionnaire se rangent comme dans le programme : les entières par leur valeur.
  const voies = [{ f1: 'A', f2: 2.5, f3: 'e2', f4: { f1: 1, f2: 2 } }, { f1: 'B' }];
  const [nom, mesure, etat, place] = columnsOf('Voie[]', voies, fields);
  assert.deepEqual([cellOf('Voie[]', voies[0], mesure), cellOf('Voie[]', voies[1], mesure), cellOf('Voie[]', voies[1], etat), cellOf('Voie[]', voies[1], place), cellOf('Voie[]', undefined, nom)],
    [2.5, 1.5, 'e1', { f1: 0, f2: 7 }, undefined]);
  const [, deuxieme] = columnsOf('f64[][]', [[1, 2]], fields);
  assert.deepEqual([[1, 2], [1], null].map((row) => cellOf('f64[][]', row, deuxieme)), [2, undefined, undefined]);
  assert.deepEqual(linesOf('dict<i32,f64>', { 10: 1, 9: 2, '-3': 3 }).map(([k]) => k), ['-3', '9', '10']);
  assert.deepEqual([linesOf('f64[]', null), linesOf('dict<string,f64>', null), linesOf('f64[]', [3, 4])], [[], [], [3, 4]]);
  assert.deepEqual([blankOf('f64', fields), blankOf('Etat', fields), blankOf('Voie', fields)], [0, 'e1', { f1: '', f2: 1.5, f3: 'e1', f4: { f1: 0, f2: 7 } }]);

  // Une case changée : la valeur d'avant ne bouge pas ; une ligne qui n'existe pas n'en a aucune.
  const gelees = Object.freeze(voies.map(Object.freeze));
  assert.deepEqual(withCell('Voie[]', gelees, 1, mesure, 9, fields), [voies[0], { f1: 'B', f2: 9, f3: 'e1', f4: { f1: 0, f2: 7 } }]);
  assert.deepEqual([withCell('Voie[]', gelees, 2, mesure, 9, fields), withCell('f64[]', [], 0, columnsOf('f64[]', [], fields)[0], 9, fields), voies[1]], [null, null, { f1: 'B' }]);
  // Dans une grille, la rangée se complète jusqu'à la case ; dans une matrice, toutes prennent la même longueur.
  const [, , troisieme] = columnsOf('f64[][]', [[1, 2, 3], [4]], fields);
  assert.deepEqual(withCell('f64[][]', Object.freeze([[1, 2, 3], [4]]), 1, troisieme, 6, fields), [[1, 2, 3], [4, 0, 6]]);
  assert.deepEqual(withCell('mat', [[1, 2], [3, 4]], 0, troisieme, 5, fields), [[1, 2, 5], [3, 4, 0]]);
  // Un dictionnaire : la valeur d'une clé, un champ de sa valeur ; une clé renommée, sauf si elle sert déjà.
  const [cle, valeur] = columnsOf('dict<string,f64>', {}, fields);
  const dico = Object.freeze({ b: 1, a: 2 });
  assert.deepEqual(withCell('dict<string,f64>', dico, 0, valeur, 5, fields), { b: 1, a: 5 });
  assert.deepEqual(withCell('dict<string,f64>', dico, 0, cle, 'c', fields), { b: 1, c: 2 });
  assert.deepEqual([withCell('dict<string,f64>', dico, 0, cle, 'b', fields), withCell('dict<string,f64>', dico, 0, cle, 'a', fields), withCell('dict<string,f64>', dico, 5, valeur, 1, fields)], [null, dico, null]);
  assert.deepEqual(withCell('dict<i32,Voie>', { 4: { f1: 'A' } }, 0, columnsOf('dict<i32,Voie>', {}, fields)[2], 8, fields), { 4: { f1: 'A', f2: 8, f3: 'e1', f4: { f1: 0, f2: 7 } } });

  // Des lignes ajoutées, retirées, déplacées.
  assert.deepEqual(withNewLines('f64[]', Object.freeze([1, 2]), 1, 2, fields), [1, 0, 0, 2]);
  assert.deepEqual([withNewLines('f64[]', null, 9, 1, fields), withNewLines('f64[][]', [[1, 2]], 0, 1, fields, 2), withNewLines('mat', [], 0, 1, fields, 0)], [[0], [[0, 0], [1, 2]], [[0]]]);
  assert.deepEqual(withNewLines('mat', [[1, 2]], 1, 1, fields, 3), [[1, 2, 0], [0, 0, 0]]);
  assert.deepEqual(withNewLines('Voie[]', [], 0, 1, fields), [{ f1: '', f2: 1.5, f3: 'e1', f4: { f1: 0, f2: 7 } }]);
  assert.deepEqual([withNewLines('dict<string,f64>', { clé: 1 }, 0, 2, fields), withNewLines('dict<i32,f64>', { 7: 1 }, 0, 1, fields), withNewLines('dict<string,f64>', null, 0, 0, fields)],
    [{ clé: 1, 'clé 2': 0, 'clé 3': 0 }, { 7: 1, 8: 0 }, {}]);
  assert.deepEqual([freeKey('dict<string,f64>', {}), freeKey('dict<i32,f64>', {}), freeKey('dict<i32,f64>', { '-5': 1 }), freeKey('dict<i32,f64>', { 2147483647: 1 })], ['clé', '0', '0', null]);
  assert.deepEqual([withoutLines('f64[]', [1, 2, 3, 4], 1, 2), withoutLines('dict<i32,f64>', { 10: 1, 9: 2, 1: 3 }, 1, 2)], [[1, 4], { 1: 3 }]);
  assert.deepEqual(withMovedLines('f64[]', Object.freeze([1, 2, 3, 4]), 1, 2, -1), [2, 3, 1, 4]);
  assert.deepEqual(withMovedLines('f64[]', [1, 2, 3, 4], 1, 2, 1), [1, 4, 2, 3]);
  assert.deepEqual([withMovedLines('f64[]', [1, 2], 0, 0, -1), withMovedLines('f64[]', [1, 2], 1, 1, 1), withMovedLines('dict<string,f64>', { a: 1, b: 2 }, 0, 0, 1)], [null, null, null]);
  // Des colonnes, dans une grille.
  assert.deepEqual([withNewColumns('f64[][]', [[1, 2], [3]], 2, 1, fields), withNewColumns('string[][]', [], 0, 1, fields), withoutColumns([[1, 2, 3], [4]], 0, 1)], [[[1, 2, 0], [3, 0, 0]], [['']], [[3], []]]);

  // Le presse-papiers : ce qu'Excel et LibreOffice y mettent, à l'aller et au retour. Des guillemets autour d'une case qui a
  // une tabulation, une fin de ligne ou un guillemet devant ; ceux du milieu d'un texte n'en veulent pas.
  assert.equal(cellsText([['a', '1,5'], ['b\tc', 'une\ndeux'], ['"x"', 'x"y']]), 'a\t1,5\r\n"b\tc"\t"une\ndeux"\r\n"""x"""\tx"y');
  for (const cases of [[['']], [['a', ''], ['', 'b']], [['b\tc', 'une\ndeux'], ['"x"', 'x"y']], [['', ''], ['', '']]]) assert.deepEqual(parseCells(cellsText(cases)), cases);
  assert.deepEqual([parseCells('a\tb\r\nc\td\r\n'), parseCells('1\n2\r3'), parseCells(''), parseCells('"a""b"\t"c" d\n"pas fermé\tx'), parseCells('a\n\nb')],
    [[['a', 'b'], ['c', 'd']], [['1'], ['2'], ['3']], [['']], [['a"b', 'c d'], ['"pas fermé', 'x']], [['a'], [''], ['b']]]);
  // Une case copiée l'est tout entière, à la virgule de l'ordinateur ; ce qu'on colle peut avoir des milliers espacés.
  assert.deepEqual([copyOf('f64', 0.1 + 0.2), copyOf('f64', 1234.5, true), copyOf('i32', 12, true), copyOf('string', 'l\'une\n'), copyOf('bool', true), copyOf('Etat', 'e2'), copyOf('f64', undefined), copyOf('Voie', {})],
    ['0.30000000000000004', '1234,5', '12', 'l\'une\n', 'vrai', 'Marche', '', '']);
  assert.deepEqual([readCell('f64', '1 234,5'), readCell('f64', '12\u202f345.25'), readCell('i32', '1\u00a0000'), readCell('Etat', 'Marche'), readCell('bool', 'faux'), readCell('bool', 'VRAI'), readCell('string', ' a b ')].map((x) => [x.ok, x.value]),
    [[true, 1234.5], [true, 12345.25], [true, 1000], [true, 'e2'], [true, false], [true, true], [true, ' a b ']]);
  assert.deepEqual([readCell('f64', 'abc').ok, readCell('Etat', 'Panne').ok, readCell('i32', '').ok], [false, false, false]);

  // Coller : à partir d'une case, sur ce qu'on voit. Une case refusée garde sa valeur et se compte ; des lignes s'ajoutent
  // quand le tableau peut grandir, sinon celles de trop se comptent.
  const collage = (type, value, r, c, texte, options) => pasteCells(type, value, r, c, parseCells(texte), columnsOf(type, value, fields, options?.props).filter((x) => !x.hidden), fields, options);
  const colle = (...quoi) => {
    const { put, ...reste } = collage(...quoi);
    assert.ok(Array.isArray(put));
    return reste;
  };
  assert.deepEqual(colle('f64[]', Object.freeze([1, 2]), 1, 0, '5\n6\n7', { grow: true }), { value: [1, 5, 6, 7], rows: 3, cols: 1, wrong: 0, more: 0 });
  assert.deepEqual(colle('f64[]', [1, 2], 1, 0, '5\n6\n7'), { value: [1, 5], rows: 1, cols: 1, wrong: 0, more: 2 });
  const collees = colle('Voie[]', voies, 0, 0, 'C\tabc\tMarche\t{1}\ttrop\nD\t3,5\tPanne', { grow: true });
  assert.deepEqual([collees.value.map((v) => [v.f1, v.f2, v.f3]), collees.rows, collees.cols, collees.wrong, voies[0].f1], [[['C', 2.5, 'e2'], ['D', 3.5, 'e1']], 2, 4, 3, 'A']);
  // Une grille s'élargit ; les colonnes cachées ne reçoivent rien.
  assert.deepEqual(colle('f64[][]', [[1, 2], [3, 4]], 1, 1, '8\t9', { grow: true }).value, [[1, 2, 0], [3, 8, 9]]);
  assert.deepEqual(colle('f64[][]', [[1, 2], [3, 4]], 1, 1, '8\t9'), { value: [[1, 2], [3, 8]], rows: 1, cols: 1, wrong: 0, more: 0 });
  assert.deepEqual(colle('f64[][]', [[1, 2, 3]], 0, 0, '7\t8', { props: { cols: [{ id: '1', hidden: true }] } }).value, [[7, 2, 8]]);
  // Un dictionnaire : une clé qu'il a déjà reçoit ses valeurs, une autre s'y ajoute ; sans sa colonne des clés, les lignes
  // de trop ne savent pas où aller.
  assert.deepEqual(colle('dict<string,f64>', { a: 1, b: 2 }, 0, 0, 'b\t20\nc\t30', { grow: true }), { value: { a: 1, b: 20, c: 30 }, rows: 2, cols: 2, wrong: 0, more: 0 });
  assert.deepEqual([colle('dict<string,f64>', { a: 1 }, 0, 0, 'c\t30'), colle('dict<i32,f64>', { 1: 1 }, 0, 0, 'x\t30', { grow: true }), colle('dict<string,f64>', { a: 1 }, 0, 1, '5\n6', { grow: true })].map((x) => [x.value, x.wrong, x.more]),
    [[{ a: 1 }, 0, 1], [{ 1: 1 }, 1, 0], [{ a: 5 }, 0, 1]]);
  // La colonne des clés n'est pas toujours la première : c'est elle qui dit où va la ligne collée.
  const cleAuBout = { grow: true, props: { cols: [{ id: '0' }, { id: '@' }] } };
  assert.deepEqual(colle('dict<string,f64>', { a: 1, b: 2 }, 0, 0, '20\tb\n30\tc\nx\ta', cleAuBout), { value: { a: 1, b: 20, c: 30 }, rows: 3, cols: 2, wrong: 1, more: 0 });
  assert.deepEqual(colle('dict<string,f64>', { a: 1, b: 2 }, 1, 1, 'c', cleAuBout), { value: { a: 1, b: 2, c: 0 }, rows: 1, cols: 1, wrong: 0, more: 0 });
  // Rien de changé : la même valeur, et non une copie. Beaucoup de lignes ne coûtent pas plus qu'une chacune : trois mille
  // clés prenaient vingt secondes quand chaque case recopiait le dictionnaire.
  const intacte = Object.freeze({ a: 1 });
  assert.equal(colle('dict<string,f64>', intacte, 0, 1, 'x').value, intacte);
  const beaucoup = colle('dict<string,f64>', {}, 0, 0, Array.from({ length: 3000 }, (_, k) => `clé ${k}\t${k}`).join('\n'), { grow: true });
  assert.deepEqual([Object.keys(beaucoup.value).length, beaucoup.value['clé 2999'], beaucoup.rows, beaucoup.wrong], [3000, 2999, 3000, 0]);
  // Vider des cases : chacune revient à la valeur de départ de son type, le reste ne bouge pas, ni la valeur d'avant.
  assert.deepEqual(withBlankCells('Voie[]', gelees, [[0, nom], [1, mesure]], fields).map((v) => [v.f1, v.f2]), [['', 2.5], ['B', 0]]);
  assert.deepEqual([withBlankCells('dict<string,f64>', dico, [[1, valeur]], fields), withBlankCells('f64[][]', Object.freeze([[1, 2], [3]]), [[0, columnsOf('f64[][]', [[1, 2]], fields)[1]]], fields)],
    [{ b: 0, a: 2 }, [[1, 0], [3]]]);

  // Ce qu'un réglage annonce (« case changée ») : les cases qu'il a touchées et qui ne valent plus ce qu'elles valaient, dans
  // l'ordre où elles se lisent. Le rang d'une colonne est celui du champ dans la valeur, et son nom celui du champ, quoi que
  // dise la fiche de leur ordre, de leur titre et de celles qu'on voit.
  const rangees = { cols: [{ id: 'f3', title: 'ÉTAT' }, { id: 'f1', hidden: true }, { id: 'f2' }] };
  const [etatDevant, , mesureEnsuite] = columnsOf('Voie[]', voies, fields, rangees);
  assert.deepEqual([etatDevant, mesureEnsuite].map((c) => [c.id, c.title, c.rank, c.name]), [['f3', 'ÉTAT', 2, 'état'], ['f2', 'mesure', 1, 'mesure']]);
  const reglees = [{ f1: 'A', f2: 2.5, f3: 'e1' }, { f1: 'B', f2: 1.5, f3: 'e2' }];
  assert.deepEqual(changedCells('Voie[]', voies, reglees, [[1, mesureEnsuite], [1, etatDevant], [0, etatDevant], [0, mesureEnsuite]]), [[0, 2, 'état'], [1, 2, 'état']]);
  assert.deepEqual([changedCells('Voie[]', voies, reglees, []), changedCells('f64[]', [1, 2], [1, 3], [[1, columnsOf('f64[]', [], fields)[0]]])], [[], [[1, 0, 'Valeur']]]);
  // « Pas un nombre » et l'infini sont deux valeurs ; −0 et 0, une seule ; 2 écrit « 2,0 » reste 2.
  const seule = columnsOf('f64[]', [], fields)[0];
  assert.deepEqual([[NaN, Infinity], [NaN, NaN], [-0, 0], [2, 2.0]].map(([a, b]) => changedCells('f64[]', [a], [b], [[0, seule]]).length), [1, 0, 0, 0]);
  // Un collage : chaque case qui change, et chaque case d'une ligne qu'il ajoute, même si elle vaut ce que vaut une case neuve.
  const colleEtDit = (type, value, r, c, texte, options) => changedCells(type, value, ...((x) => [x.value, x.put])(collage(type, value, r, c, texte, options)));
  assert.deepEqual(colleEtDit('f64[]', [1, 2], 0, 0, '1\n5\n0', { grow: true }), [[1, 0, 'Valeur'], [2, 0, 'Valeur']]);
  assert.deepEqual(colleEtDit('f64[][]', [[1, 2], [3, 4]], 1, 1, '4\t9', { grow: true }), [[1, 2, '2']]);
  assert.deepEqual(colleEtDit('Voie[]', voies, 0, 0, 'C\tabc\tMarche\nB\t3,5\tPanne', { grow: true }), [[0, 0, 'nom'], [1, 1, 'mesure']]);
  // Un dictionnaire range ses clés : le rang est celui d'après. Une clé neuve, une clé renommée sont une case changée ; la
  // valeur d'une clé renommée, non.
  assert.deepEqual(colleEtDit('dict<string,f64>', { a: 1, c: 2 }, 0, 0, 'c\t20\nb\t0\na\t1', { grow: true }), [[1, 0, 'Clé'], [1, 1, 'Valeur'], [2, 1, 'Valeur']]);
  assert.deepEqual(changedCells('dict<string,f64>', dico, withCell('dict<string,f64>', dico, 0, cle, 'c', fields), [['c', cle]]), [[1, 0, 'Clé']]);
  assert.deepEqual(changedCells('dict<string,f64>', dico, { b: 1 }, [['a', valeur]]), []);
  // Au-delà de mille, une seule, sans rang : « relisez tout ». La limite est celle du programme (panel_events.h).
  const suite = (n) => Array.from({ length: n }, (_, k) => k + 1).join('\n');
  assert.deepEqual([1000, 1001].map((n) => ((dites) => [dites.length, dites[0]])(colleEtDit('f64[]', [], 0, 0, suite(n), { grow: true }))), [[1000, [0, 0, 'Valeur']], [1, [-1, -1, '']]]);
  assert.match(lu('resources/panel_events.h'), /^constexpr std::size_t kEventMany = 1000;/m);

  // Les places : ce qui reste de la largeur se partage entre les colonnes qu'on n'a pas réglées, et se compte au pixel près.
  assert.deepEqual([lineHeight(), lineHeight({ size: 24 }), lineHeight({ size: 3 }), lineHeight({ size: 'x' })], [24, 39, 24, 24]);
  const trois = columnsOf('Voie[]', [], fields, { cols: [{ id: 'f1', w: 60 }] }).slice(0, 3);
  const large = layoutOf(trois, 401);
  assert.deepEqual([large.width, large.at[0], large.at[1].x, large.at[2].x + large.at[2].w], [401, { x: 0, w: 60 }, 60, 401]);
  const serre = layoutOf(trois, 100, { f2: 40 });
  assert.deepEqual([serre.at[0].w, serre.at[1].w, serre.at[2].w >= 80, serre.width === serre.at[2].x + serre.at[2].w], [60, 40, true, true]);
  assert.deepEqual(layoutOf([], 300), { at: [], width: 0 });
  const places = [{ x: 0, w: 50 }, { x: 50, w: 50 }, { x: 100, w: 50 }];
  assert.deepEqual([[0, 300], [0, 50], [50, 51], [49, 101], [150, 300]].map(([a, b]) => shownColumns(places, a, b)), [[0, 2], [0, 0], [1, 1], [0, 2], [0, -1]]);
  setNamedTypes(() => null);
}

// --- L'arbre d'une IHM ---------------------------------------------------------------------------------
// tree.js dit les branches d'un arbre — celles que dessine sa fiche, ou celles que donne un tableau de textes —, celles
// qu'il faut ouvrir pour en voir une, et les lignes qu'on voit. Son dessin, son clavier et sa souris s'essaient dans la
// page (tests/test_ui_vue_arbre.py).
{
  const { branchesOf, branchTitle, branchesFrom, chainTo, shownLines, lineStarting, TREE_DEPTH, PATH_DEPTH } = await import('../web/js/tree.js');
  const { firstBranches, formStart, allBranches } = await import('../web/js/treeedit.js');
  // « a(b c(d)) » : a contient b et c, qui contient d.
  const dit = (list, what = (b) => b.id) => list.map((b) => what(b) + (b.items.length ? `(${dit(b.items, what)})` : '')).join(' ');
  // Celles de la fiche : un nom chacune, qui ne sert qu'une fois — la première venue en lisant de haut en bas —, et huit
  // étages ; ce qui n'est pas une branche n'en est pas une.
  const fiche = { nodes: [{ id: 'a', title: ' Moteur ', open: true, items: [{ id: 'b' }, { id: 'c', items: [{ id: 'd' }, { id: 'a' }] }] }, { id: 'b', title: 'Redite' }, { title: 'Sans nom' }, null, { id: '' }, { id: 7 }, { id: 'e', items: 'x' }] };
  assert.equal(dit(branchesOf(fiche)), 'a(b c(d)) e');
  assert.equal(dit(branchesOf(fiche), branchTitle), 'Moteur(b c(d)) e');
  assert.deepEqual([branchesOf({}), branchesOf(null), branchesOf({ nodes: {} })], [[], [], []]);
  const profonde = (n) => (n ? [{ id: 'n' + n, items: profonde(n - 1) }] : []);
  assert.equal(dit(branchesOf({ nodes: profonde(TREE_DEPTH + 2) })), 'n10(n9(n8(n7(n6(n5(n4(n3)))))))');
  // Celles d'un tableau de textes : un chemin par branche, dont le nom est le texte tel qu'il est écrit. Une branche que
  // rien ne nomme et qui en contient a son chemin pour nom ; l'ordre est celui où le tableau les nomme d'abord.
  const donnees = branchesFrom(['Moteur/Vitesse', ' Pompe / Débit ', 'Moteur', 'Moteur/Couple', 'Moteur/Vitesse', '', ' / ', 'Pompe//Débit', 7, null], '');
  assert.equal(dit(donnees, (b) => `${b.title}=${b.id}`), 'Moteur=Moteur(Vitesse=Moteur/Vitesse Couple=Moteur/Couple) Pompe=Pompe(Débit= Pompe / Débit ) 7=7');
  assert.equal(dit(branchesFrom(['a.b', 'a/b', 'constructor', '__proto__.x'], '.')), 'a(a.b) a/b constructor __proto__(__proto__.x)');
  assert.deepEqual([branchesFrom(null, '/'), branchesFrom('Moteur', '/')], [[], []]);
  // Un texte qui n'est pas un chemin : son dernier morceau garde la suite, et son nom reste le texte entier.
  const long = 'x/'.repeat(20000) + 'y';
  let fond = branchesFrom([long], '/');
  let etages = 0;
  for (; fond.length; fond = fond[0].items) {
    etages++;
    if (!fond[0].items.length) assert.deepEqual([fond[0].id === long, fond[0].title.endsWith('/x/y')], [true, true]);
  }
  assert.equal(etages, PATH_DEPTH);
  // Ce qu'il faut ouvrir pour voir une branche, elle comprise.
  const branches = branchesOf(fiche);
  assert.deepEqual(['a', 'd', 'e', 'zz', '', null].map((id) => chainTo(branches, id).map((b) => b.id).join('>')), ['a', 'a>c>d', 'e', '', '', '']);
  // Les lignes qu'on voit : chacune avec son étage, la ligne qui la contient et son rang parmi ses voisines.
  const vues = (open) => shownLines(branches, (b) => open.includes(b.id)).map((x) => `${x.b.id}:${x.level}:${x.parent}:${x.rank}/${x.count}${x.open ? '+' : ''}`).join(' ');
  assert.equal(vues([]), 'a:1:-1:1/2 e:1:-1:2/2');
  assert.equal(vues(['a', 'c', 'e']), 'a:1:-1:1/2+ b:2:0:1/2 c:2:0:2/2+ d:3:2:1/1 e:1:-1:2/2');   // « e » ne contient rien : elle ne s'ouvre pas
  assert.equal(vues(['c']), 'a:1:-1:1/2 e:1:-1:2/2');
  // La branche que cherche une frappe, en rond, sans regarder ni les accents ni les majuscules.
  const lignes = shownLines(branchesFrom(['Débit', 'Pression', 'débitmètre', 'Écart'], '/'), () => false);
  assert.deepEqual([[0, 'd'], [1, 'D'], [3, 'déb'], [0, 'debitm'], [0, 'e'], [0, 'x'], [-1, 'p']].map(([from, letters]) => lineStarting(lignes, from, letters)), [0, 2, 0, 2, 3, -1, 1]);
  assert.equal(lineStarting([], 0, 'a'), -1);
  // La fiche les lit à plat ; un élément qui devient un arbre a ses premières branches, sauf s'il en a, ou une variable qui
  // les donne.
  assert.deepEqual(allBranches(branches).map((x) => [x.b.id, x.level, x.k, x.up?.b.id ?? '']), [['a', 1, 0, ''], ['b', 2, 0, 'a'], ['c', 2, 1, 'a'], ['d', 3, 0, 'c'], ['e', 1, 1, '']]);
  assert.equal(dit(branchesOf({ nodes: firstBranches() })), 'branche1(branche2)');
  assert.deepEqual([formStart('tree', {}), formStart('tree', fiche), formStart('tree', { more: ['v1'] }), formStart('tree', { nodes: [{ title: 'x' }] }), formStart('text', {})], [{ nodes: firstBranches() }, {}, {}, { nodes: firstBranches() }, {}]);
}

// --- Les fichiers du disque, dans une IHM ----------------------------------------------------------------
// files.js dit ce qu'un champ de texte fait choisir, les sortes de fichiers d'un réglage, ce qu'on voit d'un dossier et les étapes de
// son chemin ; les sortes et l'ordre des noms sont ceux de disk_transport.cpp (tests/test_disk_transport.py les compare).
{
  const { kindsOf, kindsTest, wishOf, pathOfVariable, rowsOf, pathIn, stepsOf, straightPath, columnsFor, rowStarting, sampleDisk, programDisk, choosePath } = await import('../web/js/files.js');
  const { patternsText } = await import('../web/js/paths.js');
  const sortes = (text) => kindsOf(text).map((k) => `${k.name} = ${k.patterns.join(' ')}`).join(', ');
  assert.deepEqual(['*.csv;*.txt', 'Mesures|*.csv; *.txt |Images|*.png', 'Mesures|*.csv|*.png', '|*.csv', ' ; ', 'Mesures|', '', null].map(sortes),
    ['*.csv;*.txt = *.csv *.txt', 'Mesures = *.csv *.txt, Images = *.png', 'Mesures = *.csv, *.png = *.png', '*.csv = *.csv', '', '', '', '']);
  const convient = kindsTest(kindsOf('Mesures|*.csv|Essais|essai ?.txt'));
  assert.deepEqual(['a.csv', 'A.CSV', 'essai 1.txt', 'essai 10.txt', 'a.csv.bak', 'csv'].map(convient), [true, true, true, false, false, false]);
  assert.equal(kindsTest([])('tout'), true);
  // Des sortes écrites comme on les pense.
  assert.deepEqual(['csv, txt', '.csv;txt', '*.csv', 'Mesures|csv|Réglages|config.ini, bak', '*', 'config.ini', 'essai ?.txt', ' ', 'Mesures|'].map(patternsText),
    ['*.csv;*.txt', '*.csv;*.txt', '*.csv', 'Mesures|*.csv|Réglages|config.ini;*.bak', '*', 'config.ini', 'essai ?.txt', '', 'Mesures|']);

  // Ce qu'un champ fait choisir : ce que dit sa fiche, sinon ce qu'attend le diagramme.
  const attend = { kind: 'save', files: ['Images|*.png', '*.csv'] };
  const dit = (props, path) => { const w = wishOf(props, path); return w && `${w.kind} ${w.files}`; };
  assert.deepEqual([[{}, null], [{}, attend], [{ files: '*.txt' }, attend], [{ browse: 'open' }, null], [{ browse: 'open' }, attend], [{ browse: 'folder' }, attend], [{ browse: 'none' }, attend],
    [{ lines: 3 }, attend], [{ lines: 1 }, attend], [{ browse: 'ailleurs' }, null], [{ files: '*.txt' }, null]].map(([props, path]) => dit(props, path)),
  [null, 'save Images|*.png|*.csv', 'save *.txt', 'open ', 'open Images|*.png|*.csv', 'folder ', null, null, 'save Images|*.png|*.csv', null, null]);
  assert.deepEqual([null, {}, { path: 'rien' }, { path: 'open' }, { path: 'any', files: ['*.csv'] }].map(pathOfVariable), [null, null, null, { kind: 'open', files: [] }, { kind: 'any', files: ['*.csv'] }]);

  // Ce qu'on voit d'un dossier : ses dossiers, puis ses fichiers, dans l'ordre des noms.
  const fichier = (name) => ({ name, size: 1, mtime: 0 });
  const contenu = { dirs: ['zèbre', 'Archives', 'essai 10', 'essai 2'].map((name) => ({ name, mtime: 0 })), files: ['b.csv', 'Été.txt', 'a 10.csv', 'a 9.csv', 'A 9.csv', 'étage.csv'].map(fichier) };
  const noms = (kinds, folders) => rowsOf(contenu, kindsOf(kinds), folders).map((r) => r.name + (r.dir ? '/' : '')).join(' | ');
  assert.equal(noms('', false), 'Archives/ | essai 2/ | essai 10/ | zèbre/ | A 9.csv | a 9.csv | a 10.csv | b.csv | étage.csv | Été.txt');
  assert.equal(noms('*.txt', false), 'Archives/ | essai 2/ | essai 10/ | zèbre/ | Été.txt');
  assert.equal(noms('*.txt', true), 'Archives/ | essai 2/ | essai 10/ | zèbre/');
  assert.deepEqual(rowsOf(null, [], false), []);
  assert.deepEqual([['/mes', 'a', '/'], ['/', 'a', '/'], ['C:\\', 'a', '\\'], ['', 'C:', '\\'], ['', 'C:\\', '\\']].map((x) => pathIn(...x)), ['/mes/a', '/a', 'C:\\a', 'C:\\', 'C:\\']);

  // Les étapes d'un chemin : depuis la racine, ou l'ordinateur sous Windows ; depuis le dossier dont on ne sort pas.
  const etapes = (...x) => stepsOf(...x).map((e) => `${e.name}=${e.path}`).join(' ');
  assert.equal(etapes('/a/b', '/'), '/=/ a=/a b=/a/b');
  assert.equal(etapes('C:\\a', '\\'), 'Ce PC= C:=C:\\ a=C:\\a');
  assert.equal(etapes('', '\\'), 'Ce PC=');
  assert.equal(etapes('/a/b/c', '/', '/a/b'), 'b=/a/b c=/a/b/c');
  assert.equal(etapes('/a/b', '/', '/a/b'), 'b=/a/b');
  // Ce que vaut un chemin écrit par le diagramme.
  assert.deepEqual(['/a/./b/../c/', '/a/..', '/../a', '/'].map((p) => straightPath(p, '/')), ['/a/c', '/', '/a', '/']);
  assert.deepEqual(['C:/a\\b\\..\\c', 'C:\\', 'c:/', '//serveur/part/a/../b'].map((p) => straightPath(p, '\\')), ['C:\\a\\c', 'C:\\', 'c:\\', '\\\\serveur\\part\\b']);
  // Les colonnes que la largeur laisse voir, la ligne que cherche une frappe.
  assert.deepEqual([16.9, 17, 24.9, 25].map(columnsFor), [{ size: false, date: false }, { size: true, date: false }, { size: true, date: false }, { size: true, date: true }]);
  const vues = ['Archives', 'Réglages', 'été.txt', 'essai.csv'].map(fichier);
  assert.deepEqual([[0, 'r'], [0, 'e'], [3, 'E'], [0, 'ess'], [3, 'a'], [-1, 'A'], [0, 'x']].map(([from, letters]) => rowStarting(vues, from, letters)), [1, 2, 3, 3, 0, 0, -1]);
  assert.equal(rowStarting([], 0, 'a'), -1);

  // Le disque d'exemple d'un canevas et d'un aperçu.
  const disque = sampleDisk();
  const lu = async (path, d = disque) => { const l = await d.list(path); return `${l.path} (${l.parent}) ${l.file || ''}: ${l.dirs.map((x) => x.name)} ${l.files.length}`; };
  assert.deepEqual([await lu('.'), await lu('semaine 3'), await lu('Archives'), await lu('C:/mesures/notes.txt'), await lu('C:\\'), await lu('')],
    ['C:\\Mesures (C:\\) : Archives,Réglages 5', 'C:\\Mesures\\semaine 3 (C:\\Mesures) : Archives,Réglages 5', 'C:\\Mesures\\Archives (C:\\Mesures) :  5', 'C:\\mesures (C:\\) notes.txt: Archives,Réglages 5',
      'C:\\ () : Mesures 0', ' () : C: 0']);
  assert.deepEqual([(await disque.list('.', { stamp: 'exemple' })).same, (await disque.places()).box], [true, false]);
  assert.equal((await sampleDisk({ files: 'Modèles|*.step' }).list('.')).files.at(-1).name, 'exemple.step');   // une sorte dont il n'a rien

  // Le disque que le programme montre à sa page : d'où partir ne se demande qu'une fois ; sa boîte répond quand on y a choisi.
  const demandes = [];
  let suite = [];
  const programme = programDisk(async (...x) => { demandes.push(x); return suite.shift(); });
  suite = [{ ok: false, error: 'pas encore' }, { ok: true, places: [], sep: '\\', here: 'C:\\a', box: true }];
  await assert.rejects(programme.places(), /pas encore/);
  assert.equal((await programme.places()).here, 'C:\\a');
  await programme.places();
  assert.deepEqual(demandes.splice(0), [['/places', {}], ['/places', {}]]);
  suite = [{ ok: true }];
  await programme.list('C:\\a', { stamp: '7' });
  assert.deepEqual(demandes.splice(0), [['/files', { path: 'C:\\a', stamp: '7' }]]);
  const choix = (...reponses) => { suite = reponses; return choosePath(programme, { kind: 'open', files: '*.csv' }, 'a.csv'); };
  assert.equal(await choix({ ok: true, ticket: 3 }, { ok: true, ticket: 3 }, { ok: true, done: true, path: 'C:\\b.csv' }), 'C:\\b.csv');
  assert.deepEqual(demandes.splice(0), [['/browse', { kind: 'open', files: '*.csv', title: 'Choisir un fichier', value: 'a.csv' }], ['/browse', { ticket: 3 }], ['/browse', { ticket: 3 }]]);
  assert.equal(await choix({ ok: true, ticket: 4 }, { ok: true, done: true }), null);                           // refermée
  await assert.rejects(choix({ ok: false, error: 'une boîte est déjà ouverte' }), /déjà ouverte/);
  await assert.rejects(choix({ ok: true, ticket: 5 }, { ok: false, error: 'cette boîte n\'est plus là' }), /plus là/);
}

// --- Les traits, les formes et les cadres d'une IHM --------------------------------------------------------
// decor.js dit ce qu'un réglage vaut, où passent un trait, un contour, un relief, et ce qu'un cadre garde de son dessin d'avant.
{
  const { reliefOf, dashOf, thickOf, rimOf, figureOf, turnOf, turns, cornersOf, outlineOf, shrink, lightOn, facetsOf, piecesOf, lineOf, headOf, drawnSize, turnedLine, strokesOf, rimPieces,
    halvesOf, drawnFrame, isDrawn } = await import('../web/js/decor.js');
  const rond = (x) => (Array.isArray(x) ? x.map(rond) : typeof x === 'number' ? Math.round(x * 1000) / 1000 + 0 : x);
  const egal = (vu, attendu, dit) => assert.deepEqual(rond(vu), attendu, dit);
  // Un réglage qui n'est pas de la table ne compte pas ; ce qui est en relief est plein, une flèche est à plat.
  assert.deepEqual([{}, { relief: 'raised' }, { relief: 'creux' }, { relief: 'raised', ends: 'end' }, { relief: 'etched', ends: 'none' }].map(reliefOf), ['flat', 'raised', 'flat', 'flat', 'etched']);
  assert.deepEqual([{}, { dash: 'dot' }, { dash: 'zigzag' }, { dash: 'dot', relief: 'raised' }].map(dashOf), ['solid', 'dot', 'solid', 'solid']);
  assert.deepEqual([{}, { figure: 'arrow' }, { figure: 'étoile' }].map(figureOf), ['rect', 'arrow', 'rect']);
  assert.deepEqual([{}, { figure: 'arrow' }, { figure: 'arrow', turn: 'up' }, { figure: 'triangle', turn: 'nord' }].map(turnOf), ['up', 'right', 'up', 'up']);
  assert.deepEqual(['rect', 'ellipse', 'triangle', 'diamond', 'hexagon', 'arrow'].filter(turns), ['triangle', 'arrow']);
  // Une épaisseur : deux pixels d'office pour un trait, un pour une bordure ; un relief en veut deux, un trait double trois ;
  // zéro ne borde rien, quoi qu'on demande d'autre.
  assert.deepEqual([{}, { thick: 5 }, { thick: '7' }, { thick: 0 }, { thick: 61 }, { thick: 1, dash: 'double' }, { thick: 1, relief: 'etched' }].map(thickOf), [2, 5, 7, 2, 2, 3, 2]);
  assert.deepEqual([{}, { borderWidth: 4 }, { borderWidth: 0 }, { borderWidth: 0, relief: 'raised' }, { relief: 'raised' }, { dash: 'double' }, { borderWidth: 99 }].map(rimOf), [1, 4, 0, 0, 2, 3, 1]);
  // Les coins : dans le sens des aiguilles d'une montre, dans leur boîte ; un sens tourne la pointe, pas la boîte.
  assert.deepEqual(cornersOf('triangle', 'up', 100, 60), [[50, 0], [100, 60], [0, 60]]);
  assert.deepEqual(cornersOf('triangle', 'right', 100, 60), [[100, 30], [0, 60], [0, 0]]);
  assert.deepEqual(cornersOf('triangle', 'down', 100, 60), [[50, 60], [0, 0], [100, 0]]);
  assert.deepEqual(cornersOf('triangle', 'left', 100, 60), [[0, 30], [100, 0], [100, 60]]);
  assert.deepEqual([cornersOf('diamond', 'up', 80, 40), cornersOf('hexagon', 'up', 80, 40)], [[[40, 0], [80, 20], [40, 40], [0, 20]], [[20, 0], [60, 0], [80, 20], [60, 40], [20, 40], [0, 20]]]);
  egal(cornersOf('arrow', 'right', 100, 40), [[100, 20], [76, 40], [76, 29.6], [0, 29.6], [0, 10.4], [76, 10.4], [76, 0]]);
  const aire = (points) => points.reduce((a, [x, y], k) => { const [u, v] = points[(k + 1) % points.length]; return a + (x * v - u * y) / 2; }, 0);
  for (const figure of ['rect', 'ellipse', 'triangle', 'diamond', 'hexagon', 'arrow']) {
    for (const turn of ['up', 'right', 'down', 'left']) {
      const points = outlineOf(figure, turn, 90, 50, 8);
      assert.ok(aire(points) > 0, `${figure} ${turn} : dans le sens des aiguilles d'une montre`);
      assert.ok(points.every(([x, y]) => x > -1e-9 && y > -1e-9 && x < 90 + 1e-9 && y < 50 + 1e-9), `${figure} ${turn} : dans sa boîte`);
    }
  }
  // Un contour rentré : chaque côté avance d'autant, les coins restent des coins ; un rayon ne dépasse pas la moitié du petit côté.
  assert.deepEqual(outlineOf('rect', 'up', 40, 20, 0, 3), [[3, 3], [37, 3], [37, 17], [3, 17]]);
  egal(shrink([[0, 0], [40, 0], [40, 20], [0, 20]], 3), [[3, 3], [37, 3], [37, 17], [3, 17]]);
  egal(shrink([[0, 0], [30, 40], [0, 40]], 5), [[5, 15], [20, 35], [5, 35]], 'chaque côté à 5 px du sien');
  assert.equal(outlineOf('rect', 'up', 40, 20, 6).length, 52);
  egal([0, 12].map((k) => outlineOf('rect', 'up', 40, 20, 8, 3)[k]), [[3, 8], [8, 3]], 'rentré, un coin arrondi garde son centre');
  const arrondi = outlineOf('rect', 'up', 40, 20, 100);
  assert.ok(Math.min(...arrondi.map(([x]) => x)) >= -1e-9 && arrondi.some(([x, y]) => Math.abs(x) < 1e-9 && Math.abs(y - 10) < 1e-9), 'un rayon trop grand fait deux demi-cercles');
  const ovale = outlineOf('ellipse', 'up', 40, 20);
  assert.ok(ovale.length === 96 && ovale.every(([x, y]) => Math.abs(((x - 20) / 20) ** 2 + ((y - 10) / 10) ** 2 - 1) < 1e-9));
  // La lumière vient d'en haut à gauche ; un creux la prend à l'envers. Un rectangle a deux facettes : le bord du haut et celui de
  // gauche, puis les deux autres.
  assert.deepEqual([[0, 0, 9, 0], [9, 0, 9, 9], [9, 9, 0, 9], [0, 9, 0, 0], [0, 0, 9, 9], [0, 9, 9, 0]].map(([a, b, c, d]) => lightOn([a, b], [c, d])), [1, -1, -1, 1, 0, 1]);
  const [dehors, dedans] = [outlineOf('rect', 'up', 40, 20), outlineOf('rect', 'up', 40, 20, 0, 4)];
  assert.deepEqual(facetsOf(dehors, dedans), [{ light: -1, points: [[40, 0], [40, 20], [0, 20], [4, 16], [36, 16], [36, 4]] }, { light: 1, points: [[0, 20], [0, 0], [40, 0], [36, 4], [4, 4], [4, 16]] }]);
  assert.deepEqual(facetsOf(dehors, dedans, true).map((f) => f.light), [1, -1]);
  const rondes = facetsOf(outlineOf('ellipse', 'up', 60, 60), outlineOf('ellipse', 'up', 60, 60, 0, 5));
  assert.ok(rondes.length === 32 && new Set(rondes.map((f) => f.light)).size === 17 && Math.abs(rondes.reduce((a, f) => a + aire(f.points), 0) - aire(outlineOf('ellipse', 'up', 60, 60)) + aire(outlineOf('ellipse', 'up', 60, 60, 0, 5))) < 1e-6, `${rondes.length} facettes`);
  // Des tirets, des points : un morceau entier à chaque bout, l'écart s'étire ; trop court, un seul morceau.
  egal(piecesOf('dash', 4, 100), [[0, 12], [22, 34], [44, 56], [66, 78], [88, 100]]);
  egal(piecesOf('dot', 4, 34), [[0, 0], [8.5, 8.5], [17, 17], [25.5, 25.5], [34, 34]]);
  egal(piecesOf('dashdot', 4, 100), [[0, 12], [18.286, 22.286], [29.333, 41.333], [47.619, 51.619], [58.667, 70.667], [76.952, 80.952], [88, 100]]);
  assert.deepEqual([piecesOf('solid', 4, 30), piecesOf('double', 4, 30), piecesOf('dash', 4, 9), piecesOf('dash', 1, 6)], [[[0, 30]], [[0, 30]], [[0, 9]], [[0, 6]]]);
  // Le long d'un contour fermé, rien ne commence ni ne finit : les morceaux tournent aux coins.
  const tour = rimPieces([[0, 0], [40, 0], [40, 40], [0, 40]], 'dash', 4);
  assert.equal(tour.length, 8);
  egal(tour.slice(0, 3), [[[0, 0], [12, 0]], [[20, 0], [32, 0]], [[40, 0], [40, 12]]]);
  egal(rimPieces([[0, 0], [30, 0], [30, 30], [0, 30]], 'dash', 4)[1], [[20, 0], [30, 0], [30, 2]], 'un tiret à cheval sur un coin le suit');
  assert.deepEqual(rimPieces([[0, 0], [16, 0], [16, 16], [0, 16]], 'dot', 4).map((p) => p.length), Array(8).fill(1));
  assert.deepEqual(rimPieces([[5, 5], [5, 5]], 'dash', 4), []);
  // Un trait dans sa boîte : au milieu, ou d'un coin à l'autre, en rentrant de la moitié de son épaisseur.
  assert.deepEqual([lineOf({}, 200, 2).from, lineOf({}, 200, 2).to, lineOf({ way: 'v' }, 2, 80).to, lineOf({ way: 'down', thick: 4 }, 100, 60).from, lineOf({ way: 'up', thick: 4 }, 100, 60).from,
    lineOf({ way: 'up', thick: 4 }, 100, 60).to], [[0, 1], [200, 1], [1, 80], [2, 2], [2, 58], [98, 2]]);
  assert.deepEqual([headOf(1), headOf(2), headOf(10)], [{ long: 9, half: 4.05 }, { long: 9, half: 4.05 }, { long: 40, half: 18 }]);
  // Sa taille d'office ; en travers, elle n'est pas à régler. Une flèche prend celle de ses pointes, et son trait y tombe au milieu.
  assert.deepEqual([{}, { thick: 6 }, { way: 'v' }, { way: 'down' }, { ends: 'end' }, { ends: 'both', way: 'v', thick: 3 }].map((p) => drawnSize('line', p)),
    [{ w: 200, h: 2, fixed: 'h' }, { w: 200, h: 6, fixed: 'h' }, { w: 2, h: 200, fixed: 'w' }, { w: 160, h: 100 }, { w: 200, h: 10, fixed: 'h' }, { w: 11, h: 200, fixed: 'w' }]);
  for (let thick = 1; thick <= 60; thick++) assert.equal((drawnSize('line', { ends: 'end', thick }).h - thick) % 2, 0, `une flèche de ${thick}`);
  assert.deepEqual(drawnSize('shape', { figure: 'arrow' }), { w: 140, h: 90 });
  // Tourné, il garde sa longueur ; en diagonale, sa boîte prend de l'épaisseur.
  assert.deepEqual([turnedLine({ w: 320 }, 'v'), turnedLine({ way: 'v', h: 320 }, 'h'), turnedLine({ w: 320 }, 'down'), turnedLine({ way: 'v', h: 100 }, 'up'), turnedLine({ way: 'down', w: 90, h: 50 }, 'up'),
    turnedLine({ way: 'down', w: 90, h: 50 }, 'h'), turnedLine({ way: 'up', w: 90, h: 50 }, 'v'), turnedLine({}, 'v')],
  [{ way: 'v', w: null, h: 320 }, { way: null, w: 320, h: null }, { way: 'down', w: 320, h: 190 }, { way: 'up', w: 60, h: 100 }, { way: 'up', w: 90, h: 50 }, { way: null, w: 90, h: null },
    { way: 'v', w: null, h: 50 }, { way: 'v', w: null, h: 200 }]);
  // Ce qui se trace : une pointe tient dans la longueur, le trait s'arrête un peu avant ; un trait double est deux filets.
  const fleche = strokesOf({ ends: 'both', thick: 2 }, 100, 10);
  egal([fleche.strokes, fleche.heads], [[[7.2, 5, 92.8, 5]], [[[0, 5], [9, 9.05], [9, 0.95]], [[100, 5], [91, 9.05], [91, 0.95]]]]);
  egal(strokesOf({ ends: 'end' }, 8, 10).heads, [[[8, 5], [4, 6.8], [4, 3.2]]], 'un trait court a une pointe à sa taille');
  assert.deepEqual([strokesOf({ dash: 'double', thick: 9 }, 50, 9).strokes, strokesOf({ dash: 'double', thick: 9 }, 50, 9).thick], [[[0, 1.5, 50, 1.5], [0, 7.5, 50, 7.5]], 3]);
  assert.equal(strokesOf({ dash: 'dot', thick: 4 }, 34, 4).dots, true);
  // Un relief : une moitié au jour, l'autre à l'ombre, en pixels entiers. Gravé, c'est l'inverse.
  assert.deepEqual([halvesOf({ relief: 'raised', thick: 5 }, 100, 5), halvesOf({ relief: 'etched', thick: 2, way: 'v' }, 2, 100)],
    [[{ off: -1, thick: 3, light: 1 }, { off: 1.5, thick: 2, light: -1 }], [{ off: 0.5, thick: 1, light: -1 }, { off: -0.5, thick: 1, light: 1 }]]);
  // Un cadre d'avant garde son dessin ; un de ses réglages neufs, ou un titre devant une forme, et c'est ce module qui le dessine.
  assert.deepEqual([{}, { text: 'Zone', fill: 'red', border: 'blue', borderWidth: 3, radius: 6 }, { relief: 'etched' }, { dash: 'dot' }, { shadow: true }, { fade: '#fff' }, { fade: 'rien' }].map((p) => drawnFrame(p)),
    [false, false, true, true, true, true, false]);
  assert.deepEqual([drawnFrame({ text: 'Zone' }, true), drawnFrame({}, true), isDrawn('line', {}), isDrawn('shape', {}), isDrawn('frame', {}), isDrawn('frame', { relief: 'raised' }), isDrawn('label', { relief: 'raised' })],
    [true, false, true, true, false, true, false]);
  // L'ordre du dessin : un cadre vient juste après la forme posée avant lui sur la même feuille, ou dans le même conteneur, et après
  // les cadres qu'elle y porte déjà ; sans forme avant lui, il reste où il est. « + » : il est devant elle.
  const { paintOrder, viewItems } = await import('../web/js/viewsheet.js');
  const ordre = (...items) => paintOrder(viewItems(items.map(([id, kind, dans]) => ({ id, kind, ...(dans ? { in: dans } : {}) })), [], () => [])).map((it) => it.key + (it.over ? '+' : '')).join(' ');
  assert.equal(ordre(['a', 'frame'], ['p', 'shape'], ['g', 'label'], ['b', 'frame'], ['c', 'frame'], ['q', 'panel'], ['s', 'shape', 'q'], ['h', 'label', 'q'], ['d', 'frame', 'q']), 'a p b+ c+ g q s d+ h');
  assert.equal(ordre(['q', 'panel'], ['s', 'shape', 'q'], ['g', 'label'], ['d', 'frame']), 'q s g d', 'une plaque dans un panneau ne porte pas un cadre de la feuille');
}

// --- La valeur d'un fil, dans un programme que l'on débogue ------------------------------------------
{
  const { valueLine, valueRows, valueSize, hasParts } = await import('../web/js/debugvalue.js');
  const { setNamedTypes } = await import('../web/js/types.js');
  const mesure = [{ id: 'f1', name: 'tension', type: 'f64' }, { id: 'f2', name: 'voie', type: 'string' }, { id: 'f3', name: 'relevés', type: 'f64[]' }];
  const essai = [{ id: 'f1', name: 'mesure', type: 'Mesure' }, { id: 'f2', name: 'bon', type: 'bool' }];
  const fieldsOf = (name) => ({ Mesure: mesure, Essai: essai })[name] || null;
  const types = [{ kind: 'enum', name: 'Feu', values: [{ id: 0, name: 'Rouge' }, { id: 1, name: 'Vert' }] }];
  setNamedTypes(() => types);
  const dit = (type, v, o) => valueLine(type, v, { fieldsOf, ...o });
  // Une valeur sans parties.
  assert.deepEqual([dit('f64', 12.5), dit('f64', 1 / 3, { digits: 6 }), dit('f64', 3, { digits: 6 }), dit('f64', 'NaN'), dit('f32', '-Infinity'), dit('i64', '9007199254740993')],
    ['12.5', '0.333333', '3', 'NaN', '-Inf', '9007199254740993']);
  assert.deepEqual([dit('bool', true), dit('bool', false), dit('string', 'a\nb'), dit('string', ''), dit('string', '12'), dit('any', '12')], ['VRAI', 'FAUX', '"a↵b"', '""', '"12"', '"12"']);
  assert.deepEqual([dit('Feu', 1), dit('Feu', 9)], ['Vert', '? (9)']);
  assert.deepEqual([dit('c64', [1.5, -2]), dit('c64', [0, 3]), dit('c64', ['NaN', '-Infinity'])], ['1.5-2i', '0+3i', 'NaN-Infi']);
  assert.deepEqual([dit('image', { w: 640, h: 480 }), dit('image', { w: 0, h: 0 }), dit('sound', { n: 44100, fe: 22050, voies: 2 }), dit('sound', { n: 0, fe: 0, voies: 0 })],
    ['image 640 × 480', 'image vide', 'son : 2 s, 2 voies, 22\u202f050 Hz', 'son vide']);
  assert.deepEqual([dit('queue<f64>', { '~r': 'File « mesures » (3)' }), dit('string', { hex: '01ff00' }), dit('string', { '~n': 9000, hex: '01ff' })], ['File « mesures » (3)', '01 FF 00', '01 FF …']);
  // Des parties, en une ligne : autant que la place en laisse.
  assert.deepEqual([dit('f64[]', [1, 2.5, 3]), dit('f64[]', []), dit('bool[]', [true, false]), dit('i32[][]', [[1, 2], [], [3]]), dit('mat', [[1, 0], [0, 1]])],
    ['[1; 2.5; 3]', '[ ]', '[V; F]', '[[1; 2] [ ] [3]]', '[[1; 0] [0; 1]]']);
  assert.equal(dit('i32[]', { '~n': 1000000, '~': [0, 1, 2] }), '[0; 1; 2; …]');
  const long = dit('i32[]', Array.from({ length: 500 }, (_, k) => k), { max: 30 });
  assert.ok(long.length <= 32 && long.startsWith('[0; 1; 2;') && long.endsWith('; …]'), long);
  const m = { f1: 4.5, f2: 'U1', f3: [1, 2] };
  assert.equal(dit('Mesure', m), '{tension = 4.5; voie = "U1"; relevés = [1; 2]}');
  assert.equal(dit('Essai', { f1: m, f2: true }), '{mesure = {tension = 4.5; voie = "U1"; relevés = [1; 2]}; bon = VRAI}');
  assert.equal(dit('any', m), '{f1 = 4.5; f2 = "U1"; f3 = [1; 2]}');     // un fil générique : ses champs n'ont pas de nom ici
  assert.equal(dit('dict<string,f64>', { U_alim: 5, I_alim: 0.25 }), '{U_alim = 5; I_alim = 0.25}');
  assert.equal(dit('string', { '~n': 5000, '~s': 'x'.repeat(400) }, { max: 20 }).length, 20);
  // Sa taille.
  assert.deepEqual([valueSize('f64', 3), valueSize('f64[]', [1]), valueSize('f64[]', { '~n': 1000000, '~': [1, 2] }), valueSize('mat', [[1, 2, 3], [4, 5, 6]]), valueSize('i32[][]', [])],
    ['', '1 élément', '1\u202f000\u202f000 éléments', '2 × 3', '0 élément']);
  assert.deepEqual([valueSize('string', 'été'), valueSize('string', ''), valueSize('string', { '~n': 5000, '~s': 'xx' }), valueSize('dict<string,f64>', { a: 1, b: 2 }), valueSize('string', { hex: '01ff' })],
    ['3 caractères', '', '5\u202f000 octets', '2 entrées', '2 octets']);
  // Ligne par ligne : une bulle, une sonde ouverte.
  const lignes = (type, v, o) => {
    const { rows, more } = valueRows(type, v, { fieldsOf, ...o });
    return [rows.map((r) => `${'  '.repeat(r.depth)}${r.name}${r.name && r.text ? ' = ' : ''}${r.text}`), more];
  };
  assert.deepEqual(lignes('f64[]', { '~n': 1000, '~': [1, 2, 3, 4] }, { limit: 3 }), [['[0] = 1', '[1] = 2', '[2] = 3'], 997]);
  assert.deepEqual(lignes('Essai', { f1: m, f2: true }), [['mesure', '  tension = 4.5', '  voie = "U1"', '  relevés = [1; 2]', 'bon = VRAI'], 0]);
  assert.deepEqual(lignes('string', 'une\ndeux\ntrois', { limit: 2 }), [['une', 'deux'], 1]);
  assert.deepEqual(lignes('f64', 2), [['2'], 0]);
  assert.deepEqual([hasParts('f64', 1), hasParts('f64[]', []), hasParts('f64[]', [1]), hasParts('string', 'a'), hasParts('string', 'a\nb'), hasParts('Mesure', m)], [false, false, true, false, true, true]);
  setNamedTypes(() => null);
}

// --- L'IHM d'un projet textuel ----------------------------------------------------------------------
{
  const ui = await import('../web/js/codeui.js');
  ui.setCodeTable(JSON.parse(readFileSync(new URL('../resources/ihm.elements.json', import.meta.url), 'utf8')).code);
  // Ce qu'un élément porte, d'après sa forme ; un type que sa forme n'admet pas ne compte pas. S'il se règle : sa forme le dit, ou lui.
  const porte = (kind, more = {}) => [ui.valueType({ kind, ...more }), ui.isControl({ kind, ...more }), ui.bothRoles({ kind, ...more })].join(' ');
  assert.deepEqual([porte('slider'), porte('slider', { type: 'i32' }), porte('slider', { type: 'bool' }), porte('gauge'), porte('check'), porte('check', { role: 'control' }), porte('button'), porte('led')],
    ['f64 true false', 'i32 true false', 'f64 true false', 'f64 false false', 'bool false true', 'bool true true', 'bool true false', 'bool false false']);
  assert.deepEqual([porte('select'), porte('tabs'), porte('menu'), porte('clock'), porte('clock', { type: 'f64' }), porte('label'), porte('table'), porte('table', { type: 'string[][]', role: 'control' })],
    ['enum true false', 'i32 true false', 'string true false', ' false false', 'f64 false false', ' false false', 'f64[][] false true', 'string[][] true true']);
  // Les choix d'une liste, les courbes d'un graphe : un texte, son nom dans le code. Un texte seul est les deux : son id est vide.
  const choix = [{ id: 'Slow', title: 'Lent' }, 'Fast', { id: 'Off' }, { title: 'Sans nom' }];
  assert.deepEqual(ui.namedTexts(choix), [{ id: 'Slow', title: 'Lent' }, { id: '', title: 'Fast' }, { id: 'Off', title: 'Off' }, { id: '', title: 'Sans nom' }]);
  assert.deepEqual(ui.keptTexts(ui.namedTexts(choix)), [{ id: 'Slow', title: 'Lent' }, 'Fast', 'Off', 'Sans nom']);
  assert.deepEqual([ui.curvesOf({ kind: 'chart' }), ui.curvesOf({ kind: 'chart', curves: ['a', 'b'] }), ui.curvesOf({ kind: 'chart', curves: Array(20).fill('x') }), ui.curvesOf({ kind: 'graph' })], [1, 2, 16, 0]);
  // La valeur de départ, ramenée à ce qu'il porte.
  const depart = (kind, d, more = {}) => ui.startOf({ kind, default: d, ...more });
  assert.deepEqual([depart('slider', 12.5), depart('slider', '12'), depart('slider', 2.6, { type: 'i32' }), depart('check', true), depart('check', 3), depart('check', 'oui'), depart('text', 'a'), depart('chart', 2)],
    [12.5, undefined, 3, true, true, undefined, 'a', undefined]);
  assert.deepEqual(['Slow', 'Lent', 1, 9, 'Vite'].map((d) => depart('select', d, { choices: choix })), [0, 0, 1, undefined, undefined]);
  // Un nombre à régler part entre ses bornes ; un cadran montre ce que le programme lui donne.
  const bornes = { min: 20, max: 250 };
  assert.deepEqual([depart('slider', undefined, bornes), depart('slider', 300, bornes), depart('slider', 60, bornes), depart('slider', undefined, { ...bornes, type: 'i32', min: 19.6 }), depart('slider', undefined, { max: -5 }),
    depart('field', undefined, { ...bornes, role: 'control' }), depart('field', undefined, bornes), depart('gauge', undefined, bornes), depart('gauge', 5, bornes), depart('slider', undefined, { min: -5, max: 5 })],
  [20, 250, 60, 20, -5, 20, undefined, undefined, 5, undefined]);
  assert.deepEqual([depart('list', ['a', 'b']), depart('list', ['a', 2]), depart('table', [[1, 2], [3]]), depart('table', [['a']])], [['a', 'b'], undefined, [[1, 2], [3]], undefined]);
  // Le projet dérivé : une variable au nom de chaque élément qui porte quelque chose.
  const derive = ui.codeProject({ screens: [{ id: 'Main' }], items: [
    { id: 'Speed', kind: 'slider', default: 40, on: 'OnSpeed' }, { id: 'Mode', kind: 'select', choices: choix, default: 'Fast' }, { id: 'Trend', kind: 'chart', curves: ['a', 'b', 'c'] },
    { id: 'Title', kind: 'label', text: 'Titre' }, { id: 'Files', kind: 'tree' }] });
  assert.deepEqual(derive.variables.map((v) => `${v.id}:${v.type}:${v.role}:${v.default ?? ''}`),
    ['Speed:f64:control:40', 'Mode:Choix Mode:control:v1', 'Trend:f64:indicator:', 'Trend~2:f64:indicator:', 'Trend~3:f64:indicator:', 'Files:string:indicator:', 'Files~branches:string[]:indicator:', 'filaire-screen:i32:control:']);
  assert.deepEqual(derive.types, [{ id: 't-Mode', kind: 'enum', name: 'Choix Mode', values: [{ id: 'v0', name: 'Lent', value: 0 }, { id: 'v1', name: 'Fast', value: 1 }, { id: 'v2', name: 'Off', value: 2 }, { id: 'v3', name: 'Sans nom', value: 3 }] }]);
  // Une autre forme garde ce qu'il porte, et son rôle tant que les deux se peuvent.
  assert.deepEqual(ui.codeForm({ kind: 'slider', type: 'i32' }, 'field'), { kind: 'field', type: 'i32', role: 'control', w: null, h: null });
  assert.deepEqual(ui.codeForm({ kind: 'gauge' }, 'bar'), { kind: 'bar', type: null, role: null, w: null, h: null });
  // Des noms : d'un élément neuf, d'une fonction.
  assert.deepEqual([ui.codeStem('slider'), ui.codeStem('lit'), ui.codeStem('xy'), ui.freeCode('Slider', ['Slider1', 'Slider3'])], ['Slider', 'LitButton', 'XYGraph', 'Slider2']);
  const nom = (geste, pris) => ui.functionName(geste, pris);
  assert.deepEqual([nom({ id: 'start-button' }), nom({ id: 'Trend', key: 'onDouble' }), nom({ id: 'Speed' }, ['OnSpeed', 'OnSpeed1']), nom({ key: 'onClose' }), nom({ key: 'onKey' }), nom({ id: 'MainMenu', article: 'Open' }), nom({ id: 'MainMenu', article: 'Open' }, ['OnOpen'])],
    ['OnStartButton', 'OnTrendDoubleClick', 'OnSpeed2', 'OnClose', 'OnWindowKey', 'OnOpen', 'OnMainMenuOpen']);
  assert.deepEqual(['OnStart', 'main', 'ui_start', 'UiEvent', 'while', 'à moi', '2x', ''].map((n) => !ui.functionProblem(n)), [true, false, false, false, false, false, false, false]);
  // Les fonctions que l'IHM peut appeler, et la source où en écrire une de plus.
  const code = '#include "ui.h"\nstatic void Local(const UiEvent *event) { (void)event; }\nvoid OnSpeed(const UiEvent *event);\nvoid OnSpeed(const UiEvent *event)\n{\n    (void)event;\n}\nvoid Autre(int n) { (void)n; }\n';
  assert.deepEqual(ui.handlersIn(code), [{ name: 'OnSpeed', line: 4 }]);
  const chez = (...sources) => ui.homeOfHandlers(sources.map(([name, text]) => ({ name, text })));
  assert.deepEqual([chez(['a.c', ''], ['main.c', 'int main(void) { return 0; }'], ['ihm.c', '#include "ui.h"\n'], ['suite.c', code]), chez(['a.c', ''], ['main.c', 'int main(void) { return 0; }'], ['ihm.c', '#include "ui.h"\n']),
    chez(['a.c', ''], ['main.c', 'int main(void) { return 0; }']), chez(['a.c', ''], ['b.c', '']), chez(['notes.h', code])], ['suite.c', 'ihm.c', 'main.c', 'a.c', '']);
  // Son texte : en C, un commentaire du C ; ce que l'événement dit de plus.
  assert.equal(ui.functionText('OnSpeed', { said: 'Vitesse', kind: 'slider', type: 'f64' }, true),
    '/* L\'utilisateur a réglé « Vitesse ». */\nvoid OnSpeed(const UiEvent *event)\n{\n    (void)event;    /* event->value : sa nouvelle valeur */\n}\n');
  assert.equal(ui.functionText('OnQuit', { said: 'Menu', kind: 'menu', type: 'string', article: 'Quitter */' }, false).split('\n')[0], '// L\'utilisateur a choisi « Quitter */ » dans « Menu ».');
  assert.equal(ui.functionText('OnQuit', { article: 'Quitter */\nici' }, true).split('\n')[0], '/* L\'utilisateur a choisi « Quitter * / ici ». */');
  assert.equal(ui.functionText('OnClose', { key: 'onClose' }, false).split('\n')[0], '// L\'utilisateur a fermé la fenêtre.');
  const ajoutee = (text, file, more) => {
    let lu = text;
    let choisi = '';
    for (const { from, to, text: neuf, a, b } of ui.withFunction(text, 'OnGo', { said: 'Go', kind: 'button', type: 'bool' }, { file, ...more })) {
      lu = lu.slice(0, from) + neuf + lu.slice(to);
      choisi = a === undefined ? choisi : lu.slice(a, b);
    }
    return [lu, choisi];
  };
  const [ecrit, corps] = ajoutee('#include <stdio.h>\n\nint main(void)\n{\n    return 0;\n}\n\n\n', 'main.c');
  assert.ok(ecrit.includes('#include "ui.h"') && ecrit.endsWith('}\n\n/* L\'utilisateur a réglé « Go ». */\nvoid OnGo(const UiEvent *event)\n{\n    (void)event;    /* event->value : 1 ou 0 */\n}\n'), ecrit);
  assert.equal(corps, '(void)event;');
  assert.equal(ajoutee('#include "ui.h"\n', 'a.cpp')[0].match(/#include "ui\.h"/g).length, 1);
  assert.ok(!ajoutee('#include "ihm.h"\n', 'a.cpp', { reached: ['ui.h'] })[0].includes('"ui.h"'), 'un en-tête du projet l\'inclut déjà');
  assert.ok(ajoutee('', 'gestes/a.cpp', { header: '../ui.h' })[0].startsWith('#include "../ui.h"\n'));

  // Un nom changé dans le dessin : quelle constante devient laquelle, d'une analyse à la suivante.
  const analyse = (elements, screens = []) => ({
    elements: Object.fromEntries(Object.entries(elements).map(([id, parts]) => [id, { constant: 'UI_' + id.toUpperCase(), ...(parts.length ? { parts: parts.map((name) => ({ name, constant: `UI_${id}_${name}`.toUpperCase() })) } : {}) }])),
    screens: screens.map((name) => ({ name, constant: 'UI_SCREEN_' + name.toUpperCase() })),
  });
  const suivi = (avant, apres, noms) => {
    const lu = ui.movedConstants(avant, apres, new Map(noms));
    return lu && Object.fromEntries(lu);
  };
  const un = analyse({ Speed: [], Mode: ['Slow', 'Fast'], Trend: ['Target', 'Real'] }, ['Main', 'Setup']);
  assert.deepEqual(suivi(un, un, []), {});
  assert.deepEqual(suivi(un, analyse({ Velocity: [], Mode: ['Slow', 'Fast'], Trend: ['Target', 'Real'] }, ['Main', 'Setup']), [['Speed', 'Velocity']]), { UI_SPEED: 'UI_VELOCITY' });
  // L'ID d'une liste déroulante change : ses choix en portent le nom.
  assert.deepEqual(suivi(un, analyse({ Speed: [], Pace: ['Slow', 'Fast'], Trend: ['Target', 'Real'] }, ['Main', 'Setup']), [['Mode', 'Pace']]), { UI_MODE: 'UI_PACE', UI_MODE_SLOW: 'UI_PACE_SLOW', UI_MODE_FAST: 'UI_PACE_FAST' });
  // Un choix, une courbe, un écran, à son nom ; sinon, à sa place, tant qu'il y en a autant.
  assert.deepEqual(suivi(un, analyse({ Speed: [], Mode: ['Fast', 'Slow'], Trend: ['Setpoint', 'Real'] }, ['Main', 'Options']), []), { UI_TREND_TARGET: 'UI_TREND_SETPOINT', UI_SCREEN_SETUP: 'UI_SCREEN_OPTIONS' });
  assert.deepEqual(suivi(un, analyse({ Speed: [], Mode: ['Idle', 'Fast', 'Slow'], Trend: ['Real'] }, ['Setup']), []), {});
  // Celui qui prend la place d'un autre ne lui prend pas ses constantes : il a changé de nom, ou il est parti.
  assert.deepEqual(suivi(un, analyse({ Mode: ['Slow', 'Fast'], Trend: ['Target', 'Real'], Other: [] }, ['Main', 'Setup']), []), {});
  // Deux échangent leurs noms : chacun suit.
  assert.deepEqual(suivi(analyse({ A: [], B: [] }), analyse({ A: [], B: [] }), [['A', 'B'], ['B', 'A']]), { UI_A: 'UI_B', UI_B: 'UI_A' });
  // Deux noms pour une même constante : on attend, puis celle qui était à deux ne se suit pas.
  const heurt = analyse({ motor: [], Motor: [] });
  assert.equal(suivi(analyse({ Speed: [], Motor: [] }), heurt, [['Speed', 'motor']]), null);
  assert.deepEqual(suivi(heurt, analyse({ Speed: [], Motor: [] }), [['motor', 'Speed']]), {});

  // Dans une source : les mots entiers, d'un seul morceau, et le curseur reste où il était.
  const paires = new Map([['UI_A', 'UI_LONGER'], ['UI_LONGER', 'UI_A']]);
  const source = 'x = ui_get(UI_A); // UI_A, UI_AB, MY_UI_A\nui_set(UI_LONGER, x);';
  const change = ui.withConstants(source, paires);
  const apres = source.slice(0, change.from) + change.text + source.slice(change.to);
  assert.equal(apres, 'x = ui_get(UI_LONGER); // UI_LONGER, UI_AB, MY_UI_A\nui_set(UI_A, x);');
  assert.deepEqual([change.count, change.at(0), change.at(source.indexOf(');')), change.at(source.length)], [3, 0, apres.indexOf(');'), apres.length]);
  assert.equal(ui.withConstants('rien d\'elle : UI_B', paires), null);
}

console.log(`éditeur : découpage, ${cases.length} expansions${compared ? ` (comparées à g++ -E)` : ' (g++ absent : non comparées)'}, ${decoupes} textes de vue, le programme simulé, la page reprise, la géométrie d'un dessin, les échelles, l'apparence d'un élément, une face-avant, les chiffres à segments et l'horloge, le tableur, l'arbre, les fichiers, les traits et les formes, la valeur d'un fil, l'IHM d'un projet textuel, contrôles`);
