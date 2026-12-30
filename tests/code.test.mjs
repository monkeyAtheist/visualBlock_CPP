// L'éditeur d'un fichier de code, ses parties sans DOM, sous Node : les gestes du clavier (web/js/editkeys.js), l'écart entre
// deux textes et l'annulation (web/js/edithistory.js), chercher et remplacer (web/js/search.js), ce qu'un texte C ou C++
// définit et où mène « Aller à la définition » (web/js/outline.js), les branches d'un #if (web/js/cpp.js, macrocheck.js),
// ce qu'un fichier neuf contient (web/js/skeletons.js).
//
//     node tests/code.test.mjs     (lancé par tests/test_code_textuel.py)
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

const keys = await import('../web/js/editkeys.js');
const { difference, movedLine, EditHistory } = await import('../web/js/edithistory.js');
const { pattern, matches, replaceAll, nearest, matchLines } = await import('../web/js/search.js');
const { symbols, includes, enclosing, localAt, choose } = await import('../web/js/outline.js');
const { tokenize, mainBranch, significant, bracketPairs, textAt } = await import('../web/js/cpp.js');
const { headersFor } = await import('../web/js/headers.js');
const { problems } = await import('../web/js/macrocheck.js');
const { SKELETONS, skeletonFiles, classOf, identOf } = await import('../web/js/skeletons.js');

// Un texte où « | » est le curseur, ou deux « | » les bords de la sélection.
const lu = (texte) => {
  const a = texte.indexOf('|');
  const b = texte.indexOf('|', a + 1);
  const net = texte.replaceAll('|', '');
  return [net, a, b < 0 ? a : b - 1];
};
const applique = (texte, c) => texte.slice(0, c.from) + c.text + texte.slice(c.to);
const ecrit = (texte, a, b) => texte.slice(0, a) + '|' + (b > a ? texte.slice(a, b) + '|' : '') + texte.slice(b);
// Un geste, de l'état d'avant à celui d'après ; null : il ne fait rien.
const geste = (avant, fait) => {
  const [t, a, b] = lu(avant);
  const c = fait(t, a, b);
  return c && ecrit(applique(t, c), c.a, c.b);
};

// --- Les gestes du clavier --------------------------------------------------------------------------

