"""Vecteurs et matrices (0.15) : fl_algebra.h et les blocs de la famille Algèbre. La matrice y est une
classe depuis la 0.19, flrt::Matrix, avec ses opérateurs et ses méthodes.

Les fonctions du runtime sont comparées à numpy sur des vecteurs et des matrices tirés au hasard, de 0 à
6 éléments ou rangées, dont des matrices singulières et des dimensions qui ne s'accordent pas ; puis chaque
bloc est exécuté dans un programme généré, une erreur attrapée par une gestion d'erreur du diagramme.

    python3 -m pytest tests/test_algebre.py
"""
import math
import random

import pytest

from runtime_bench import compile_bench, run_bench
from test_arrays import strict
from test_core import check, node, program_output, run_project, wire
from test_structures import struct
from test_variables import const, show

np = pytest.importorskip("numpy")

# Un programme qui lit des calculs, un par ligne, et écrit leur résultat. Une matrice s'écrit
# « M r c v… », une matrice aux rangées de longueurs libres « J r n v… n v… », un vecteur « V n v… ».
# Le résultat : « S x », « V n v… », « M r c v… », ou « E code message » pour une erreur levée.
BENCH = r"""
#include <cstdio>
#include <iostream>
#include <sstream>
#include <string>

#include "fl_algebra.h"

using flrt::Matrix;
using flrt::Rows;
using flrt::Vector;

static std::size_t count(std::istringstream& in)
{
    long n = 0;
    in >> n;
    return n > 0 ? static_cast<std::size_t>(n) : 0;
}

static Vector vec(std::istringstream& in)
{
    std::string tag;
    in >> tag;
    Vector v(count(in));
    for (double& x : v) in >> x;
    return v;
}

// Une matrice lue rangée par rangée ; des rangées de longueurs différentes (« J ») lèvent l'erreur −5 en
// devenant une matrice, comme un tableau câblé sur une entrée de matrice.
static Matrix mat(std::istringstream& in)
{
    std::string tag;
    in >> tag;
    Rows m;
    if (tag == "M") {
        const std::size_t r = count(in);
        const std::size_t c = count(in);
        m.assign(r, Vector(c, 0.0));
        for (auto& row : m)
            for (double& x : row) in >> x;
    } else {
        m.resize(count(in));
        for (auto& row : m) {
            row.resize(count(in));
            for (double& x : row) in >> x;
        }
    }
    return Matrix(m, "banc");
}

static void print(double x)
{
    std::printf("S %.17g\n", x);
}

static void print(const Vector& v)
{
    std::printf("V %zu", v.size());
    for (const double x : v) std::printf(" %.17g", x);
    std::printf("\n");
}

static void print(const Matrix& m)
{
    std::printf("M %d %d", m.rows(), m.cols());
    for (int i = 0; i < m.rows(); ++i)
        for (int j = 0; j < m.cols(); ++j) std::printf(" %.17g", m(i, j));
    std::printf("\n");
}

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string op;
        in >> op;
        try {
            if (op == "dot") { const Vector u = vec(in); print(flrt::dot_product(u, vec(in), "banc")); }
            else if (op == "cross") { const Vector u = vec(in); print(flrt::cross_product(u, vec(in), "banc")); }
            else if (op == "norm") print(flrt::vector_norm(vec(in)));
            else if (op == "unit") print(flrt::unit_vector(vec(in), "banc"));
            else if (op == "angle") { const Vector u = vec(in); print(flrt::angle_between(u, vec(in), "banc")); }
            else if (op == "mul") { const Matrix a = mat(in); print(a * mat(in)); }
            else if (op == "mv") { const Matrix a = mat(in); print(a * vec(in)); }
            else if (op == "trans") print(mat(in).transposed());
            else if (op == "ident") print(Matrix::identity(static_cast<int32_t>(count(in))));
            else if (op == "shape") { const Matrix a = mat(in); std::printf("S %d %d\n", a.rows(), a.cols()); }
            else if (op == "tr") print(mat(in).trace("banc"));
            else if (op == "det") print(mat(in).det("banc"));
            else if (op == "inv") print(mat(in).inverse("banc"));
            else if (op == "solve") { const Matrix a = mat(in); print(a.solve(vec(in), "banc")); }
            else if (op == "add") { const Matrix a = mat(in); print(a + mat(in)); }
            else if (op == "sub") { const Matrix a = mat(in); print(a - mat(in)); }
            else if (op == "scale") { const Matrix a = mat(in); double k = 0; in >> k; print(k * a / 2.0); }
        } catch (const flrt::Error& e) {
            std::printf("E %d %s\n", static_cast<int>(e.code), e.message.c_str());
        }
    }
    return 0;
}
"""


