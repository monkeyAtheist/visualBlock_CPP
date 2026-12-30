// L'éditeur d'un fichier de code, ses parties sans DOM, sous Node : les gestes du clavier (web/js/editkeys.js), l'écart entre
// deux textes et l'annulation (web/js/edithistory.js), chercher et remplacer (web/js/search.js), ce qu'un texte C ou C++
// définit, ce que déclare une fonction et où mène « Aller à la définition » (web/js/outline.js, web/js/locals.js), les
// branches d'un #if (web/js/cpp.js, macrocheck.js), ce qu'un fichier neuf contient (web/js/skeletons.js), ce qu'écrit une
// fiche de l'explorateur de bibliothèques et où (web/js/libcall.js), les fiches elles-mêmes (web/bib/*.json) et leur
// recherche (web/js/libdata.js), les convertisseurs (web/js/converters.js) et les extraits de code (web/js/snippets.js), que
// compile aussi tests/test_extraits.py.
//
//     node tests/code.test.mjs     (lancé par tests/test_code_textuel.py)
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

const keys = await import('../web/js/editkeys.js');
const { difference, newlines, movedLine, EditHistory } = await import('../web/js/edithistory.js');
const { pattern, matches, replacement, replaceAll, nearest, matchLines } = await import('../web/js/search.js');
const { symbols, includes, enclosing, choose, commentAbove } = await import('../web/js/outline.js');
const { localAt, localsOf } = await import('../web/js/locals.js');
const { tokenize, mainBranch, significant, bracketPairs, textAt } = await import('../web/js/cpp.js');
const { headersFor, headerNote } = await import('../web/js/headers.js');
const { problems } = await import('../web/js/macrocheck.js');
const { SKELETONS, skeletonFiles, classOf, identOf, otherHalf } = await import('../web/js/skeletons.js');
const lib = await import('../web/js/libcall.js');
const { prepare, searchEntries, entryNamed, libraryNames } = await import('../web/js/libdata.js');
const conv = await import('../web/js/converters.js');
const extraits = await import('../web/js/snippets.js');