{
  const commente = (t) => geste(t, (...x) => keys.toggleComment(...x));
  assert.equal(commente('    a|b;\nc'), '    // a|b;\nc');
  assert.equal(commente('    // a|b;\nc'), '    a|b;\nc');
  assert.equal(commente('  |a;\n\n    b;|\nc'), '|  // a;\n\n  //   b;|\nc');           // à la colonne la plus à gauche ; une ligne vide reste vide
  assert.equal(commente('|  // a;\n\n  //   b;|\nc'), '|  a;\n\n    b;|\nc');
  assert.equal(commente('|// a;\nb;|'), '|// // a;\n// b;|');                              // une seule des deux l'était : toutes le deviennent
  assert.equal(commente('//a|'), 'a|');
  assert.equal(commente('  |'), '  // |');
  assert.equal(geste('x = 1|', (t, a, b) => keys.toggleComment(t, a, b, '#')), '# x = 1|');

  const monte = (t) => geste(t, (x, a, b) => keys.moveLines(x, a, b, false));
  const descend = (t) => geste(t, (x, a, b) => keys.moveLines(x, a, b, true));
  assert.equal(monte('a\nb|b\nc'), 'b|b\na\nc');
  assert.equal(descend('a\nb|b\nc'), 'a\nc\nb|b');
  assert.equal(descend('|a\nb|\nc\nd'), 'c\n|a\nb|\nd');
  assert.equal(monte('a|\nb'), null);
  assert.equal(descend('a\nb|'), null);
  assert.equal(geste('a\nb|b\nc', (x, a, b) => keys.duplicateLines(x, a, b)), 'a\nbb\nb|b\nc');
  assert.equal(geste('a\nb|b\nc', (x, a, b) => keys.duplicateLines(x, a, b, true)), 'a\nb|b\nbb\nc');
  assert.equal(geste('a\nb|b\nc', (x, a, b) => keys.deleteLines(x, a, b)), 'a\n|c');
  assert.equal(geste('a\nb|b', (x, a, b) => keys.deleteLines(x, a, b)), '|a');
  assert.equal(geste('|a', (x, a, b) => keys.deleteLines(x, a, b)), '|');
  // Une sélection qui finit au début d'une ligne ne la prend pas.
  assert.deepEqual(keys.lineSpan('a\nb\nc', 0, 2), [0, 1]);
  assert.equal(geste('|a\nb|', (x, a, b) => keys.shiftLines(x, a, b, false)), '    |a\n    b|');
  assert.equal(geste('    a|b\n', (x, a, b) => keys.shiftLines(x, a, b, true)), 'a|b\n'.replace('a|b', 'a|b'));
  assert.equal(geste('a|', (x, a, b) => keys.shiftLines(x, a, b, false)), 'a    |');
  assert.equal(geste('a|', (x, a, b) => keys.shiftLines(x, a, b, true)), null);

  const entree = (t, com) => geste(t, (x, a, b) => keys.newline(x, a, b, com));
  assert.equal(entree('  if (x) {|}'), '  if (x) {\n      |\n  }');
  assert.equal(entree('  if (x) {|'), '  if (x) {\n      |');
  assert.equal(entree('  a;|   b;'), '  a;\n  |b;');
  assert.equal(entree('f(|)'), 'f(\n    |\n)');
  assert.equal(entree('/** Fait|', true), '/** Fait\n * |');
  assert.equal(entree(' * suite|', true), ' * suite\n * |');

  const tape = (t, k, o) => geste(t, (x, a, b) => keys.typePair(x, a, b, k, o));
  assert.equal(tape('f|', '('), 'f(|)');
  assert.equal(tape('f|a', '('), null);                         // devant un mot, rien ne se referme
  assert.equal(tape('f(|)', ')'), 'f()|');
  assert.equal(tape('f(|)', ')', { spare: () => false }), null);  // il en manquait une : elle s'écrit
  assert.equal(tape('|ab|', '('), '(|ab|)');
  assert.equal(tape('|ab|', '"'), '"|ab|"');
  assert.equal(tape('x = |;', '"'), 'x = "|";');
  assert.equal(tape('x = "a|"', '"'), 'x = "a"|');
  assert.equal(tape('l|', '\''), null);                         // une apostrophe dans un mot
  assert.equal(tape('// l |', '\'', { quiet: true }), null);
  assert.equal(tape('#include |', '<'), '#include <|>');
  assert.equal(tape('#include <a|>', '>'), '#include <a>|');
  assert.equal(tape('a |', '<'), null);
  assert.equal(geste('f(|)', keys.erasePair), 'f|');
  assert.equal(geste('f(|x)', keys.erasePair), null);
  assert.equal(geste('if (x) {\n        |', (t, a, b) => keys.closeBlock(t, a, b, '}', 7)), 'if (x) {\n}|');
  assert.equal(geste('  if (x) {\n      |\n  }', (t, a, b) => keys.closeBlock(t, a, b, '}', -1)), null);
  assert.equal(keys.homeOf('    ab', 6), 4);
  assert.equal(keys.homeOf('    ab', 4), 0);
  assert.deepEqual(keys.wordRange('a.mon_nom(', 5), [2, 9]);
  assert.deepEqual(keys.lineOf('ab\ncd', 4), { line: 2, column: 2 });
  assert.equal(keys.placeOfLine('ab\ncd\n', 2), 3);
}

// --- L'écart et l'annulation ------------------------------------------------------------------------