def wvec(v):
    return "V %d %s" % (len(v), " ".join(repr(float(x)) for x in v))


def wmat(m):
    if m and any(len(r) != len(m[0]) for r in m):
        return "J %d %s" % (len(m), " ".join("%d %s" % (len(r), " ".join(repr(float(x)) for x in r)) for r in m))
    return "M %d %d %s" % (len(m), len(m[0]) if m else 0, " ".join(repr(float(x)) for r in m for x in r))


def parse(line):
    parts = line.split(" ", 2) if line.startswith("E ") else line.split()
    if parts[0] == "E":
        return ("E", int(parts[1]), parts[2])
    if parts[0] == "S":
        return ("S", [float(x) for x in parts[1:]])
    if parts[0] == "V":
        return ("V", [float(x) for x in parts[2:]])
    r, c = int(parts[1]), int(parts[2])
    vals = [float(x) for x in parts[3:]]
    return ("M", [vals[i * c:(i + 1) * c] for i in range(r)], (r, c))


def close(a, b, scale=1.0):
    return abs(a - b) <= 1e-9 * max(1.0, abs(b), scale)


def test_banc_contre_numpy(tmp_path):
    exe = compile_bench(tmp_path, BENCH)
    rng = random.Random(15)

    def value():
        return rng.choice([rng.uniform(-10, 10), float(rng.randint(-5, 5)), rng.uniform(-1e-3, 1e-3)])

    def matrix(r, c):
        return [[value() for _ in range(c)] for _ in range(r)]

    def singular(n):
        """Matrice de rang n − 1 : une rangée est la somme de deux autres (ou un multiple d'une autre)."""
        m = [[float(rng.randint(-4, 4)) for _ in range(n)] for _ in range(n)]
        i, j = rng.sample(range(n), 2)
        k = rng.choice([x for x in range(n) if x != i]) if n > 2 else j
        m[i] = [a + b for a, b in zip(m[j], m[k])] if k != j else [2.0 * a for a in m[j]]
        return m

    cases = []   # (ligne envoyée, vérification)
    for _ in range(600):
        n = rng.randint(0, 6)
        op = rng.choice(["dot", "cross", "norm", "unit", "angle", "mul", "mv", "trans", "ident", "shape", "tr", "det", "inv", "solve",
                         "det", "inv", "solve", "add", "sub", "scale"])
        if op in ("dot", "angle"):
            u = [value() for _ in range(n)]
            v = [value() for _ in range(n if rng.random() < 0.85 else rng.randint(0, 6))]
            if op == "angle" and rng.random() < 0.1:
                u = [0.0] * len(u)
            cases.append((f"{op} {wvec(u)} {wvec(v)}", (op, u, v)))
        elif op == "cross":
            u = [value() for _ in range(3 if rng.random() < 0.8 else n)]
            v = [value() for _ in range(3 if rng.random() < 0.8 else n)]
            cases.append((f"cross {wvec(u)} {wvec(v)}", (op, u, v)))
        elif op in ("norm", "unit"):
            v = [value() for _ in range(n)] if rng.random() < 0.9 else [0.0] * n
            cases.append((f"{op} {wvec(v)}", (op, v)))
        elif op == "mul":
            r, k, c = rng.randint(0, 5), rng.randint(0, 5), rng.randint(0, 5)
            a = matrix(r, k)
            b = matrix(k if rng.random() < 0.85 else rng.randint(0, 5), c)
            cases.append((f"mul {wmat(a)} {wmat(b)}", (op, a, b)))
        elif op == "mv":
            r, k = rng.randint(0, 5), rng.randint(1, 5)
            a = matrix(r, k)
            v = [value() for _ in range(k if rng.random() < 0.85 else rng.randint(0, 5))]
            cases.append((f"mv {wmat(a)} {wvec(v)}", (op, a, v)))
        elif op == "ident":
            cases.append((f"ident {n}", (op, n)))
        elif op in ("add", "sub"):
            r, c = rng.randint(0, 5), rng.randint(0, 5)
            a = matrix(r, c)
            b = matrix(r, c) if rng.random() < 0.8 else matrix(rng.randint(0, 5), rng.randint(0, 5))
            if r > 1 and rng.random() < 0.1:
                b = matrix(r, c)
                b[rng.randrange(r)].append(1.0)   # des rangées de longueurs différentes
            cases.append((f"{op} {wmat(a)} {wmat(b)}", (op, a, b)))
        elif op == "scale":
            a = matrix(rng.randint(0, 5), rng.randint(0, 5))
            k = value()
            cases.append((f"scale {wmat(a)} {k!r}", (op, a, k)))
        elif op in ("trans", "shape", "tr"):
            a = matrix(n, n if op == "tr" and rng.random() < 0.8 else rng.randint(0, 5))
            if n > 1 and rng.random() < 0.15:
                a[rng.randrange(n)].append(1.0)   # des rangées de longueurs différentes
            cases.append((f"{op} {wmat(a)}", (op, a)))
        else:
            a = singular(n) if n >= 2 and rng.random() < 0.25 else matrix(n, n)
            if rng.random() < 0.1:
                a = matrix(n, n + 1)
            if op == "solve":
                b = [value() for _ in range(n if rng.random() < 0.9 else n + 1)]
                cases.append((f"solve {wmat(a)} {wvec(b)}", (op, a, b)))
            else:
                cases.append((f"{op} {wmat(a)}", (op, a)))

    code, lines = run_bench(exe, stdin="\n".join(c[0] for c in cases) + "\n")
    assert code == 0 and len(lines) == len(cases), lines[-3:]
    seen = {"E-5": 0, "E-6": 0, "ok": 0}
    for (sent, (op, *args)), line in zip(cases, lines):
        got = parse(line)
        where = f"{sent} -> {line}"
        rect = all(len(r) == len(args[0][0]) for r in args[0]) if op in ("mul", "mv", "trans", "shape", "tr", "det", "inv", "solve", "add", "sub", "scale") and args[0] else True
        if op in ("add", "sub") and args[1]:
            rect = rect and all(len(r) == len(args[1][0]) for r in args[1])

        def expect_error(code, text):
            assert got[0] == "E" and got[1] == code and text in got[2], where
            seen["E%d" % code] += 1

        if op in ("dot", "angle"):
            u, v = args
            if len(u) != len(v):
                expect_error(-5, "n'ont pas la même taille (%d et %d)" % (len(u), len(v)))
                continue
            nu, nv = float(np.linalg.norm(u)) if u else 0.0, float(np.linalg.norm(v)) if v else 0.0
            if op == "angle" and (nu == 0 or nv == 0):
                expect_error(-6, "un vecteur nul n'a pas de direction")
                continue
            want = float(np.dot(u, v)) if u else 0.0
            if op == "angle":
                want = math.acos(max(-1.0, min(1.0, want / (nu * nv))))
            assert got[0] == "S" and close(got[1][0], want, sum(abs(x) for x in u) * sum(abs(x) for x in v)), where
        elif op == "cross":
            u, v = args
            if len(u) != 3 or len(v) != 3:
                expect_error(-5, "il faut deux vecteurs de 3 éléments (%d et %d reçus)" % (len(u), len(v)))
                continue
            want = np.cross(u, v)
            assert got[0] == "V" and all(close(a, float(b), 100) for a, b in zip(got[1], want)), where
        elif op == "norm":
            assert got[0] == "S" and close(got[1][0], float(np.linalg.norm(args[0])) if args[0] else 0.0), where
        elif op == "unit":
            v = args[0]
            if not any(v):
                expect_error(-6, "le vecteur est nul")
                continue
            want = np.array(v) / np.linalg.norm(v)
            assert got[0] == "V" and all(close(a, float(b)) for a, b in zip(got[1], want)), where
        elif op == "ident":
            n = args[0]
            assert got[0] == "M" and got[1] == np.eye(n).tolist() and got[2] == (n, n), where
        elif not rect:
            expect_error(-5, "les rangées de la matrice n'ont pas toutes la même longueur")
            continue
        elif op in ("add", "sub"):
            a, b = args
            shape = (len(a), len(a[0]) if a else 0)
            if shape != (len(b), len(b[0]) if b else 0):
                expect_error(-5, "(il faut les mêmes dimensions)")
                continue
            sign = 1.0 if op == "add" else -1.0
            want = [[x + sign * y for x, y in zip(ra, rb)] for ra, rb in zip(a, b)]
            assert got[0] == "M" and got[2] == shape, where
            assert all(close(x, y) for gr, wr in zip(got[1], want) for x, y in zip(gr, wr)), where
        elif op == "scale":
            a, k = args
            want = (np.array(a).reshape(len(a), len(a[0]) if a else 0) * k / 2.0).tolist()
            assert got[0] == "M" and got[2] == (len(a), len(a[0]) if a else 0), where
            assert all(close(x, y) for gr, wr in zip(got[1], want) for x, y in zip(gr, wr)), where
        elif op == "mul":
            a, b = args
            k = len(a[0]) if a else 0
            if k != len(b):
                expect_error(-5, "(la première doit avoir autant de colonnes que la seconde a de rangées)")
                continue
            c = len(b[0]) if b else 0
            want = (np.array(a).reshape(len(a), k) @ np.array(b).reshape(len(b), c)).tolist()
            assert got[0] == "M" and got[2] == (len(a), c if a else 0), where
            assert all(close(x, y, 1000) for gr, wr in zip(got[1], want) for x, y in zip(gr, wr)), where
        elif op == "mv":
            a, v = args
            if (len(a[0]) if a else 0) != len(v):
                expect_error(-5, "(le vecteur doit en avoir autant que la matrice a de colonnes)")
                continue
            want = (np.array(a) @ np.array(v)).tolist() if a else []
            assert got[0] == "V" and all(close(x, y, 1000) for x, y in zip(got[1], want)) and len(got[1]) == len(a), where
        elif op == "trans":
            a = args[0]
            want = [list(r) for r in zip(*a)] if a else []
            assert got[0] == "M" and got[1] == want, where
        elif op == "shape":
            a = args[0]
            assert got == ("S", [float(len(a)), float(len(a[0]) if a else 0)]), where
        else:
            a = args[0]
            n = len(a)
            if a and len(a[0]) != n:
                expect_error(-5, "la matrice n'est pas carrée (%d × %d)" % (n, len(a[0])))
                continue
            if op == "tr":
                assert got[0] == "S" and close(got[1][0], float(np.trace(a)) if a else 0.0), where
                continue
            m = np.array(a).reshape(n, n)
            scale = max([abs(x) for r in a for x in r] + [1.0])
            if op == "det":
                want = float(np.linalg.det(m)) if n else 1.0
                assert got[0] == "S" and abs(got[1][0] - want) <= 1e-9 * scale ** max(n, 1), where
                continue
            if op == "solve" and len(args[1]) != n:
                expect_error(-5, "un second membre de %d élément%s (il en faut %d)" % (len(args[1]), "" if len(args[1]) == 1 else "s", n))
                continue
            rank = np.linalg.matrix_rank(m) if n else 0
            if rank < n:
                expect_error(-6, "la matrice est singulière")
                continue
            assert got[0] in ("M", "V"), where
            if n == 0:
                assert got[1] == [], where
                seen["ok"] += 1
                continue
            if np.linalg.cond(m) > 1e8:
                continue   # mal conditionnée : on ne compare que la forme
            if op == "inv":
                want = np.linalg.inv(m)
                assert all(abs(x - float(y)) <= 1e-7 * max(1.0, float(np.abs(want).max())) for gr, wr in zip(got[1], want.tolist()) for x, y in zip(gr, wr)), where
            else:
                want = np.linalg.solve(m, np.array(args[1]))
                assert all(abs(x - float(y)) <= 1e-7 * max(1.0, float(np.abs(want).max())) for x, y in zip(got[1], want.tolist())), where
        seen["ok"] += 1
    # La campagne couvre les trois issues.
    assert seen["ok"] > 300 and seen["E-5"] > 20 and seen["E-6"] > 10, seen