// Un texte où « | » est le curseur, ou deux « | » les bords de la sélection.
const lu = (texte, bord = '|') => {
  const a = texte.indexOf(bord);
  const b = texte.indexOf(bord, a + 1);
  const net = texte.replaceAll(bord, '');
  return [net, a, b < 0 ? a : b - 1];
};
const applique = (texte, c) => texte.slice(0, c.from) + c.text + texte.slice(c.to);
const ecrit = (texte, a, b, bord = '|') => texte.slice(0, a) + bord + (b > a ? texte.slice(a, b) + bord : '') + texte.slice(b);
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
  assert.deepEqual([commente(' |   a;'), commente('    |a;'), commente('    // |a;'), commente('    /|/ a;')], [' |   // a;', '    // |a;', '    |a;', '    |a;']);      // le curseur dans la marge, sur la première lettre, dans la marque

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
  assert.equal(geste('{\n    |', (t, a, b) => keys.closeBlock(t, a, b, '}', 0)), '{\n}|');      // l'ouvrante est le premier caractère du fichier
  assert.equal(keys.homeOf('    ab', 6), 4);
  assert.equal(keys.homeOf('    ab', 4), 0);
  assert.deepEqual(keys.wordRange('a.mon_nom(', 5), [2, 9]);
  assert.deepEqual(keys.lineOf('ab\ncd', 4), { line: 2, column: 2 });
  assert.equal(keys.placeOfLine('ab\ncd\n', 2), 3);
  assert.deepEqual([keys.lineOf('a\nb', 1), keys.lineOf('\na', 1), keys.lineOf('a', 0)], [{ line: 1, column: 2 }, { line: 2, column: 1 }, { line: 1, column: 1 }]);
  assert.deepEqual([1, 2, 3, 5].map((n) => keys.placeOfLine('a\nb', n)), [0, 2, 2, 2]);      // au-delà de la fin : la dernière

  // Aux bords du texte ; et ce que change une sélection, ou une autre lettre.
  assert.deepEqual([keys.lineEnd('\nab', 0), keys.lineEnd('\nab', 1), keys.wordRange('mot', 1), keys.wordRange('a + b', 2)], [0, 3, [0, 3], [2, 2]]);
  assert.deepEqual([tape('t[|]', ']'), tape('{|}', '}'), tape('f(|)', 'a'), tape('f(|a|)', ')')], ['t[]|', '{}|', null, null]);
  assert.deepEqual([tape('a |> b', '>'), tape('#include <|a|>', '>')], [null, null]);
  assert.deepEqual(['f(|);', 'x = "|";', '\'|\';', '"\\"|";', 'f(|x|);', '|)', 'a|b'].map((t) => geste(t, keys.erasePair)), ['f|;', 'x = |;', '|;', null, null, null, null]);
  const ferme = (t) => geste(t, (x, a, b) => keys.closeBlock(x, a, b, '}', x.indexOf('{')));
  assert.deepEqual(['  if (x) {\n      |}\n', '  if (x) {\n      |foo\n', '{ a|', '{\n  |a|\n'].map(ferme), ['  if (x) {\n  }|\n', null, null, null]);
  assert.deepEqual([commente('a;\n|b;'), entree('  *p = 3;|'), entree('/*\ntexte|', true), geste('f(|)|', keys.erasePair)], ['a;\n// |b;', '  *p = 3;\n  |', '/*\ntexte\n|', null]);
  assert.deepEqual(keys.lineOf('a\n\nb', 3), { line: 3, column: 1 });
  // La première ligne du fichier est vide : ses gestes sont les siens, pas ceux de la deuxième.
  assert.deepEqual([keys.lineOf('\nab', 0), keys.homeOf('\nab', 0), keys.lineSpan('\nab', 0, 0)], [{ line: 1, column: 1 }, 0, [0, 0]]);
  assert.deepEqual([commente('|\nab'), monte('|\nab'), monte('\na|b'), descend('|\nab\n'), geste('|\nab', (x, a, b) => keys.deleteLines(x, a, b))], ['// |\nab', null, 'a|b\n', 'ab\n|\n', '|ab']);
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
  assert.equal(movedLine(5, { line: 3, bol: false, removed: 2, added: 1 }), 3);
  assert.deepEqual([newlines(''), newlines('\nab'), newlines('\n\n a\n')], [0, 1, 3]);

  // Des changements qui se suivent restent des étapes ; un #include ajouté avec un appel se défait et se refait avec lui.
  const etape = (h, at, removed, added, ...o) => h.push({ at, removed, added, before: [at, at + removed.length], after: [at + added.length, at + added.length] }, ...o);
  const j = new EditHistory();
  etape(j, 0, '', 'f();');
  etape(j, 4, '', 'g();');
  etape(j, 0, '', '#include <a>\n', false, true);
  assert.deepEqual([j.done.length, j.undo().more, j.undo().more, j.redo().more, j.redo().more, j.redo()], [3, true, false, true, false, null]);
  // Après avoir défait ou refait, une lettre commence une étape.
  const k = new EditHistory();
  for (const [at, c] of [[0, 'a'], [1, 'b']]) etape(k, at, '', c, true);
  k.seal();
  etape(k, 2, '', 'c', true);
  k.undo();
  etape(k, 2, '', 'd', true);
  assert.deepEqual(k.done.map((s) => s.added), ['ab', 'd']);
  k.undo();
  k.redo();
  etape(k, 3, '', 'e', true);
  assert.deepEqual(k.done.map((s) => s.added), ['ab', 'd', 'e']);
  // Ce qui n'est pas la frappe qui suit commence une étape : après un remplacement, ailleurs, une ligne neuve, un remplacement.
  const etapes = (...suite) => {
    const x = new EditHistory();
    for (const [at, removed, added] of suite) etape(x, at, removed, added, true);
    return x.done.length;
  };
  assert.deepEqual([etapes([0, 'ab', 'x'], [1, '', 'y']), etapes([4, '', 'x'], [2, '', 'y']), etapes([0, '', 'x'], [1, '', '\n']), etapes([0, '', '\n'], [1, '', 'x']), etapes([0, '', 'x'], [1, 'a', 'y']), etapes([0, '', 'x'], [1, '', 'y'])], [2, 2, 2, 2, 2, 1]);
  assert.equal(etapes([3, 'x', ''], [3, 'a', 'b']), 2);
  // Effacer ce qu'on vient de taper est une étape ; en reculant, elle s'arrête à une fin de ligne ; Suppr en est une aussi.
  const l = new EditHistory();
  const longueurs = [[3, '', 'e'], [3, 'e', ''], [2, 'd', ''], [1, '\n', ''], [0, 'x', ''], [0, 'y', ''], [0, 'z', '']].map(([at, removed, added]) => {
    etape(l, at, removed, added, true);
    return l.done.length;
  });
  assert.deepEqual([longueurs, l.done.map((s) => s.removed)], [[1, 2, 2, 3, 4, 4, 4], ['', 'de', '\n', 'xyz']]);
  // Ce qu'on garde a ses bornes : deux mille étapes, vingt millions de caractères, et toujours la dernière.
  const plein = new EditHistory();
  for (let n = 0; n < 2005; n++) etape(plein, 0, '', 'a');
  const gros = new EditHistory();
  const reste = [10e6, 10e6, 10e6, 25e6].map((n) => {
    etape(gros, 0, '', 'a'.repeat(n));
    return [gros.done.length, gros.size];
  });
  assert.deepEqual([plein.done.length, plein.size, reste], [2000, 2000, [[1, 10e6], [2, 20e6], [2, 20e6], [1, 25e6]]]);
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
  assert.equal(nearest(l, 4, true), 0);                                                       // juste après elle, « précédent » la prend

  // Ce qui ne va pas dans une expression se dit.
  const fautes = { '(': 'une parenthèse n\'est pas refermée', '[a': 'un crochet n\'est pas refermé', 'a)': 'une parenthèse fermée n\'est pas ouverte', '*a': '« * », « + » ou « ? » ne suit rien',
    'a\\': 'elle finit par « \\ »', '(?a)': 'ce groupe n\'existe pas', '[z-a]': 'un intervalle est à l\'envers', '(?<n>a)(?<n>b)': 'faute d\'écriture' };
  for (const [faute, ce] of Object.entries(fautes)) assert.equal(pattern({ text: faute, regex: true }).error, `Expression non lue : ${ce}.`);
  // Rien à chercher, rien de trouvé, le plus qu'on en rend ; un groupe qui n'existe pas reste écrit, une place qui n'en est plus une aussi.
  assert.deepEqual([matches('a', undefined), matches('aaaa', /a/g, 2).length, replaceAll('a', [], /b/g, 'x', false)], [[], 2, null]);
  assert.deepEqual([replacement('ab', { from: 0, to: 2 }, /(a)(b)/g, '$2$3', true), replacement('ab', { from: 0, to: 1 }, /z/g, '$1\\n', true)], ['b$3', '$1\n']);
  // Une ligne vide d'abord ; une place qui passe la fin de sa ligne ; une ligne trop longue, coupée des deux côtés.
  const lignes = (texte, liste, autour) => matchLines(texte, liste, autour).map((x) => [x.line, x.column, x.before, x.found, x.after]);
  assert.deepEqual(lignes('\nab b', matches('\nab b', /b/g)), [[2, 2, 'a', 'b', ' b'], [2, 4, 'ab ', 'b', '']]);
  assert.deepEqual([lignes('\na', [{ from: 0, to: 1 }]), lignes('x\na', [{ from: 1, to: 2 }]), lignes('a(\nb)', [{ from: 0, to: 5 }])], [[[1, 1, '', '…', '']], [[1, 2, 'x', '…', '']], [[1, 1, '', 'a(…', '']]]);
  assert.deepEqual([lignes('abcdef X ghijkl', [{ from: 7, to: 8 }], 3), lignes('abc X abcdefg', [{ from: 4, to: 5 }], 4)], [[[1, 8, '…ef ', 'X', ' ghijk…']], [[1, 5, 'abc ', 'X', ' abcdefg']]]);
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
  const inclus = '#include <vector>\n  # include "a/b.h" // x\n';
  assert.deepEqual(includes(inclus).map((i) => [i.name, i.quoted, i.line, inclus.slice(i.at, i.end)]), [['vector', false, 1, 'vector'], ['a/b.h', true, 2, 'a/b.h']]);

  // Un modèle dont un paramètre a sa valeur d'office ; une classe amie n'est pas un membre ; ce qui a l'air d'une fonction, ou d'une
  // variable, sans en être une.
  assert.deepEqual(dit('template <class R, class... A> class Rappel<R(A...)> { R appelle(A... a); };'), ['1 class Rappel', '1 function? Rappel::appelle(A... a)']);
  assert.deepEqual(dit('template <typename T = int> class Pile { T haut; };\ntemplate <class T, int N = 4> struct Boite : Base<T> { T v[N]; };'), ['1 class Pile', '1 field Pile::haut', '2 struct Boite', '2 field Boite::v']);
  assert.deepEqual(dit('class A { friend void amie(int); friend class B; int x; };'), ['1 class A', '1 field A::x']);
  assert.deepEqual(dit('std::map<int, std::string> noms, *autres;\nstd::vector<std::vector<int>> grille;\nstatic void (*gestion)(int) = nullptr, *suite;\nEXPORTE(int) lire(void);'),
    ['1 variable noms', '1 variable autres', '2 variable grille', '3 variable gestion', '3 variable suite', '4 function? lire()']);
  assert.deepEqual(dit('static int compteur __attribute__((unused)) = 0;\nalignas(16) float t[4];'), ['1 variable compteur', '2 variable t']);
  // Les noms que donne un « typedef ».
  const types = (d) => symbols(d).filter((s) => s.kind === 'type').map((s) => s.name).join();
  assert.deepEqual(['unsigned char octet, *octets', 'char Nom[MAX_NOM]', 'int calcul(int a, T *b)', 'void (*rappel)(int code)', 'void (CALLBACK *Rappel)(HWND fenetre)', 'int (Sonde::*methode)(int k)', 'int (*tableau)[4]',
    'std::map<int, Table> Index', '__attribute__((aligned(16))) float Vec4[4]', 'int Vec __attribute__((vector_size(16)))', 'struct Noeud Noeud', 'struct { int a; } __attribute__((packed)) Trame', 'struct { int a; } Lignes[TAILLE], *PLignes', 'enum { A, B } Etat'].map((d) => types(`typedef ${d};`)),
  ['octet,octets', 'Nom', 'calcul', 'rappel', 'Rappel', 'methode', 'tableau', 'Index', 'Vec4', 'Vec', 'Noeud', 'Trame', 'Lignes,PLignes', 'Etat']);

  // Ce qu'une comparaison avec un autre outil, sur des sources réelles, a montré.
  const court = (t) => symbols(t).map((s) => `${s.kind}${s.decl ? '?' : ''} ${s.full}`);
  const phrase = (t) => symbols(t).map((s) => s.text);
  // Une fonction du C dans un fichier C++, sur sa ligne ; ce qui est dans son corps n'est pas à la liste.
  assert.deepEqual(dit('extern "C" int a(void) { int k = 1; return k; }\nextern "C" __declspec(dllexport) int __stdcall b(int x);\nextern "C" {\nint c(void) { return 0; }\n}\nextern "C" int d;'), ['1 function a()', '2 function? b(int x)', '4 function c()', '6 variable? d']);
  // Une variable annoncée, une définie ; le membre statique d'une classe, défini hors d'elle.
  assert.deepEqual(court('extern int a;\nextern int b = 3;\nstruct A { static int n; };\nint A::n = 0;\nstd::map<int, A> geo::A::t;\nT Pile<T>::vide;'), ['variable? a', 'variable b', 'struct A', 'field A::n', 'variable A::n', 'variable geo::A::t', 'variable Pile::vide']);
  // Un type annoncé, ou une variable de ce type.
  assert.deepEqual(court('struct Point;\nstruct Point p, *q;\nclass API Moteur;\nenum class Etat : char;\nunion U u[3];\nstruct Point lire(void);\nclass Moteur m(1);\nextern template class std::vector<int>;\nnamespace fs = std::filesystem;'),
    ['struct? Point', 'variable p', 'variable q', 'class? Moteur', 'enum? Etat', 'variable u', 'function? lire', 'variable m', 'namespace fs']);
  // Une macro devant un type, une fonction ; seule sur sa ligne, elle n'est pas de la déclaration, sauf si elle en porte le type.
  assert.deepEqual(phrase('EXPORTE class A { int a; };\n__attribute__((packed)) struct B { int b; };\nMACRO(x) static struct C { int c; } d;'), ['EXPORTE class A', 'int a', '__attribute__((packed)) struct B', 'int b', 'MACRO(x) static struct C', 'int c', 'struct C d']);
  assert.deepEqual(phrase('Q_OBJECT\nint z;\nDECLARE(x)\nstatic void f() { }\n__BEGIN_DECLS\ntypedef enum { A } E;\nDEBUT(A, B)\n  SUR(1, f)\nFIN()\nint y;'), ['int z', 'static void f()', 'A', 'E', 'int y']);
  assert.deepEqual(phrase('API(void)\nlire(int voie);\nHRESULT\nouvrir(int k) { }\nBOOL\nWINAPI\nDllMain(int k) { }\nDECLARE(int, lire);'), ['API(void) lire(int voie)', 'HRESULT ouvrir(int k)', 'BOOL WINAPI DllMain(int k)']);
  assert.deepEqual(court('struct P { P() NOEXCEPT : x(0) { } int x; };\nEXPORT(int) ecrire(const char *, ...) FORMAT(1, 2);'), ['struct P', 'function P::P', 'field P::x', 'function? ecrire']);
  // Un pointeur de fonction et sa convention d'appel, une référence à un tableau ; une fonction qui rend un pointeur de fonction.
  assert.deepEqual(court('struct Api { Hr (WINAPI *ouvrir)(int); void* (__stdcall* lire)(void*) = nullptr; int (*t)[4]; void (*const p)(int); };\nint (&ref)[3] = t;\nint (*choisir(int k))(int) { return 0; }\nint z;'),
    ['struct Api', 'field Api::ouvrir', 'field Api::lire', 'field Api::t', 'field Api::p', 'variable ref', 'function choisir', 'variable z']);
  // Des valeurs entre parenthèses : une variable, pas une fonction.
  assert.deepEqual(court('Voyant a(true), b(false);\nVoyant c(nullptr);\nVoyant d(&a);\nVoyant e(-1, 2);\nJournal f(chemin.c_str());\nJournal g(app->nom);\nint h(double x = a.b);'), ['variable a', 'variable b', 'variable c', 'variable d', 'variable e', 'variable f', 'variable g', 'function? h']);
  // Les contraintes du C++20.
  assert.deepEqual(phrase('template <class T> requires std::integral<T> && (sizeof(T) > 2) class Pile { };\ntemplate <class T> requires requires (T t) { t + 1; } T somme(T a) { return a; }\ntemplate <class T> requires Grand<T>::value || a::b<T> void g(T t);\ntemplate <class T> concept Grand = sizeof(T) > 4;\ntemplate <class T> T h(T a) requires Grand<T> { return a; }'),
    ['template <class T> requires std::integral<T> && (sizeof(T) > 2) class Pile', 'T somme(T a)', 'void g(T t)', 'template <class T> concept Grand = sizeof(T) > 4', 'T h(T a)']);
  // Les opérateurs ; des noms que le JavaScript connaît aussi ; un corps qu'on ne sait pas nommer ne prend pas la suite.
  assert.deepEqual(court('struct F { int operator() [[nodiscard]] (int a) const; int operator[](int k); void* operator new[](size_t n); operator bool() const; F operator-() const; };'), ['struct F', 'function? F::operator()', 'function? F::operator[]', 'function? F::operator new[]', 'function? F::operator bool', 'function? F::operator-']);
  assert.deepEqual(court('struct A { std::string constructor; std::string toString() const; };\nint ::ecrire(int a) { return a; }\nint lire(p, n) char *p; int n; { int k; }\nint apres(void) { return 1; }'), ['struct A', 'field A::constructor', 'function? A::toString', 'function ecrire', 'function? lire', 'variable n', 'function apres']);
  // Une énumération, ses valeurs et les macros qu'on y écrit ; les branches d'un #if y sont toutes.
  assert.deepEqual(dit('enum Droits {\n#define UN 1\n  Lire = UN, Ecrire = 2,\n#ifdef X\n  Effacer,\n#endif\n  Tout = Lire | Ecrire };\nint t[] = {\n#define V(a) a,\n  V(1)\n};\nint u;'), ['1 enum Droits', '2 macro UN', '3 value Lire', '3 value Ecrire', '5 value Effacer', '7 value Tout', '9 macro V(a)', '8 variable t', '12 variable u']);
  // Le texte d'une déclaration garde les espaces de son auteur, sur une ligne, sans ses commentaires.
  assert.deepEqual(phrase('static  const char *noms[] = { "a", "b" };\nPoint operator-( Point a,\n                 Point b ) ;\nint f(int a/* le premier */,int b = 3<4);\n#define MAX(a, b) ((a) > (b) ? (a) : (b))\n#define N  3 // trois\nauto g(int a) -> int { return a; }\nvoid h() { }\nint x = -1;'),
    ['static const char *noms[] = { "a", "b" }', 'Point operator-(Point a, Point b)', 'int f(int a, int b = 3<4)', '#define MAX(a, b) ((a) > (b) ? (a) : (b))', '#define N 3', 'auto g(int a) -> int', 'void h()', 'int x = -1']);
  // Le commentaire au-dessus d'une déclaration.
  const dessus = (t) => commentAbove(t, t.indexOf('moitie'));
  assert.deepEqual([dessus('int a;\n// Rend la moitié.\n//   En entier.\nint moitie(int n);'), dessus('/// La moitié.\nint moitie(int n);'), dessus('// Autre chose.\n\nint moitie(int n);'), dessus('int moitie(int n);'), dessus('/** @brief La moitié.\n * @param n un nombre\n */\nint moitie(int n);')],
    ['Rend la moitié. En entier.', 'La moitié.', '', '', 'La moitié.']);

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
  assert.equal(local('deux', 'total * y'), 5);                              // le second nom de « auto [un, deux] »
  assert.equal(localAt('int n;\nvoid f() { n = 2; }\n', symbols('int n;\nvoid f() { n = 2; }\n'), 'n', 20), null);     // employée, pas déclarée
  assert.deepEqual([enclosing(list, place('aire(int k) const {')).full, enclosing(list, place('aire(int k) const {') - 1)], ['Point::aire', null]);
  // « § » devant la déclaration où mener, « | » devant le mot dont on part ; sans « § », ce mot n'est pas une variable d'ici.
  const mene = (texte) => {
    const net = texte.replace(/[§|](?=\w)/g, '');
    const [ici, voulu] = [texte.replace(/§/g, '').search(/\|(?=\w)/), texte.replace(/\|(?=\w)/g, '').indexOf('§')];
    const lu = localAt(net, symbols(net), /^\w+/.exec(net.slice(ici))[0], ici);
    assert.equal(lu?.at ?? -1, voulu, `${texte} : ${lu ? net.slice(lu.at - 12, lu.at + 8) : 'rien'}`);
  };
  [
    // La forme d'une déclaration : un type, puis des noms.
    'void f(int d, Point *§c) { |c++; }', 'void f() { int i, *§j, k[3]; *|j = 1; }', 'void f() { int i, *j, §k[3]; |k[0] = 1; }', 'void f() { int a = g(1, 2), §b = 3; |b++; }',
    'void f() { std::map<int, std::vector<int>> §m; |m.clear(); }', 'int f(int (*§b)(int)) { return |b(1); }', 'void f() { int (&§t)[3] = u; |t[0]++; }', 'void f() { static const char *const §noms[] = { "a" }; g(|noms[0]); }',
    'void f() { [[maybe_unused]] const int §n = 1; g(|n); }', 'void f() { int §n __attribute__((unused)) = 1; g(|n); }', 'void f() { unsigned __int64 §n = 1; g(|n); }', 'void f() { decltype(x) §y = x; |y++; }',
    'void f() { auto &[a, §b] = g(); |b++; }', 'void f() { T::Nom §n{1}; |n++; }', 'void f() { Q_UNUSED(a) int §b = 2; |b++; }', 'void f() { Suite<!C> §s; |s++; }',
    'void f() { Suite<(N > 2)> §s; |s++; }', 'void f() { unsigned long §n = 1; |n++; }', 'void f() { const Point &§p{q}; |p.x; }', 'void f() { struct stat §st = { 0 }; |st.x = 1; }', 'int f(std::map<T, int> m, int §n) { return |n; }',
    'void f(const Point &§p) { |p.x; }', 'void f() { int (*g)(int) = h, §b = 2; |b++; }', 'void f() { if (x) { g(); } int §n = 1; |n++; }', 'void f() { int a = g<T, b>(x), §c = 2; |c++; }', 'void f() { bool a = x < y, §b = z; |b; }',
    // Sa place : une instruction, un « for », un « if », un « catch », une lambda, une étiquette, un type écrit là.
    'void f() { for (Node *§n = tete; n; n = n->suite) g(|n); }', 'void f() { for (int i = 0, §j = 1; |j < 3; j++) { } }', 'void f() { for (const auto &[cle, §v] : t) g(|v); }', 'void f() { if (Point *§p = trouve()) |p->x = 1; }',
    'void f() { if (Point §p; lit(p)) |p.x = 1; }', 'void f() { if constexpr (int §n = 2; n) g(|n); }', 'void f() { try { g(); } catch (const Erreur &§e) { h(|e); } }', 'void f() { if (x) [[likely]] { int §n = 1; g(|n); } }',
    'void f() { tri(v, [](const Point &a, const Point &§b) { return a.x < |b.x; }); }', 'void f() { auto g = [§n = 1] { return |n; }; }', 'void f() { auto g = [&](int a) -> int { int §b = a; return |b; }; }',
    'void f() { auto g = []<class T>(T §a) { return |a; }; }', 'void f() { if (int §n = g()) h(); else h(|n); }', 'void f() { struct A : B<int> { A(int §n) : B<int>(n) { g(|n); } }; }', 'void f() { enum { §un, deux }; g(|un); }',
    'void f() { switch (x) { case 1: int §n = 2; g(|n); } }', 'int f() { int fin = 0; if (x) goto |fin; g(); §fin: return fin; }', 'int f() { int §fin = 0; if (x) goto fin; g(); fin: return |fin; }',
    'void f() { struct Fin { int c; ~Fin() { int §k = 0; g(|k); } } fin; }', 'void f() { struct A { A(int §n) : x(n), y{n} { g(|n); } }; }', 'void f() { struct §Point { int x; }; |Point p; }', 'void f() { struct { int x; } §s; |s.x = 1; }',
    'void f() { enum { un, §deux = 3 }; g(|deux); }', 'void f() { using §Nom = int; |Nom n; }', 'void f() { typedef struct { int x; } §P; |P p; }',
    'struct A { A(int §n) : x(n), y{|n} { } };', 'auto f(int §a) -> std::vector<int> { return g(|a); }', 'struct A { bool operator()(int §a) { return |a; } };',
    // Le même nom deux fois : celui qu'on voit d'ici.
    'void f() { for (int i = 0; i < 3; i++) { } for (int §i = 0; i < 3; i++) g(|i); }', 'void f() { int §n = 1; { int n = 2; g(n); } g(|n); }', 'void f() { int n = 1; { int §n = 2; g(|n); } g(n); }',
    'void f() { int §i = 9; for (int i = 0; i < 3; i++) if (i) g(i); else h(i); h(|i); }', 'void f() { int §n = 1; auto g = [](int n) { return n; }; g(|n); }',
    'void f() { int §i = 9; for (int i = 0; i < 3; i++) { g(i); } h(|i); }',
    // Un nom employé, pas déclaré.
    'void f() { g(a, |b); b++; }', 'void f() { x = a * |b; }', 'void f() { if (a && |b) g(); }', 'void f() { while (a & |b) g(); }', 'void f() { g(a & |b, 1); }', 'int f() { return a * |b; }', 'void f() { t[|i] = 1; }',
    'void f() { ok && |g(); }', 'void f() { for (int i = 0; i < n && j > |m; i++) { } }', 'void f() { Point p = { a * |b, 1 }; }', 'Point f() { return (Point){ a * |b, 1 }; }', 'void f() { g((Point){ a * |b, 1 }); }', 'void f() { x = c ? a * b : d * |e; }', 'void f() { cout << a * |b; }', 'void f() { { int n = 1; } g(|n); }',
    'void f() { i < n && j > |m; }', 'void f() { i < n || j > |m; }', 'void f() { if (a * |b) g(); }', 'void f() { a & |b; }', 'void f() { Point p = { { a * |b, 1 }, 2 }; }', 'struct A { A(int a) : x{c * |d, 1} { } };',
  ].forEach(mene);
  assert.equal(localAt('int n;\nvoid f() { int n; }', symbols('int n;\nvoid f() { int n; }'), 'n', 4), null);           // hors d'une fonction
  assert.deepEqual(localsOf('void f(int a, int) { a * b; }', symbols('void f(int a, int) { a * b; }')[0]).list.map((x) => x.name), ['a', 'b']);      // comme pour le C++, « a * b; » en est une
  const tous = (mot) => list.filter((s) => s.name === mot).map((symbol) => ({ file: 'a.cpp', symbol }));
  const vers = (mot, o) => choose(tous(mot), { file: 'a.cpp', at: -1, ...o }).map((x) => `${x.symbol.line}${x.symbol.decl ? '?' : ''}`).join();
  assert.equal(vers('aire'), '9');                                          // seule, la fonction libre
  assert.equal(vers('aire', { member: true }), '2');
  assert.equal(vers('aire', { qualifier: 'Point' }), '2');
  assert.equal(vers('aire', { at: place('aire(int k) const {') }), '1?');     // de la définition, la déclaration
  assert.equal(vers('aire', { at: place('aire(double r);') }), '9');          // et l'inverse
  assert.equal(vers('Point'), '1');                                        // la classe, pas son constructeur
  assert.equal(vers('y', { scope: enclosing(list, place('y + un')).full }), '1');
  // Des surcharges sans nom de paramètre, et un « * » écrit ailleurs : de la définition, sa déclaration à elle, et l'inverse.
  const place2 = (t, nom, ici = -1, o = {}) => choose(symbols(t).filter((s) => s.name === nom).map((symbol) => ({ file: 'a.cpp', symbol })), { file: 'a.cpp', at: ici, ...o }).map((x) => `${x.symbol.line} ${x.symbol.kind}`);
  const surcharges = 'void f(int);\nvoid f(double, char*);\nvoid f(double d, char *nom) { }\nvoid f(int n) { }\n';
  assert.deepEqual([3, 4, 1, 2].map((ligne) => place2(surcharges, 'f', keys.placeOfLine(surcharges, ligne) + 5)), [['2 function'], ['1 function'], ['4 function'], ['3 function']]);
  // Une classe plutôt que ses constructeurs, une définition plutôt que l'annonce ; un espace de noms, s'il n'y a que lui.
  assert.deepEqual([place2('struct P;\nstruct P { P(); P(int); };\nP::P() { }\n', 'P'), place2('extern int n;\nint n = 2;\n', 'n'), place2('namespace geo { }', 'geo'), place2('namespace n { }\nint n;', 'n')], [['2 struct'], ['2 variable'], ['1 namespace'], ['2 variable']]);
  assert.deepEqual([place2('struct A { static int n; };\nint A::n = 0;\n', 'n', 22), place2('struct A { static int n; };\nint A::n = 0;\n', 'n', 35)], [['2 variable'], ['1 field']]);
  // Dans une méthode, un nom que sa classe n'a pas : celui qui est libre, pas le membre d'une autre.
  const deux = symbols('struct A { void va(); };\nstruct B { int lire(); };\nint B::lire() { return 1; }\nint lire() { return 2; }\n').filter((s) => s.name === 'lire').map((symbol) => ({ file: 'b.cpp', symbol }));
  assert.deepEqual(choose(deux, { file: 'b.cpp', at: -1, scope: 'A::va' }).map((x) => x.symbol.line), [4]);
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
  // Ce qu'un en-tête demande de plus que le compilateur.
  const dit = (n, o) => headerNote(n, o)?.[0] || '';
  assert.deepEqual([dit('span'), dit('span', { standard: 'c++20' }), dit('print', { standard: 'c++20' }), dit('print', { standard: 'c++23' }), dit('stdbit.h')], ['Demande le C++20', '', 'Demande le C++23', '', 'Demande le C23']);
  assert.deepEqual([dit('windows.h'), dit('windows.h', { windows: true }), dit('winsock2.h', { windows: true })], ['Sous Windows seulement', '', 'À lier : ws2_32']);
  assert.deepEqual(['vector', 'stdio.h', 'unistd.h', 'sys/socket.h', 'QTimer', 'sqlite3.h', 'boost/asio.hpp', 'archive_entry.h', 'inconnu.h', 'constructor'].map((n) => dit(n)),
    ['', '', '', 'Pas sous Windows', 'Vient avec Qt', 'Vient avec SQLite', 'Vient avec Boost', 'Vient avec libarchive', '', '']);
  assert.deepEqual([dit('threads.h', { windows: true }), dit('scope', { standard: 'c++26' }), dit('pthread.h', { windows: true })], ['Selon le compilateur', 'Pas dans la norme', '']);
  assert.ok(headerNote('sqlite3.h')[1].includes('sqlite3 parmi les bibliothèques') && headerNote('boost/asio.hpp')[1].includes('rien n\'est à lier'));
}