{
  assert.equal(difference('ab', 'ab'), null);
  assert.deepEqual(difference('aaa', 'aaaa', 1), { at: 1, removed: 0, added: 1 });   // au milieu de lettres semblables, le curseur dit où
  assert.deepEqual(difference('abcdef', 'abcdXef', 2), { at: 4, removed: 0, added: 1 });
  assert.deepEqual(difference('un deux', 'un 2'), { at: 3, removed: 4, added: 1 });

  // Cinq cents changements au hasard, défaits puis refaits : les textes de chaque bout, et chaque étape rejouable.
  let graine = 7;
  const hasard = (n) => (graine = (graine * 48271) % 2147483647) % n;
  const h = new EditHistory();
  const depart = 'int main() {\n    return 0;\n}\n';
  let t = depart;
  for (let k = 0; k < 500; k++) {
    const a = hasard(t.length + 1);
    const b = Math.min(t.length, a + hasard(3));
    const mis = ['a', 'b', ' ', '\n', '((', ''][hasard(6)];
    const n = t.slice(0, a) + mis + t.slice(b);
    const d = difference(t, n, a);
    if (!d) continue;
    h.push({ at: d.at, removed: t.slice(d.at, d.at + d.removed), added: n.slice(d.at, d.at + d.added), before: [a, b], after: [a + mis.length, a + mis.length] }, hasard(3) > 0);
    t = n;
  }
  const fin = t;
  while (h.canUndo) t = applique(t, h.undo());
  assert.equal(t, depart);
  while (h.canRedo) t = applique(t, h.redo());
  assert.equal(t, fin);

  // Un mot tapé se défait d'un coup, l'espace avec lui ; le mot suivant, à part ; un retour arrière, à part aussi.
  const g = new EditHistory();
  let texte = '';
  const frappe = (c) => {
    g.push({ at: texte.length, removed: '', added: c, before: [texte.length, texte.length], after: [texte.length + 1, texte.length + 1] }, true);
    texte += c;
  };
  for (const c of 'int x') frappe(c);
  texte = applique(texte, g.undo());
  assert.equal(texte, 'int ');
  texte = applique(texte, g.undo());
  assert.equal(texte, '');
  assert.equal(g.undo(), null);
  for (const c of 'ab') frappe(c);
  g.seal();
  frappe('c');
  assert.deepEqual([g.done.length, g.canRedo], [2, false]);
  g.push({ at: 2, removed: 'c', added: '', before: [3, 3], after: [2, 2] }, true);
  g.push({ at: 1, removed: 'b', added: '', before: [2, 2], after: [1, 1] }, true);
  assert.deepEqual([g.done.length, g.done[2].removed, g.done[2].at], [3, 'bc', 1]);

  // Une ligne marquée suit son texte.
  assert.equal(movedLine(5, { line: 3, bol: false, removed: 0, added: 2 }), 7);
  assert.equal(movedLine(3, { line: 3, bol: false, removed: 0, added: 1 }), 3);
  assert.equal(movedLine(3, { line: 3, bol: true, removed: 0, added: 1 }), 4);
  assert.equal(movedLine(2, { line: 3, bol: true, removed: 0, added: 1 }), 2);
  assert.equal(movedLine(4, { line: 3, bol: false, removed: 2, added: 0 }), 3);
  assert.equal(movedLine(9, { line: 3, bol: false, removed: 2, added: 0 }), 7);
}

// --- Chercher, remplacer ------------------------------------------------------------------------------

{
  const places = (t, s) => matches(t, pattern(s).re).map((m) => m.from);
  assert.deepEqual(places('Fin fin finir éfin', { text: 'fin' }), [0, 4, 8, 15]);
  assert.deepEqual(places('Fin fin finir éfin', { text: 'fin', cased: true }), [4, 8, 15]);
  assert.deepEqual(places('Fin fin finir éfin', { text: 'fin', word: true }), [0, 4]);
  assert.deepEqual(places('a.b axb', { text: 'a.b' }), [0]);
  assert.deepEqual(places('a.b axb', { text: 'a.b', regex: true }), [0, 4]);
  assert.deepEqual(places('a\nb', { text: '^', regex: true }), []);           // une place vide n'est pas un résultat
  assert.deepEqual(pattern({ text: '' }), {});
  for (const faute of ['(', '[a', 'a)', '*a', '(?a)', '[z-a]']) for (const word of [false, true]) assert.match(pattern({ text: faute, regex: true, word }).error, /^Expression non lue : /);
  const s = { text: '(\\w+)\\((\\d)\\)', regex: true };
  const { re } = pattern(s);
  const t = 'a(1); b(2);\nc(3);';
  const tout = replaceAll(t, matches(t, re), re, '$2.$1$$\\t', true);
  assert.equal(applique(t, tout), '1.a$\t; 2.b$\t;\n3.c$\t;');
  assert.equal(tout.count, 3);
  assert.equal(applique('a.b', replaceAll('a.b', matches('a.b', pattern({ text: '.' }).re), pattern({ text: '.' }).re, '$1\\n', false)), 'a$1\\nb');   // sans expression, tel quel
  const l = matches(t, re);
  assert.deepEqual([nearest(l, 0), nearest(l, 5), nearest(l, 17), nearest(l, 6, true), nearest(l, 0, true), nearest([], 0)], [0, 1, 0, 0, 2, -1]);
  assert.deepEqual(matchLines(t, l).map((x) => [x.line, x.column, x.before, x.found, x.after]), [[1, 1, '', 'a(1)', '; b(2);'], [1, 7, 'a(1); ', 'b(2)', ';'], [2, 1, '', 'c(3)', ';']]);
}

