// L'éditeur de code de la 0.31, ses parties sans DOM, sous Node : le découpage du C++ (web/js/cpp.js),
// l'expansion des macros (web/js/preproc.js), comparée à celle de g++ -E quand il est là, et les contrôles
// des macros et du code (web/js/macrocheck.js).
//
//     node tests/editeur.test.mjs     (lancé par tests/test_editeur.py)
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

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

console.log(`éditeur : découpage, ${cases.length} expansions${compared ? ` (comparées à g++ -E)` : ' (g++ absent : non comparées)'}, contrôles`);