// --- Les fichiers neufs --------------------------------------------------------------------------------------

{
  assert.deepEqual([classOf('ma-sonde'), classOf('Capteur'), identOf('3d-vue')], ['MaSonde', 'Capteur', '_3d_vue']);
  // L'en-tête d'une source, la source d'un en-tête : du même nom, la plus proche ; un .inl passe après un .h.
  const fichiers = ['main.cpp', 'sonde.h', 'usb/sonde.h', 'usb/sonde.inl', 'usb/sonde.cpp', 'src/sonde.c', 'inc/usb/trame.hpp', 'src/usb/trame.cpp', 'notes.txt'];
  const moitie = (nom) => otherHalf(nom, fichiers);
  assert.deepEqual(['usb/sonde.cpp', 'usb/sonde.h', 'sonde.h', 'src/sonde.c', 'src/usb/trame.cpp', 'inc/usb/trame.hpp', 'main.cpp', 'notes.txt'].map(moitie),
    ['usb/sonde.h', 'usb/sonde.cpp', 'src/sonde.c', 'sonde.h', 'inc/usb/trame.hpp', 'src/usb/trame.cpp', '', '']);
  for (const { id, cpp } of SKELETONS) {
    for (const c of cpp ? ['cpp'] : ['cpp', 'c']) {
      for (const f of skeletonFiles(id, `sous/essai.${c}`)) {
        assert.ok(f.name.startsWith('sous/essai.'), f.name);
        if (f.text) assert.deepEqual(problems(f.text, { mode: 'code', file: true }), [], `${id} ${f.name}`);
      }
    }
  }
  assert.deepEqual(skeletonFiles('module', 'a/b.c').map((f) => f.name), ['a/b.h', 'a/b.c']);
  // Du C dans un .c, du C++ ailleurs ; une classe n'est proposée qu'en C++.
  const porte = (id, signe) => ['c', 'cpp'].map((x) => skeletonFiles(id, `essai.${x}`).some((f) => f.text.includes(signe)));
  assert.deepEqual([porte('main', '<stdio.h>'), porte('main', '<iostream>'), porte('module', 'extern "C"'), porte('winmain', 'NULL'), porte('dllmain', 'NULL')], [[true, false], [false, true], [true, false], [true, false], [true, false]]);
  assert.deepEqual(SKELETONS.filter((k) => k.cpp).map((k) => k.id), ['class']);
}