// --- Ce qu'un texte définit ----------------------------------------------------------------------------

const dit = (t) => symbols(t).map((s) => `${s.line} ${s.kind}${s.decl ? '?' : ''} ${s.full}${s.params ? `(${s.params.join('; ')})` : ''}`);
{
  assert.deepEqual(dit(`#include <a.h>
#define CARRE(x) ((x) * (x))
typedef struct { int a; float b[3], *c; } Mesure;
typedef int (*rappel)(int, void*);
using Table = std::map<int, std::string>;
enum Couleur { ROUGE = 1, VERT };
static const char* noms[] = { "a", "b" };
extern "C" {
int lire(void);
}
namespace geo::plan {
class Point final : public Base<int> {
public:
    Point(int x, int y = 0) : x_{x}, y_(y) { init(); }
    ~Point();
    explicit operator bool() const { return true; }
    Point& operator+=(const Point& p);
    template <typename T> T lire(std::map<int, T> t) const;
    Q_OBJECT
private:
    int x_ = 0, y_;
};
}
geo::plan::Point::~Point() = default;
#ifdef _WIN32
int ouvrir(HANDLE h) {
#else
int ouvrir(int fd) {
#endif
    return 0;
}
EXPORTE(int) dehors(void);
int main(int argc, char* argv[]) try { return 0; } catch (...) { return 1; }
struct { int x; } anonyme;
Point p(1, 2);
`), [
    '2 macro CARRE(x)', '3 field a', '3 field b', '3 field c', '3 type Mesure', '4 type rappel', '5 type Table', '6 enum Couleur', '6 value ROUGE', '6 value VERT', '7 variable noms',
    '9 function? lire()', '11 namespace geo::plan', '12 class geo::plan::Point', '14 function geo::plan::Point::Point(int x; int y = 0)', '15 function? geo::plan::Point::~Point()',
    '16 function geo::plan::Point::operator bool()', '17 function? geo::plan::Point::operator+=(const Point& p)', '18 function? geo::plan::Point::lire(std::map<int, T> t)',
    '21 field geo::plan::Point::x_', '21 field geo::plan::Point::y_', '24 function geo::plan::Point::~Point()', '26 function ouvrir(HANDLE h)', '28 function ouvrir(int fd)',
    '32 function? dehors()', '33 function main(int argc; char* argv[])', '34 field x', '34 variable anonyme', '35 variable p',
  ]);
  const bout = 'int f() {\n  if (a) { b(); }\n}\nint g;\n';
  const [f] = symbols(bout);
  assert.equal(bout.slice(f.at, f.end), 'f() {\n  if (a) { b(); }\n}');
  assert.deepEqual(includes('#include <vector>\n  # include "a/b.h" // x\n').map((i) => [i.name, i.quoted, i.line]), [['vector', false, 1], ['a/b.h', true, 2]]);

  // Les sources de Filaire elles-mêmes : chaque fonction y est, une fois, et son corps commence après son nom.
  let fonctions = 0;
  for (const nom of readdirSync(new URL('../src', import.meta.url)).filter((n) => /\.(cpp|h)$/.test(n) && n !== 'embedded_assets.cpp')) {
    const t = readFileSync(new URL('../src/' + nom, import.meta.url), 'utf8');
    for (const s of symbols(t)) {
      assert.ok(s.end >= s.at && t.slice(s.at, s.at + s.name.length) === s.name || s.name.startsWith('operator'), `${nom} ${s.name}`);
      if (s.kind === 'function') fonctions++;
    }
  }
  assert.ok(fonctions > 1500, String(fonctions));
}

// --- Aller à la définition -------------------------------------------------------------------------------