def test_les_blocs_dans_un_programme(tmp_path):
    """Chaque bloc de la famille, dans un programme généré ; l'erreur d'une matrice singulière est
    attrapée par une gestion d'erreur, avec son code et l'endroit d'où elle vient."""
    nodes = [
        node("A", "alg.matrix", 20, 20, value=[[2, 1], [1, 3]]), node("B", "alg.matrix", 20, 80, value=[[1, 2, 3], [4, 5, 6]]),
        node("u", "const.f64_array", 20, 140, value=[1, 0, 0]), node("v", "const.f64_array", 20, 200, value=[0, 1, 0]),
        node("b", "const.i32_array", 20, 260, value=[3, 5]),
        node("m1", "alg.matmul", 200, 20), show("s1", 400, 20),
        node("t1", "alg.transpose", 200, 80), show("s2", 400, 80),
        node("d1", "alg.det", 200, 140), show("s3", 400, 140),
        node("i1", "alg.inverse", 200, 200), show("s4", 400, 200),
        node("x1", "alg.solve", 200, 260), show("s5", 400, 260),
        node("c1", "alg.cross", 200, 320), show("s6", 400, 320),
        node("p1", "alg.dot", 200, 380), show("s7", 400, 380),
        node("a1", "alg.angle", 200, 440), show("s8", 400, 440),
        node("n1", "alg.norm", 200, 500), show("s9", 400, 500),
        node("id", "alg.identity", 200, 560), show("s10", 400, 560),
        node("sh", "alg.shape", 200, 620), show("s11", 400, 620), show("s12", 400, 660),
        node("tr", "alg.trace", 200, 700), show("s13", 400, 700),
        node("mv", "alg.matvec", 200, 760), show("s14", 400, 760),
        node("un", "alg.unit", 200, 820), show("s15", 400, 820),
        const("k", "i32", 4, 20, 880), node("e1", "num.mul", 200, 880), node("e3", "alg.to_array", 200, 910),
        node("e2", "num.sqrt", 200, 940), show("s16", 400, 940),
    ]
    wires = [
        wire(1, ("A", "out"), ("m1", "a")), wire(2, ("B", "out"), ("m1", "b")), wire(3, ("m1", "out"), ("s1", "x")),
        wire(4, ("B", "out"), ("t1", "a")), wire(5, ("t1", "out"), ("s2", "x")),
        wire(6, ("A", "out"), ("d1", "a")), wire(7, ("d1", "out"), ("s3", "x")),
        wire(8, ("A", "out"), ("i1", "a")), wire(9, ("i1", "out"), ("s4", "x")),
        wire(10, ("A", "out"), ("x1", "a")), wire(11, ("b", "out"), ("x1", "b")), wire(12, ("x1", "out"), ("s5", "x")),
        wire(13, ("u", "out"), ("c1", "u")), wire(14, ("v", "out"), ("c1", "v")), wire(15, ("c1", "out"), ("s6", "x")),
        wire(16, ("u", "out"), ("p1", "u")), wire(17, ("v", "out"), ("p1", "v")), wire(18, ("p1", "out"), ("s7", "x")),
        wire(19, ("u", "out"), ("a1", "u")), wire(20, ("v", "out"), ("a1", "v")), wire(21, ("a1", "out"), ("s8", "x")),
        wire(22, ("b", "out"), ("n1", "v")), wire(23, ("n1", "out"), ("s9", "x")),
        wire(24, ("id", "out"), ("s10", "x")),
        wire(25, ("B", "out"), ("sh", "a")), wire(26, ("sh", "rows"), ("s11", "x")), wire(27, ("sh", "cols"), ("s12", "x")),
        wire(28, ("A", "out"), ("tr", "a")), wire(29, ("tr", "out"), ("s13", "x")),
        wire(30, ("A", "out"), ("mv", "a")), wire(31, ("b", "out"), ("mv", "v")), wire(32, ("mv", "out"), ("s14", "x")),
        wire(33, ("b", "out"), ("un", "v")), wire(34, ("un", "out"), ("s15", "x")),
        # Une matrice multipliée par un nombre (0.19 : par l'opérateur de flrt::Matrix), puis convertie en
        # tableau pour un calcul élément par élément.
        wire(35, ("A", "out"), ("e1", "x")), wire(36, ("k", "out"), ("e1", "y")), wire(37, ("e1", "out"), ("e3", "m")),
        wire(39, ("e3", "out"), ("e2", "x")), wire(38, ("e2", "out"), ("s16", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == [
        "[[6, 9, 12], [13, 17, 21]]", "[[1, 4], [2, 5], [3, 6]]", "5", "[[0.6, -0.2], [-0.2, 0.4]]", "[0.8, 1.4]", "[0, 0, 1]", "0",
        "1.5707963267949", "5.8309518948453", "[[1, 0, 0], [0, 1, 0], [0, 0, 1]]", "2", "3", "5", "[11, 18]",
        "[0.514495755427526, 0.857492925712544]", "[[2.82842712474619, 2], [2, 3.46410161513775]]",
    ]
    strict(d)


def test_une_matrice_singuliere_attrapee(tmp_path):
    """L'inverse d'une matrice singulière lève l'erreur −6 ; une gestion d'erreur l'attrape, lit son code
    et son message, qui dit d'où elle vient."""
    body = ([node("A", "alg.matrix", 20, 20, value=[[1, 2], [2, 4]]), node("i1", "alg.inverse", 160, 20), show("s1", 320, 20)],
            [wire(1, ("A", "out"), ("i1", "a")), wire(2, ("i1", "out"), ("s1", "x"))])
    handler = ([show("s2", 60, 20), show("s3", 60, 80)], [wire(3, ("T", "code"), ("s2", "x")), wire(4, ("T", "message"), ("s3", "x"))])
    t = struct("T", "try", 20, 20, 520, 200, frames=[body, handler, ([], [])])
    code, out, _ = run_project(tmp_path, {"Main": ([t], [])})
    assert code == 0, out
    assert program_output(out) == ["-6", "inverse : la matrice est singulière, elle n'a pas d'inverse"]


def test_types_et_dimensions_dans_l_analyse(tmp_path):
    """Un vecteur sur une entrée de matrice, une matrice sur une entrée de vecteur : erreurs de type, avant
    de compiler. Un vecteur d'entiers est converti. Une constante matrice aux rangées de longueurs
    différentes est refusée (0.19)."""
    nodes = [node("u", "const.f64_array", 20, 20, value=[1, 2]), node("d", "alg.det", 160, 20), show("s1", 320, 20),
             node("A", "alg.matrix", 20, 100, value=[[1]]), node("n", "alg.norm", 160, 100), show("s2", 320, 100),
             node("J", "alg.matrix", 20, 180, value=[[1, 2], [3]]), show("s3", 320, 180)]
    wires = [wire(1, ("u", "out"), ("d", "a")), wire(2, ("d", "out"), ("s1", "x")), wire(3, ("A", "out"), ("n", "v")), wire(4, ("n", "out"), ("s2", "x")),
             wire(5, ("J", "out"), ("s3", "x"))]
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1
    assert "Types incompatibles sur l'entrée « A » de « Déterminant » : attendu matrice (DBL), reçu tableau de flottants (DBL)." in out
    assert "Types incompatibles sur l'entrée « v » de « Norme » : attendu tableau de flottants (DBL), reçu matrice (DBL)." in out
    assert "erreur [Main / J] : Les lignes de cette matrice n'ont pas toutes la même longueur." in out