// --- L'explorateur de bibliothèques : un appel et ses #include ------------------------------------------------------

// Les changements faits l'un après l'autre, et le curseur à la fin.
const faits = (texte, liste) => {
  let t = texte;
  for (const c of liste) t = applique(t, c);
  const { a, b } = liste[liste.length - 1];
  return ecrit(t, a, b);
};
const mis = (avant, ...reste) => {
  const [t, a, b] = lu(avant);
  return faits(t, lib.insertion(t, a, b, ...reste));
};
{
  const find = { name: 'std::find', kind: 'function', returns: 'It', insert: 'std::find({{debut}}, {{valeur}})', header: 'algorithm', params: [['debut', 'It', '', 'v.begin()'], ['valeur', 'T', '', '0']] };
  const bloc = { name: 'Test', kind: 'snippet', insert: '#include <memory>\n#include <algorithm>\n\nif ({{ici}})\n{\n    f();\n}\n', params: [['ici', '', '', 'ok']] };
  const dans = (corps, tete = '') => `${tete}int f()\n{\n${corps}}\n`;
  const A = '#include <algorithm>\n\n';
  // Une instruction sur une ligne vide, avec sa cible ; l'appel seul dans une expression ; sa ligne à lui après une instruction.
  assert.equal(mis(dans('    |\n'), find, { valeur: '42' }, 'auto it'), dans('    auto it = std::find(v.begin(), 42);|\n', A));
  assert.equal(mis(dans('|\n'), find), dans('    std::find(v.begin(), 0);|\n', A));                  // au bord d'une ligne vide : le retrait d'au-dessus
  assert.equal(mis(dans('    a();\n|\n'), find), dans('    a();\n    std::find(v.begin(), 0);|\n', A));
  assert.equal(mis('int f() { return |; }\n', find, {}, 'x'), A + 'int f() { return std::find(v.begin(), 0)|; }\n');
  assert.equal(mis(dans('    a();   |\n'), find), dans('    a();\n    std::find(v.begin(), 0);|\n', A));
  assert.equal(mis('int f()\n{|\n}\n', find), dans('    std::find(v.begin(), 0);|\n', A));
  assert.equal(mis(dans('    x = |a|;\n'), find), dans('    x = std::find(v.begin(), 0)|;\n', A));        // la sélection est remplacée
  // Plusieurs lignes prennent le retrait de la place ; leurs #include montent en tête.
  assert.equal(mis(dans('    a();|\n'), bloc), dans('    a();\n    if (ok)\n    {\n        f();\n    }|\n', '#include <memory>\n' + A));
  assert.equal(mis('|', bloc), '#include <memory>\n#include <algorithm>\n\nif (ok)\n{\n    f();\n}\n|');
  assert.equal(mis('  \n|', find), A + 'std::find(v.begin(), 0);\n|');

  assert.equal(mis(dans('    |x;\n'), find), dans('    std::find(v.begin(), 0)|x;\n', A));                 // du code suit : l'appel seul
  // Un extrait et ce qui est choisi : il l'entoure, au retrait de sa place, s'il a la marque du curseur ; il le remplace, sinon.
  const si = { name: 'si', kind: 'snippet', insert: 'if (ok) {\n    {{|}}\n}\n', params: [] };
  assert.equal(mis(dans('    |a();\n    b();|\n'), si), dans('    if (ok) {\n        a();\n        b();|\n    }\n'));
  assert.equal(mis(dans('|    a();\n|    b();\n'), si), dans('    if (ok) {\n        a();|\n    }\n    b();\n'));
  assert.equal(mis(dans('    |\n'), si), dans('    if (ok) {\n        |\n    }\n'));
  assert.equal(mis(dans('    x = |a|;\n'), { ...si, insert: 'b + c' }), dans('    x = b + c|;\n'));
  assert.equal(mis(dans('    |\n'), { ...si, insert: '{{|}}// fin' }), dans('    |// fin\n'));
  assert.equal(mis(dans('    x();\n|\n    a();|\n'), si), dans('    x();\n    if (ok) {\n\n        a();|\n    }\n'));                 // la sélection commence par une ligne vide
  assert.deepEqual([lib.callText({ ...si, insert: 'a {{|}}b' }), lib.callText({ ...si, make: ({ n }) => `f(${n}){{|}}`, params: [['n', '', '', '3']] })], ['ab', 'f(3)']);      // hors d'un fichier, sans la marque
  // Ce qui s'appelle : une expression, pas une instruction ni plusieurs lignes, ni une classe.
  assert.deepEqual([{ kind: 'function', name: 'f' }, { kind: 'function', insert: 'f();' }, { kind: 'function', insert: 'a\nb' }, { kind: 'class', name: 'X' }, { kind: 'macro', insert: 'M(1) ' }].map(lib.isCall), [true, false, false, false, true]);

  // Un argument vidé s'en va s'il est le dernier ; ailleurs, il reprend sa valeur.
  assert.equal(lib.callText(find, { valeur: ' ' }), 'std::find(v.begin())');
  assert.equal(lib.callText(find, { debut: '' }), 'std::find(v.begin(), 0)');
  const choix = { name: 'g', kind: 'function', returns: 'void', insert: 'g({{quoi}})', params: [['quoi', '', '', 'nom', { map: { nom: '"{{n}}"', rang: 'R({{k}})' } }], ['n', '', '', 'f', { when: ['quoi', 'nom'] }], ['k', '', '', '1', { when: ['quoi', 'rang'] }]] };
  assert.deepEqual([lib.callText(choix), lib.callText(choix, { quoi: 'rang', k: '7' })], ['g("f")', 'g(R(7))']);
  const p = lib.paramsOf(choix);
  assert.deepEqual(p.map((x) => lib.isUsed(x, p, { quoi: 'rang' })), [true, false, true]);
  assert.deepEqual([lib.givesValue(find), lib.givesValue(choix), lib.statement(choix, {}, 'x')], [true, false, 'g("f");']);

  // Où va un #include : après ceux de sa sorte, hors des #if ; sous un commentaire de tête, un « #pragma once », une garde ;
  // <winsock2.h> avant <windows.h>, sans quoi rien ne se compile.
  const inclut = (texte, ...noms) => faits(texte, lib.withIncludes(texte, { from: texte.length, to: texte.length, text: '' }, noms.map((n) => ({ name: n.replace(/"/g, ''), quoted: n.startsWith('"') })))).replace('|', '');
  assert.equal(inclut('#include "a.h"\n#include <vector>\n\nint a;\n', 'map', '"b.h"'), '#include "a.h"\n#include "b.h"\n#include <vector>\n#include <map>\n\nint a;\n');
  assert.equal(inclut('#include <a>\n#ifdef _WIN32\n#include <windows.h>\n#endif\nint a;\n', 'map'), '#include <a>\n#include <map>\n#ifdef _WIN32\n#include <windows.h>\n#endif\nint a;\n');
  assert.equal(inclut('// Mon fichier.\n// À moi.\nint a;\n', 'map'), '// Mon fichier.\n// À moi.\n\n#include <map>\n\nint a;\n');
  assert.equal(inclut('/*\n * Mon fichier.\n */\n#pragma once\n\nint a;\n', 'map'), '/*\n * Mon fichier.\n */\n#pragma once\n\n#include <map>\n\nint a;\n');
  assert.equal(inclut('#ifndef A_H\n#define A_H\n\nint a;\n#endif\n', 'map'), '#ifndef A_H\n#define A_H\n\n#include <map>\n\nint a;\n#endif\n');
  // Une garde va jusqu'au bout du fichier : une valeur d'office n'en est pas une, et l'en-tête ne s'y met pas.
  assert.equal(inclut('#ifndef A_H // garde\n#define A_H 1\nint a;\n#if B\n#endif\n#endif // A_H\n\n/* fin\n */\n', 'map'), '#ifndef A_H // garde\n#define A_H 1\n\n#include <map>\n\nint a;\n#if B\n#endif\n#endif // A_H\n\n/* fin\n */\n');
  assert.equal(inclut('#ifndef A_H\n#define A_H\n', 'map'), '#ifndef A_H\n#define A_H\n\n#include <map>\n');                // pas encore fermée
  assert.equal(inclut('#ifndef TAILLE\n// Des octets.\n#define TAILLE 10\n#endif\nint a;\n', 'map'), '#include <map>\n\n#ifndef TAILLE\n// Des octets.\n#define TAILLE 10\n#endif\nint a;\n');
  assert.equal(inclut('#ifdef _WIN32\n#define _X 1\n#endif\nint a;\n', 'map'), '#include <map>\n\n#ifdef _WIN32\n#define _X 1\n#endif\nint a;\n');
  // Après le début du code, un #include n'est plus une place : une liste dans une accolade, ce que l'outil moc de Qt écrit, un texte.
  assert.equal(inclut('#include <stdio.h>\nenum Code {\n#include "codes.def"\n};\n', '"mien.h'), '#include <stdio.h>\n#include "mien.h"\nenum Code {\n#include "codes.def"\n};\n');
  assert.equal(inclut('#define DIT(x) \\\n    f(x)\n#include <QTimer>\nclass A { };\n#include "main.moc"\n', '"mien.h', 'map'), '#define DIT(x) \\\n    f(x)\n#include <QTimer>\n#include "mien.h"\n#include <map>\nclass A { };\n#include "main.moc"\n');
  assert.equal(inclut('const char* const t = R"(\n#include <cstdio>\n)";\n', 'map'), '#include <map>\n\nconst char* const t = R"(\n#include <cstdio>\n)";\n');
  // Ce qu'un en-tête regarde se définit avant lui ; une constante du programme, après.
  assert.equal(inclut('// Titre\n#define _USE_MATH_DEFINES\n#define NOMINMAX\nint a;\n', 'cmath'), '// Titre\n#define _USE_MATH_DEFINES\n#define NOMINMAX\n\n#include <cmath>\n\nint a;\n');
  assert.equal(inclut('#define TAILLE 10\nint a;\n', 'map'), '#include <map>\n\n#define TAILLE 10\nint a;\n');
  assert.equal(inclut('#pragma pack(1)\nint a;\n', 'map'), '#include <map>\n\n#pragma pack(1)\nint a;\n');
  assert.equal(inclut('#include <windows.h>\nint a;\n', 'winsock2.h'), '#include <winsock2.h>\n#include <windows.h>\nint a;\n');
  assert.equal(inclut('#include <a>', 'map'), '#include <a>\n#include <map>\n');
  assert.equal(inclut('#include <a>\n#include <b>\nint a;\n', '"mien.h'), '#include <a>\n#include <b>\n#include "mien.h"\nint a;\n');
  const manque = (texte, noms, deja) => lib.missingHeaders(texte, noms.map((name) => ({ name, quoted: false })), deja).map((x) => x.name);
  assert.deepEqual(manque('#include <math.h>\n', ['cmath', 'map', 'map']), ['map']);
  assert.deepEqual(manque('', ['cstdio', 'map'], ['stdio.h']), ['map']);

  // Une fonction d'un en-tête du projet, avec son commentaire.
  const h = `#pragma once
// Un autre propos.

/** Lit la mesure d'une voie.
 *
 *  @param voie la voie
 */
double lire(int voie, const char *nom = "a, b", double seuil[4]);
/* La moyenne
   d'un tableau. */
static inline float moyenne(const std::vector<float> &valeurs, int (*rappel)(int, void *), std::function<void(int)> fin = {});
int deux(void); void journal(const char *format, ...);
namespace geo { double aire(const P &, unsigned, long long n); }
#define CARRE(x) ((x) * (x))
`;
  const e = symbols(h).filter((s) => ['function', 'macro'].includes(s.kind)).map((s) => lib.ownEntry(s, 'sous/a.h', commentAbove(h, s.at)));
  assert.deepEqual(e.map((x) => lib.statement(x, {}, 'r')), ['r = lire(voie, "a, b", seuil);', 'r = moyenne(valeurs, rappel, {});', 'r = deux();', 'journal(format);', 'r = geo::aire(arg1, arg2, n);', 'CARRE(x);']);
  assert.deepEqual(e.map((x) => x.what), ['Lit la mesure d\'une voie.', 'La moyenne d\'un tableau.', '', '', '', '']);
  assert.deepEqual(e.map((x) => x.returns), ['double', 'float', 'int', 'void', 'double', '']);
  assert.deepEqual(e[0].params.map((x) => x[1]), ['int', 'const char *', 'double[4]']);
  assert.equal(mis('#include "a.h"\n|\n', e[2]), '#include "a.h"\n#include "sous/a.h"\ndeux();|\n');
}

// --- Les fiches, et leur recherche --------------------------------------------------------------------------------

{
  const banque = (nom) => prepare(JSON.parse(readFileSync(new URL(`../web/bib/${nom}.json`, import.meta.url), 'utf8')));
  const [c, cpp, qt] = ['c', 'cpp', 'qt'].map(banque);
  assert.ok(c.entries.length > 1000 && cpp.entries.length > 2000 && qt.entries.length > 100);
  assert.equal(cpp.libraries.reduce((n, l) => n + l.count, 0), cpp.entries.length);
  for (const { entries } of [c, cpp, qt]) {
    for (const e of entries) {
      const p = lib.paramsOf(e);
      const vu = lib.callText(e);
      // Rien d'un modèle ne reste dans ce qu'on insère, chaque paramètre y a sa place, et ses choix sont des listes.
      assert.ok(vu && !/\{\{\w+\}\}/.test(vu.replace(/\{\{\d/g, '')), e.name);
      for (const x of p) {
        const partout = [e.insert || '', ...p.flatMap((y) => Object.values(y.map || {}))].join('\n');
        assert.ok(partout.includes(`{{${x.name}}}`), `${e.name} : ${x.name}`);
        assert.ok(!x.options || (Array.isArray(x.options) && x.options.every(([v]) => typeof v === 'string')), `${e.name} : ${x.name}`);
        assert.ok(!x.when || p.some((y) => y.name === x.when[0]), `${e.name} : ${x.name}`);
      }
      // Une chaîne ne tient ni un vrai retour à la ligne ni une vraie tabulation ; un tableau s'écrit après son nom.
      assert.ok(tokenize(vu).every((t) => t.type !== 'string' || /^R"|^<.*>$/.test(t.text) || (/^\S*".*"\S*$/.test(t.text) && !t.text.includes('\t'))), e.name);
      assert.ok(!/^[^=(/]*\w\[\w+\] (?!__)\w+/m.test(vu.replace(/__declspec\(align\(\d+\)\)/g, '')), e.name);
      // Dans ses remarques, le code est entre ``` : hors d'eux, des phrases.
      const morceaux = (e.more || '').split('```');
      assert.ok(morceaux.length % 2 && !morceaux.some((m, k) => !(k % 2) && /^(#\s*(include|if|ifdef|ifndef|endif|define)\b|\}|\{)/m.test(m)), e.name);
    }
  }
  const tout = [...cpp.entries, ...qt.entries, ...c.entries];
  // Un en-tête que nomme une fiche est de la norme, ou la fiche dit d'où il vient ; les autres sont de POSIX, et MinGW-w64 les a.
  const norme = new Set([...headersFor({ c: true }), ...headersFor({ standard: 'c++20' })].map(([n]) => n));
  const autres = new Set(tout.flatMap((e) => lib.headersOf(e)).filter((x) => !x.quoted && !norme.has(x.name) && !headerNote(x.name)).map((x) => x.name));
  assert.deepEqual([...autres].sort(), ['dirent.h', 'fcntl.h', 'getopt.h', 'libgen.h', 'pthread.h', 'semaphore.h', 'sys/file.h', 'sys/stat.h', 'sys/time.h', 'unistd.h']);
  const premiers = (q, n = 1) => searchEntries(tout, q).slice(0, n).map((e) => e.name);
  assert.deepEqual([premiers('fopen'), premiers('std::sort'), premiers('QTimer'), premiers('MÉMOIRE zzz')], [['fopen'], ['std::sort'], ['QTimer'], []]);
  assert.ok(premiers('trier', 3).includes('std::sort') && premiers('find', 6).includes('std::find'));      // les groupes sont en français
  const nom = (mot, o) => entryNamed(tout, mot, o)?.name;
  assert.deepEqual([nom('sort', { qualifier: 'std' }), nom('sort', { qualifier: 'ranges' }), nom('fopen'), nom('vector'), nom('zzz')], ['std::sort', 'std::ranges::sort', 'fopen', 'std::vector<T>', undefined]);
  assert.ok(nom('push_back', { member: true }).endsWith('.push_back'));
  assert.equal(nom('push_back'), undefined);
  // L'ordre d'une recherche : le nom même, ce qu'il commence, ce qui le contient, ce qui le dit seulement, dans l'ordre du
  // rangement ; à rang égal, le nom le plus court. Une méthode ne répond qu'après « . ».
  const petite = prepare({ choices: [], libraries: [{ name: 'Lib', groups: [{ name: 'Groupe', entries: [
    { name: 'refind', kind: 'function' }, { name: 'chercher_partout', kind: 'function', what: 'Comme find.' }, { name: 'voir', kind: 'function', what: 'Un find de plus.' }, { name: 'std::find_if_not', kind: 'function' },
    { name: 'find::autre', kind: 'function' }, { name: 'std::find_if', kind: 'function' }, { name: 'std::ranges::find', kind: 'function' }, { name: 'std::find', kind: 'function', header: 'algorithm' }, { name: 'v.find', kind: 'function' },
    { name: 'taille', kind: 'method' }, { name: 'std::voir', kind: 'function' }] }] }] }).entries;
  assert.deepEqual(searchEntries(petite, 'find').map((e) => e.name), ['v.find', 'std::find', 'std::ranges::find', 'find::autre', 'std::find_if', 'std::find_if_not', 'refind', 'chercher_partout', 'voir']);
  assert.equal(entryNamed([...petite].reverse(), 'voir').name, 'voir');      // le nom même, avant celui de std
  assert.deepEqual([searchEntries(petite, ''), searchEntries(petite, 'ALGO').map((e) => e.name), searchEntries(petite, 'find not').map((e) => e.name)], [[], ['std::find'], ['std::find_if_not']]);
  assert.deepEqual([entryNamed(petite, 'find').name, entryNamed(petite, 'find', { member: true }).name, entryNamed(petite, 'taille'), entryNamed(petite, 'taille', { member: true }).name], ['std::find', 'v.find', null, 'taille']);
  const offre = (e) => { const x = libraryNames([{ header: 'a.h', path: [], ...e }], { c: false, included: ['a.h'], standard: [] }).get('f'); return [x.params, x.label, x.what]; };
  assert.deepEqual([offre({ name: 'f', kind: 'function', insert: 'f({{a}}, {{b}}, {{c}})', params: [['a', 'int', '', ''], ['b', '...', '', ''], ['c', '', '', '']], what: 'Fait.' }), offre({ name: 'f', kind: 'class' }), offre({ name: 'f', kind: 'constant', insert: 'f' })],
    [[['int a', '...', 'c'], 'f(int a, ..., c)', 'Fait.'], [null, 'f', ''], [null, 'f', '']]);
  // La complétion : la bibliothèque standard toujours, une autre quand son en-tête est inclus ; du C seul dans un fichier C.
  const standard = ['algorithm', 'vector', 'stdio.h', 'cstdio'];
  const noms = (o) => libraryNames(o.c ? c.entries : tout, { c: false, included: [], standard, ...o });
  assert.deepEqual([noms({}).get('sort').insert, noms({}).get('vector').params, noms({}).has('sqlite3_open_v2'), noms({ included: ['sqlite3.h'] }).has('sqlite3_open_v2')], ['std::sort', null, false, true]);
  assert.deepEqual([noms({ c: true }).get('fopen').params, noms({ c: true }).has('sort')], [['const char * filename', 'const char * mode'], false]);
}

// --- Les convertisseurs -------------------------------------------------------------------------------------

{
  // Une couleur : chaque écriture se relit, dans la même écriture.
  const { readColor, writeColor, colorAt, COLOR_FORMATS } = conv;
  const orange = { r: 255, g: 136, b: 0, a: 255 };
  const ecritures = COLOR_FORMATS.map(([id]) => writeColor(orange, id));
  assert.deepEqual(ecritures, ['#FF8800', '0xFF8800', '0xFFFF8800', '16746496', 'rgb(255, 136, 0)', 'rgba(255, 136, 0, 1)', '255, 136, 0', '255, 136, 0, 255', '{ 255, 136, 0, 255 }',
    '1.000f, 0.533f, 0.000f, 1.000f', 'RGB(255, 136, 0)', 'QColor(255, 136, 0)']);
  COLOR_FORMATS.forEach(([id], k) => assert.deepEqual(readColor(ecritures[k]), { ...orange, format: id }, id));
  const voile = { ...orange, a: 128 };
  for (const id of ['#', '0xa', 'rgba', 'list4', 'brace', 'float', 'QColor']) assert.equal(readColor(writeColor(voile, id)).a, 128, id);
  assert.deepEqual(['#f80', 'RGB(255,136,0)', '(SDL_Color){ 255, 136, 0, 255 }', '1, 0.5333, 0.f'].map((t) => { const c = readColor(t); return [c.r, c.g, c.b]; }), Array(4).fill([255, 136, 0]));
  assert.deepEqual(['', 'bleu', '#12345', '256, 0, 0', 'RGB(1, 2)', '1.5, 0, 0', '99999999', 'RGB 1, 2, 3'].map(readColor), Array(8).fill(null));
  const ligne = '  fond = "#FF8800"; bord = 0x336699; n = 0x12345;';
  assert.deepEqual([4, 12, 18].map((a) => colorAt(ligne, a)?.from), [undefined, 10, undefined]);
  assert.deepEqual([colorAt(ligne, 13).sure, colorAt(ligne, ligne.indexOf('336')).sure, colorAt(ligne, ligne.indexOf('12345'))], [true, false, null]);
  assert.deepEqual([colorAt('#fff\n#000', 4).color.r, colorAt('#fff\n#000', 5).color.r, colorAt('a #fff', 2).from, colorAt('a #fff', 1)], [255, 0, 2, null]);      // au bord de la couleur, au bout de sa ligne
}

{
  // Un nombre : ce que vaut un calcul du C, sur tant de bits, et ce qui ne se lit pas.
  const { readNumber, numberForms, numberAt, bitsShown, bitsFor } = conv;
  const vaut = (t, bits) => { const { value, error } = readNumber(t, bits); return error === undefined ? Number(value) : error; };
  const sommes = { '0xF0 | 3': 243, '1 << 5': 32, '~0x0F': -16, "'A' + 1": 66, '41h': 65, '1010b': 10, "1'000'000": 1000000, '017': 15, '(40 + 2) * 10 - 7 / 2': 417, '-5 % 3': -2, '7 & 3 ^ 1': 2, '0xFFu': 255, "'\\n'": 10, 'rol(0x80000001, 1)': 3, 'ror(3, 1)': 2147483649, 'gray(0b1101)': 9, '+5': 5, '-(+3)': -3 };
  assert.deepEqual(Object.keys(sommes).map((t) => vaut(t)), Object.values(sommes));
  assert.equal(vaut('rol(0x81, 4)', 8), 0x18);
  assert.equal(vaut('3.14'), 0x4048F5C3);
  assert.equal(readNumber('1,5e3').real, 1500);
  for (const t of ['1 +', '(1', '1 / 0', '08', '0xZZ', '2 3', '1 << 300', 'abc', '* 2']) assert.equal(typeof vaut(t), 'string', t);
  assert.equal(readNumber('  ').error, '');
  const formes = (v, o) => Object.fromEntries(numberForms(v, o).map((f) => [f.id, f.text]));
  assert.deepEqual(formes(-2n, { bits: 16, signed: true, marks: true }), { dec: '-2', hex: '0xFFFE', bin: "0b1111'1111'1111'1110", oct: '0177776', big: '0xFF, 0xFE', little: '0xFE, 0xFF', gray: "0b1000'0000'0000'0001", mirror: "0b0111'1111'1111'1111" });
  assert.deepEqual([formes(65n, { bits: 8 }).char, formes(-2n, { bits: 8 }).dec, formes(0x4048F5C3n).real, formes(1n << 63n, { bits: 64, signed: true }).dec], ["'A'", '254', '3.14f', '(-9223372036854775807LL - 1)']);
  assert.deepEqual([bitsShown('0xFF'), bitsShown('0x12345'), bitsShown('300'), bitsShown('5000000000'), bitsFor(300n), bitsFor(-129n), bitsFor(1n << 64n)], [8, 32, 32, 64, 16, 16, 0]);
  // Ce qui ne s'affiche que s'il y a lieu ; un float s'écrit au plus court, neuf chiffres s'il les faut.
  assert.deepEqual([31n, 32n, 126n, 127n].map((v) => formes(v, { bits: 8 }).char), [undefined, "' '", "'~'", undefined]);
  assert.deepEqual([formes(5n, { bits: 8 }).bin, formes(5n, { bits: 8 }).big, formes(5n, { bits: 8 }).real, formes(0x4121225cn).real, formes(0x3dcccccdn).real, formes(0x7f800000n).real, formes(0xff800000n).real], ['0b00000101', undefined, undefined, '10.0708885f', '0.1f', 'INFINITY', '-INFINITY']);
  assert.deepEqual([-128n, -129n, 255n, 256n, -(1n << 31n)].map((v) => bitsFor(v)), [8, 16, 8, 16, 32]);
  assert.deepEqual([formes(1n, { bits: 32 }), formes(1n, { bits: 64 })].map((x) => typeof x.real), ['string', 'string']);
  assert.deepEqual(['1/0', '1%0', '4/2', '5%3'].map((t) => readNumber(t).error || readNumber(t).value), ['Division par zéro.', 'Division par zéro.', 2n, 2n]);
  assert.deepEqual([numberAt('a = 42\n7', 4).text, numberAt('a = 42\n7', 6).text, numberAt('a = 42\n7', 7).text, numberAt('a = 42\n7', 3)], ['42', '42', '7', null]);      // à ses deux bords
  const ligne = "x1 = 0x1F + 42u; c = 'b'; v2 = 1.5f;";
  assert.deepEqual(['1F', '42', "'b'", '1.5', 'x1', 'v2'].map((m) => numberAt(ligne, ligne.indexOf(m) + 1)?.text), ['0x1F', '42u', "'b'", '1.5f', undefined, undefined]);
}

{
  // Des caractères, dans les deux sens, sous quatre codages.
  const { valuesOf, textOf, writeValues, readValues, cString, characterTable, searchCharacters, ENCODINGS } = conv;
  for (const [id] of ENCODINGS) assert.equal(textOf(readValues(writeValues(valuesOf('Été 5 €', id), 'hex', ', '), id), id), 'Été 5 €', id);
  assert.deepEqual(valuesOf('é€', 'utf8'), [0xC3, 0xA9, 0xE2, 0x82, 0xAC]);
  assert.deepEqual([valuesOf('é€', 'ansi'), valuesOf('→', 'ansi'), valuesOf('😀', 'utf16'), valuesOf('😀', 'code')], [[0xE9, 0x80], null, [0xD83D, 0xDE00], [0x1F600]]);
  assert.equal(textOf([0xC3], 'utf8'), null);
  assert.deepEqual([textOf([0, 255], 'ansi'), textOf([0, 0xFFFF], 'utf16'), textOf([0, 0x10FFFF], 'code'), textOf([0x10000], 'utf16')], ['\0ÿ', '\0\uffff', '\0\u{10ffff}', null]);
  assert.deepEqual([cString('\x7f\x9f\xa0😀', 'utf16'), cString('\x7f', 'utf8'), readValues('0x10FFFF'), readValues('0x110000'), readValues('-1'), writeValues([5, 200], 'bin', ' '), writeValues([5, 200], 'dec')], ['L"\\177\\237\\u00A0\\U0001F600"', '"\\177"', [0x10FFFF], null, null, '0b00000101 0b11001000', '5, 200']);
  assert.deepEqual([textOf([256], 'utf8'), textOf([-1], 'ansi'), textOf([1.5], 'code'), textOf([0x110000], 'code'), textOf([0xEF, 0xBB, 0xBF, 65], 'utf8')], [null, null, null, null, '\ufeffA']);      // la marque d'ordre des octets se garde
  assert.equal(cString('Été "\\"\n', 'utf8'), '"\\303\\211t\\303\\251 \\"\\\\\\"\\n"');
  assert.equal(textOf(readValues(cString('Été "5"\t', 'utf8'), 'utf8'), 'utf8'), 'Été "5"\t');
  assert.equal(cString('é', 'utf16'), 'L"\\u00E9"');
  assert.deepEqual(readValues("{ 65, 0x42 43h; 'D' 0b1000101 007 U+46 }"), [65, 66, 67, 68, 69, 7, 70]);
  assert.deepEqual([readValues('65, zz'), readValues('-1'), readValues('')], [null, null, []]);
  assert.deepEqual([textOf([0x41, 0x80, 0x9f, 0xA0], 'ansi'), valuesOf('A€Ÿ\u00a0', 'ansi')], ['A€Ÿ\u00a0', [0x41, 0x80, 0x9f, 0xA0]]);
  const table = characterTable(true);
  assert.deepEqual([characterTable(false).length, table.length, table[10].text, table[65].text, table[0xE9].shown, table[39].text], [128, 256, "'\\n'", "'A'", 'é', "'\\''"]);
  assert.deepEqual([9, 31, 32, 126, 127, 0x80, 0x81, 0xA0].map((n) => table[n].shown), ['', '', '␣', '~', '', '€', '', '⍽']);
  assert.deepEqual(['A', '0x41', '65', 'tabulation', 'é', 'espace', 'zzz'].map((q) => searchCharacters(table, q)[0]?.code), [65, 65, 65, 9, 0xE9, 32, undefined]);
}

// --- Les extraits de code -----------------------------------------------------------------------------------------

{
  const { snippetsFor, ownSnippet, fieldsOf, dedent, changeTable, commentSection, bigLetters, functionComment } = extraits;
  const autour = (o) => ({ file: 'capteurs/ma-sonde.h', project: 'Essai', c: false, text: '', at: 0, date: new Date(2026, 11, 30), kept: { societe: 'Essais & Cie\nLyon', auteur: 'Dupont' }, ...o });
  const extrait = (nom, c = false) => snippetsFor(c).flatMap((g) => g.entries).find((e) => e.name === nom);
  // Ce que donne un extrait inséré : le texte, le curseur ou la sélection marqués ; ou pourquoi il n'a pas sa place ici.
  // Le bord est « ¦ » : ces textes ont des « | ».
  const insere = (e, avant, valeurs = {}, o = {}) => {
    const [t, a, b] = lu(avant, '¦');
    const vif = lib.entryAt(e, autour({ text: t, at: a, ...o }));
    const suite = lib.insertion(t, a, b, vif, valeurs);
    if (!suite) return vif.why;
    const fin = suite[suite.length - 1];
    return ecrit(suite.reduce(applique, t), fin.a, fin.b, '¦');
  };
  const nu = (t) => t.replace('¦', '');

  // L'en-tête d'un fichier : un cadre de 78 colonnes ; une évolution s'y ajoute, d'où que l'on soit, sa version à la suite.
  const entete = nu(insere(extrait('En-tête de fichier'), '#pragma once¦\n'));
  const cadre = entete.split('\n').filter((l) => l.startsWith('//'));
  assert.ok(cadre.length > 10 && cadre.every((l) => [...l].length === 78), entete);
  assert.ok(entete.includes('   Essais & Cie') && entete.includes('   Lyon') && /30\/12\/26 \| Dupont {5}\|  1\.0\.0  \| Création/.test(entete) && entete.endsWith('\n\n#pragma once\n'));
  assert.match(insere(extrait('En-tête de fichier'), '¦' + entete), /déjà son en-tête/);
  assert.match(insere(extrait('Évolution'), 'int a;¦\n'), /pas de tableau/);
  const long = nu(insere(extrait('Évolution'), entete.replace('once', 'on¦ce'), { description: 'Une correction de la lecture quand la liaison série est coupée' }));
  assert.deepEqual([changeTable(entete).rows, changeTable(entete).version, changeTable(long).version], [1, '1.0.0', '1.0.1']);
  assert.ok(long.split('\n').filter((l) => l.startsWith('//')).every((l) => [...l].length === 78) && /Une correction de la lecture quand\s/.test(long) && long.endsWith('#pragma once\n'));
  assert.ok(insere(extrait('Évolution'), entete.replace('once', 'on¦ce')).includes('on¦ce'));                                    // le curseur ne bouge pas
  // Celui que CPM écrivait (« Author ») se lit aussi.
  assert.equal(changeTable(entete.replace('  Auteur  ', '  Author  ')).version, '1.0.0');

  assert.deepEqual([commentSection('Types', 'compact'), commentSection('', 'ligne')], ['/* Types */\n', `//${'='.repeat(78)}\n// Partie\n`]);
  const [haut, bas] = commentSection('Paramètres', 'encadré').split('\n');
  assert.ok(haut.length === bas.length && /^\/\*+ Paramètres \*+\/$/.test(haut));
  const lettres = bigLetters('Té', '#', 'normale', 'lignes').trimEnd().split('\n');
  // Chaque taille : ses lignes, et le plus long de ses traits ; un seul caractère du motif, ou tous.
  assert.deepEqual(['très petite', 'petite', 'fine', 'normale', 'grande'].map((taille) => {
    const lignes = bigLetters('T', '#+', taille, 'texte seul').trimEnd().split('\n');
    return [lignes.length, lignes[0].length, lignes[0].includes('+')];
  }), [[5, 3, false], [5, 6, true], [7, 5, false], [7, 10, true], [14, 20, true]]);
  assert.deepEqual([lettres.length, lettres.every((l) => /^\/\/ [ #]*$/.test(l)), lettres[0]], [7, true, '// ##### #####']);
  assert.ok(!bigLetters('AB', '*/', 'petite', 'bloc').slice(2, -3).includes('*/'));                                   // le motif ne referme pas le bloc
  assert.ok(bigLetters('L', '\\', 'normale', 'lignes').split('\n').every((l) => !l.endsWith('\\')));

  // Le commentaire d'une fonction : d'où que l'on soit dedans, ou au-dessus ; il connaît ses paramètres et ce qu'elle rend.
  const doc = extrait('Commentaire de fonction');
  const aire = 'int a;\n\nstatic double aire(double rayon, const char *nom = nullptr)\n{\n    return ra¦yon;\n}\n';
  assert.equal(insere(doc, aire), 'int a;\n\n/**\n * @brief ¦\n *\n * @param rayon \n * @param nom   \n * @return \n */\nstatic double aire(double rayon, const char *nom = nullptr)\n{\n    return rayon;\n}\n');
  assert.equal(insere(doc, 'class P {\npublic:\n    ¦\n    void rien();\n};\n'), 'class P {\npublic:\n    \n    /**\n     * @brief ¦\n     */\n    void rien();\n};\n');
  assert.match(insere(doc, '/** Déjà. */\nint f¦();\n'), /pas encore de commentaire/);
  assert.match(insere(doc, 'int a¦;\n'), /Placez le curseur/);
  // La fonction qu'il commente : celle de la ligne, à défaut la première qui suit, à défaut celle où l'on est.
  const nomme = (t) => { const r = insere(doc, t); return /\*\/\n[ \t]*([^\n]*)/.exec(r)?.[1] || r; };
  assert.equal(nomme('void a()\n{\n}\n\n¦\nvoid b()\n{\n}\n'), 'void b()');
  assert.equal(nomme('void a()\n{\n}\nvoid ¦b()\n{\n}\nvoid c();\n'), 'void b()');
  assert.equal(nomme('void a()\n{\n    f(¦);\n}\nvoid b();\n'), 'void a()');
  assert.equal(nomme('template <typename T>\nstatic T lire(\n    int voie¦)\n{\n    return T{};\n}\n'), 'template <typename T>');
  assert.equal(nomme('void a();¦\nvoid b();\n'), 'void a();');
  assert.match(insere(doc, 'int x;\n¦\nint y;\nvoid b();\n'), /Placez le curseur/);
  assert.match(insere(doc, 'void a();\nint x;\n¦'), /Placez le curseur/);
  assert.equal(nomme('int x;\nvoid a()\n{\n    x = 1;\n}¦\nint y;\n'), 'void a()');      // à la fin de son corps
  // Un paramètre sans nom n'y est pas.
  assert.deepEqual(insere(doc, '¦double aire(double, int arg2, ...);\n').match(/@param \w*/g), ['@param arg2']);
  const etats = (valeurs) => insere(extrait('Machine à états'), '¦', valeurs);
  assert.ok(etats({ fonction: 'suivre', etats: 'A, B' }).includes('void suivre(Etat& etat)') && etats({ fonction: '' }).includes('void avancer(') && etats({ type: 'Phase' }).startsWith('enum class Phase {'));
  assert.deepEqual(etats({ etats: 'A, B' }).match(/case .*|etat = .*/g), ['case Etat::A:', 'etat = Etat::B;', 'case Etat::B:']);      // le dernier ne mène nulle part
  const [tape, ici] = lu('struct P {\n    /**¦\n    double aire(double r);\n};\n', '¦');
  const suite = functionComment(tape, ici, [ici - 3, ici]);
  assert.equal(ecrit(applique(tape, suite), suite.a, suite.b, '¦'), 'struct P {\n    /**\n     * @brief ¦\n     *\n     * @param r \n     * @return \n     */\n    double aire(double r);\n};\n');

  // La garde d'un en-tête prend la place de « #pragma once », sous le commentaire du fichier.
  assert.equal(insere(extrait('Garde d\'en-tête'), '¦'), '#ifndef MA_SONDE_H\n#define MA_SONDE_H\n\n¦\n\n#endif /* MA_SONDE_H */\n');
  assert.equal(insere(extrait('Garde d\'en-tête'), '// Titre\n\n#pragma once\n\nint f¦();\n'), '// Titre\n\n#ifndef MA_SONDE_H\n#define MA_SONDE_H\n\nint f¦();\n\n#endif /* MA_SONDE_H */\n');
  // Ce qui entoure : la sélection se met à la place du curseur, au retrait de celle-ci.
  const avec = insere(extrait('Lire un fichier ligne à ligne'), 'int main()\n{\n¦    traite(ligne);¦\n}\n');
  assert.ok(avec.startsWith('#include <fstream>\n#include <iostream>\n#include <string>\n\nint main()\n{\n    std::ifstream fichier("donnees.txt");\n') && avec.includes('ligne)) {\n        traite(ligne);¦\n    }\n}\n'), avec);

  // Un extrait gardé : ses champs, ceux que l'outil remplit, un champ vidé qui reste vide, ce qui n'en est pas un.
  const sien = ownSnippet({ name: 'Journal', code: '// {{fichier}} {{Auteur}}\nlog("{{message=départ}}", {{niveau}});\nstd::array<int, 2> a{{1, 2}};\n{{|}}\n#endif // {{garde}} {{message}}\n' });
  assert.deepEqual(fieldsOf(sien.code), ['fichier', 'Auteur', 'message', 'niveau', 'garde']);
  assert.deepEqual(lib.paramsOf(lib.entryAt(ownSnippet({ name: 'x', code: '{{constructor}} {{toString}}' }), autour())).map((p) => p.start), ['constructor', 'toString']);
  const vif = lib.entryAt(sien, autour());
  assert.deepEqual(lib.paramsOf(vif).map((p) => p.start), ['ma-sonde.h', 'Dupont', 'départ', 'niveau', 'MA_SONDE_H']);
  assert.equal(insere(sien, '{\n    ¦a();¦\n}\n', { message: '', niveau: '3' }), '{\n    // ma-sonde.h Dupont\n    log("", 3);\n    std::array<int, 2> a{{1, 2}};\n    a();¦\n#endif // MA_SONDE_H \n}\n');
  // Ce que l'outil retient d'un extrait à l'autre : son nom, et sa société, sur plusieurs lignes.
  assert.deepEqual(lib.paramsOf(lib.entryAt(ownSnippet({ name: 'x', code: '{{auteur}} {{societe}} {{n}}' }), autour())).map((p) => [p.keep, p.lines, p.start]), [['auteur', false, 'Dupont'], ['societe', true, 'Essais & Cie\nLyon'], [undefined, undefined, 'n']]);
  assert.deepEqual(extrait('En-tête de fichier').params.filter(([, , , , more]) => more?.keep).map(([nom, , , , more]) => [nom, !!more.lines]), [['societe', true], ['auteur', false]]);
  assert.equal(dedent('if (a)\n        b();\n    c();\n\n'), 'if (a)\n    b();\nc();\n');
  assert.equal(dedent('\n    a();\n#if B\n    b();\n#endif'), 'a();\n#if B\nb();\n#endif\n');
}

console.log('code : gestes, annulation, recherche, symboles, définitions, branches, modèles, bibliothèques, convertisseurs, extraits');