{
  const t = `struct Point { int x; int y; Point(int a); int aire(int k) const; };
int Point::aire(int k) const {
    int total = x * k;
    for (const auto& v : liste) total += v;
    auto [un, deux] = paire();
    return total * y + un;
}
int aire(double r);
int aire(double r) { return r; }
`;
  const list = symbols(t);
  const place = (s) => t.indexOf(s);
  const local = (mot, ou) => localAt(t, list, mot, place(ou))?.line ?? null;
  assert.deepEqual([local('total', 'total * y'), local('v', 'v;'), local('k', 'k;'), local('un', 'un;'), local('y', 'y + un')], [3, 4, 2, 5, null]);
  const tous = (mot) => list.filter((s) => s.name === mot).map((symbol) => ({ file: 'a.cpp', symbol }));
  const vers = (mot, o) => choose(tous(mot), { file: 'a.cpp', at: -1, ...o }).map((x) => `${x.symbol.line}${x.symbol.decl ? '?' : ''}`).join();
  assert.equal(vers('aire'), '9');                                          // seule, la fonction libre
  assert.equal(vers('aire', { member: true }), '2');
  assert.equal(vers('aire', { qualifier: 'Point' }), '2');
  assert.equal(vers('aire', { at: place('aire(int k) const {') }), '1?');     // de la définition, la déclaration
  assert.equal(vers('aire', { at: place('aire(double r);') }), '9');          // et l'inverse
  assert.equal(vers('Point'), '1');                                        // la classe, pas son constructeur
  assert.equal(vers('y', { scope: enclosing(list, place('y + un')).full }), '1');
}

// --- Les branches d'un #if ---------------------------------------------------------------------------------

{
  const t = `#if 0
l'ancien texte {
#else
int a() {
#endif
#ifdef _WIN32
  if (x) {
#else
  if (y) {
#endif
  }
#error N'est pas prêt
}
#define OUVRE {
`;
  assert.deepEqual(problems(t, { mode: 'code', file: true }), []);
  assert.ok(problems(t, { mode: 'code' }).length > 0);
  const sig = significant(mainBranch(tokenize(t)));
  assert.equal(sig.map((x) => x.text).join(' '), 'int a ( ) { if ( x ) { } }');
  assert.ok([...bracketPairs(sig).values()].every((k) => k >= 0));
  assert.equal(problems('int f() {\n', { mode: 'code', file: true }).length, 1);
}

// --- Dans un commentaire, une chaîne ; les en-têtes -----------------------------------------------------------

{
  const t = 'a /* b */ c // d\ne "f" g \'h\' "i';
  const dans = [...t, ''].map((_, at) => textAt(tokenize(t), at)?.type[0] || '.').join('');
  assert.equal(dans, '...cccccc....cccc...ss....cc..ss');     // une place est entre deux lettres
  assert.equal(textAt(tokenize('/* ouvert'), 9).type, 'comment');
  assert.equal(textAt(tokenize('int a;'), 3), null);
  const noms = (o) => headersFor(o).map(([n]) => n);
  assert.ok(noms().includes('vector') && !noms().includes('stdio.h') && !noms().includes('span') && noms({ standard: 'c++20' }).includes('span'));
  assert.ok(noms({ c: true }).includes('stdio.h') && !noms({ c: true }).includes('vector') && noms({ c: true }).includes('windows.h'));
  assert.ok(headersFor({ standard: 'c++20' }).every(([n, dit]) => /^[a-z0-9_]+(\.h)?$/.test(n) && dit));
}

// --- Les fichiers neufs --------------------------------------------------------------------------------------

{
  assert.deepEqual([classOf('ma-sonde'), classOf('Capteur'), identOf('3d-vue')], ['MaSonde', 'Capteur', '_3d_vue']);
  for (const { id, cpp } of SKELETONS) {
    for (const c of cpp ? ['cpp'] : ['cpp', 'c']) {
      for (const f of skeletonFiles(id, `sous/essai.${c}`)) {
        assert.ok(f.name.startsWith('sous/essai.'), f.name);
        if (f.text) assert.deepEqual(problems(f.text, { mode: 'code', file: true }), [], `${id} ${f.name}`);
      }
    }
  }
  assert.deepEqual(skeletonFiles('module', 'a/b.c').map((f) => f.name), ['a/b.h', 'a/b.c']);
}

console.log('code : gestes, annulation, recherche, symboles, définitions, branches, modèles');
