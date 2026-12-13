"""Calcul sur des mesures (0.26) : fl_analysis.h et les blocs de la famille Analyse. Dérivées et intégrales
d'une série, champs sur une grille, statistiques, interpolation et ajustement.

Les fonctions du runtime sont comparées à numpy et à scipy sur des séries tirées au hasard, de 0 à 9
valeurs, dont des tailles qui ne s'accordent pas, des pas nuls et des abscisses en désordre ; puis chaque
bloc est exécuté dans un programme généré, et ses erreurs attrapées par une gestion d'erreur du diagramme.

    python3 -m pytest tests/test_analyse.py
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

# Un programme qui lit des calculs, un par ligne, et écrit leur résultat. Une série s'écrit « V n v… »,
# un champ « M r n v… n v… » (rangée par rangée, chacune avec sa longueur). Le résultat : une suite de
# valeurs « S x », de séries « V n v… » et de champs « M r c v… » sur une ligne, ou « E code message ».
BENCH = r"""
#include <cstdio>
#include <iostream>
#include <sstream>
#include <string>

#include "fl_analysis.h"

using flrt::Rows;
using flrt::Vector;

static std::size_t count(std::istringstream& in)
{
    long n = 0;
    in >> n;
    return n > 0 ? static_cast<std::size_t>(n) : 0;
}

static double num(std::istringstream& in)
{
    std::string s;
    in >> s;
    return std::stod(s);
}

static Vector vec(std::istringstream& in)
{
    std::string tag;
    in >> tag;
    Vector v(count(in));
    for (double& x : v) x = num(in);
    return v;
}

static Rows grid(std::istringstream& in)
{
    std::string tag;
    in >> tag;
    Rows m(count(in));
    for (auto& row : m) {
        row.resize(count(in));
        for (double& x : row) x = num(in);
    }
    return m;
}

static std::string out;

static void put(double x)
{
    char b[64];
    std::snprintf(b, sizeof b, " S %.17g", x);
    out += b;
}

static void put(const Vector& v)
{
    out += " V " + std::to_string(v.size());
    for (const double x : v) {
        char b[64];
        std::snprintf(b, sizeof b, " %.17g", x);
        out += b;
    }
}

static void put(const std::vector<int32_t>& v)
{
    out += " V " + std::to_string(v.size());
    for (const int32_t x : v) out += " " + std::to_string(x);
}

static void put(const Rows& m)
{
    out += " M " + std::to_string(m.size()) + " " + std::to_string(m.empty() ? 0 : m[0].size());
    for (const auto& row : m)
        for (const double x : row) {
            char b[64];
            std::snprintf(b, sizeof b, " %.17g", x);
            out += b;
        }
}

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string op;
        in >> op;
        out.clear();
        try {
            if (op == "diff") put(flrt::successive_differences(vec(in)));
            else if (op == "cumsum") put(flrt::cumulative_sum(vec(in)));
            else if (op == "deriv") { const Vector y = vec(in); put(flrt::derivative(y, num(in), "banc")); }
            else if (op == "derivxy") { const Vector x = vec(in); put(flrt::derivative_xy(x, vec(in), "banc")); }
            else if (op == "integ") { const Vector y = vec(in); put(flrt::integral(y, num(in))); }
            else if (op == "integxy") { const Vector x = vec(in); put(flrt::integral_xy(x, vec(in), "banc")); }
            else if (op == "simpson") { const Vector y = vec(in); put(flrt::simpson(y, num(in))); }
            else if (op == "cumint") { const Vector y = vec(in); put(flrt::cumulative_integral(y, num(in))); }
            else if (op == "grad") {
                const Rows f = grid(in);
                const double dx = num(in);
                Rows gx, gy;
                flrt::gradient(f, dx, num(in), gx, gy, "banc");
                put(gx);
                put(gy);
            } else if (op == "div" || op == "curl") {
                const Rows fx = grid(in);
                const Rows fy = grid(in);
                const double dx = num(in);
                const double dy = num(in);
                put(op == "div" ? flrt::divergence(fx, fy, dx, dy, "banc") : flrt::curl(fx, fy, dx, dy, "banc"));
            } else if (op == "lap") {
                const Rows f = grid(in);
                const double dx = num(in);
                put(flrt::laplacian(f, dx, num(in), "banc"));
            } else if (op == "std") {
                const Vector x = vec(in);
                double m = 0, sd = 0, var = 0;
                flrt::deviation(x, num(in) != 0, m, sd, var);
                put(m);
                put(sd);
                put(var);
            } else if (op == "median") put(flrt::median(vec(in)));
            else if (op == "pct") { const Vector x = vec(in); put(flrt::percentile(x, num(in))); }
            else if (op == "rms") put(flrt::rms(vec(in)));
            else if (op == "hist") {
                const Vector x = vec(in);
                std::vector<int32_t> counts;
                Vector centers;
                flrt::histogram(x, static_cast<int32_t>(num(in)), counts, centers, "banc");
                put(counts);
                put(centers);
            } else if (op == "cov") {
                const Vector x = vec(in);
                double c = 0, r = 0;
                flrt::covariance(x, vec(in), c, r, "banc");
                put(c);
                put(r);
            } else if (op == "interp" || op == "spline") {
                const Vector xs = vec(in);
                const Vector ys = vec(in);
                const double x = num(in);
                put(op == "interp" ? flrt::interpolate(xs, ys, x, "banc") : flrt::spline(xs, ys, x, "banc"));
            } else if (op == "linfit" || op == "expfit") {
                const Vector x = vec(in);
                const Vector y = vec(in);
                double a = 0, b = 0, r2 = 0;
                if (op == "linfit") flrt::linear_fit(x, y, a, b, r2, "banc");
                else flrt::exponential_fit(x, y, a, b, r2, "banc");
                put(a);
                put(b);
                put(r2);
            } else if (op == "polyfit") {
                const Vector x = vec(in);
                const Vector y = vec(in);
                Vector c;
                double r2 = 0;
                flrt::polynomial_fit(x, y, static_cast<int32_t>(num(in)), c, r2, "banc");
                put(c);
                put(r2);
            } else if (op == "polyval") { const Vector c = vec(in); put(flrt::polynomial_value(c, num(in))); }
        } catch (const flrt::Error& e) {
            std::printf("E %d %s\n", static_cast<int>(e.code), e.message.c_str());
            continue;
        }
        std::printf("%s\n", out.empty() ? "" : out.c_str() + 1);
    }
    return 0;
}
"""


def wvec(v):
    return "V %d %s" % (len(v), " ".join(repr(float(x)) for x in v))


def wgrid(m):
    return "M %d %s" % (len(m), " ".join("%d %s" % (len(r), " ".join(repr(float(x)) for x in r)) for r in m))


def parse(line):
    """« E code message », ou la liste des valeurs écrites : un nombre, une liste, une liste de listes."""
    if line.startswith("E "):
        _, code, message = line.split(" ", 2)
        return ("E", int(code), message)
    tokens = line.split()
    items, k = [], 0
    while k < len(tokens):
        tag = tokens[k]
        if tag == "S":
            items.append(float(tokens[k + 1]))
            k += 2
        elif tag == "V":
            n = int(tokens[k + 1])
            items.append([float(x) for x in tokens[k + 2:k + 2 + n]])
            k += 2 + n
        else:
            r, c = int(tokens[k + 1]), int(tokens[k + 2])
            vals = [float(x) for x in tokens[k + 3:k + 3 + r * c]]
            items.append([vals[i * c:(i + 1) * c] for i in range(r)])
            k += 3 + r * c
    return ("OK", items)


def close(a, b, scale=1.0, tol=1e-9):
    if isinstance(b, float) and math.isnan(b):
        return isinstance(a, float) and math.isnan(a)
    return abs(a - b) <= tol * max(1.0, abs(b), scale)


def all_close(got, want, scale=1.0, tol=1e-9):
    if isinstance(want, (list, tuple)) or hasattr(want, "tolist"):
        want = want.tolist() if hasattr(want, "tolist") else want
        return isinstance(got, list) and len(got) == len(want) and all(all_close(g, w, scale, tol) for g, w in zip(got, want))
    return close(got, float(want), scale, tol)


def second_diff(v, h):
    """La dérivée seconde du runtime : différences centrées, la valeur voisine aux deux bouts."""
    n = len(v)
    if n < 3:
        return [0.0] * n
    d = [0.0] * n
    for k in range(1, n - 1):
        d[k] = (v[k + 1] - 2 * v[k] + v[k - 1]) / (h * h)
    d[0], d[-1] = d[1], d[-2]
    return d


def determination(tot, res, y):
    """Le R² du runtime : des ordonnées égales à l'arrondi près (10⁻¹² de la plus grande) donnent 1 si
    l'ajustement les suit, 0 sinon (0.27)."""
    noise = len(y) * (1e-12 * max([abs(v) for v in y] + [0.0])) ** 2
    if tot <= noise:
        return 1.0 if res <= noise else 0.0
    return 1 - res / tot


def gradient(v, h):
    if len(v) < 2:
        return [0.0] * len(v)
    return np.gradient(np.array(v, dtype=float), h).tolist()


def along(f, h, axis, fn=gradient):
    """Dérivée d'un champ selon un axe : 1 le long des rangées (x), 0 le long des colonnes (y)."""
    if not f:
        return []
    if axis == 1:
        return [fn(row, h) for row in f]
    cols = [fn([row[j] for row in f], h) for j in range(len(f[0]))]
    return [[cols[j][i] for j in range(len(f[0]))] for i in range(len(f))]


def test_banc_contre_numpy_et_scipy(tmp_path):
    scipy_integrate = pytest.importorskip("scipy.integrate")
    scipy_interpolate = pytest.importorskip("scipy.interpolate")
    exe = compile_bench(tmp_path, BENCH)
    rng = random.Random(26)

    def value():
        return rng.choice([rng.uniform(-10, 10), float(rng.randint(-5, 5)), rng.uniform(-1e-3, 1e-3)])

    def series(n):
        return [value() for _ in range(n)]

    def abscissas(n, ordered=True):
        x = sorted(rng.uniform(-10, 10) for _ in range(n))
        x = [round(v, 6) for v in x]
        if ordered and len(set(x)) != len(x):
            x = [float(k) for k in range(n)]
        if rng.random() < 0.3:
            x = x[::-1]   # décroissantes : permises pour dériver, pas pour interpoler
        return x

    def step():
        return rng.choice([1.0, 0.5, rng.uniform(0.01, 3), -rng.uniform(0.1, 2)]) if rng.random() < 0.95 else 0.0

    def field(r, c):
        return [[value() for _ in range(c)] for _ in range(r)]

    cases = []
    for _ in range(1500):
        n = rng.randint(0, 9)
        op = rng.choice(["diff", "cumsum", "deriv", "derivxy", "integ", "integxy", "simpson", "cumint", "grad", "div", "curl", "lap", "std",
                         "median", "pct", "rms", "hist", "cov", "interp", "spline", "linfit", "polyfit", "polyval", "expfit"])
        if op in ("diff", "cumsum", "median", "rms"):
            y = series(n)
            if op == "median" and n and rng.random() < 0.1:
                y[rng.randrange(n)] = float("nan")
            cases.append((f"{op} {wvec(y)}", (op, y)))
        elif op in ("deriv", "integ", "simpson", "cumint"):
            y, h = series(n), step()
            cases.append((f"{op} {wvec(y)} {h!r}", (op, y, h)))
        elif op in ("derivxy", "integxy"):
            x = abscissas(n)
            if n > 2 and rng.random() < 0.15:
                x[1], x[2] = x[2], x[1]   # en désordre
            y = series(n if rng.random() < 0.9 else rng.randint(0, 9))
            cases.append((f"{op} {wvec(x)} {wvec(y)}", (op, x, y)))
        elif op in ("grad", "lap"):
            r, c = rng.randint(0, 5), rng.randint(0, 5)
            f = field(r, c)
            if r > 1 and rng.random() < 0.1:
                f[rng.randrange(r)].append(1.0)   # des rangées de longueurs différentes
            dx, dy = step(), step()
            cases.append((f"{op} {wgrid(f)} {dx!r} {dy!r}", (op, f, dx, dy)))
        elif op in ("div", "curl"):
            r, c = rng.randint(0, 5), rng.randint(0, 5)
            fx = field(r, c)
            fy = field(r, c) if rng.random() < 0.9 else field(rng.randint(0, 5), rng.randint(0, 5))
            dx, dy = step(), step()
            cases.append((f"{op} {wgrid(fx)} {wgrid(fy)} {dx!r} {dy!r}", (op, fx, fy, dx, dy)))
        elif op == "std":
            x, sample = series(n), rng.random() < 0.5
            cases.append((f"std {wvec(x)} {int(sample)}", (op, x, sample)))
        elif op == "pct":
            x, p = series(n), rng.choice([0.0, 25.0, 50.0, 90.0, 100.0, rng.uniform(-20, 120)])
            cases.append((f"pct {wvec(x)} {p!r}", (op, x, p)))
        elif op == "hist":
            x = series(n) if rng.random() < 0.8 else [3.0] * n
            bins = rng.choice([1, 2, 3, 5, 10]) if rng.random() < 0.95 else 0
            cases.append((f"hist {wvec(x)} {bins}", (op, x, bins)))
        elif op == "cov":
            x = series(n)
            y = series(n if rng.random() < 0.9 else rng.randint(0, 9))
            if n and rng.random() < 0.1:
                y = [2.0] * n
            cases.append((f"cov {wvec(x)} {wvec(y)}", (op, x, y)))
        elif op in ("interp", "spline"):
            xs = sorted(set(round(rng.uniform(-10, 10), 4) for _ in range(n)))
            ys = series(len(xs))
            if len(xs) > 2 and rng.random() < 0.1:
                xs[0], xs[1] = xs[1], xs[0]   # pas croissantes
            if rng.random() < 0.05:
                ys = series(len(xs) + 1)
            x = rng.choice([rng.uniform(-12, 12), xs[0] if xs else 0.0])
            cases.append((f"{op} {wvec(xs)} {wvec(ys)} {x!r}", (op, xs, ys, x)))
        elif op in ("linfit", "expfit"):
            x = abscissas(n)
            if n and rng.random() < 0.1:
                x = [1.5] * n
            y = series(n)
            if op == "expfit" and rng.random() < 0.85:
                a, b = rng.uniform(0.5, 5), rng.uniform(-1, 1)
                y = [a * math.exp(b * v) * (1 + rng.uniform(-0.05, 0.05)) for v in x]
            cases.append((f"{op} {wvec(x)} {wvec(y)}", (op, x, y)))
        elif op == "polyfit":
            deg = rng.randint(0, 4) if rng.random() < 0.95 else rng.choice([-1, 21])
            m = rng.randint(0, 9)
            x = [round(rng.uniform(-5, 5), 3) for _ in range(m)]
            if m and rng.random() < 0.1:
                x = [x[0]] * m
            y = series(m)
            cases.append((f"polyfit {wvec(x)} {wvec(y)} {deg}", (op, x, y, deg)))
        else:
            c, x = series(n), value()
            cases.append((f"polyval {wvec(c)} {x!r}", (op, c, x)))

    # Des ordonnées toutes égales, que le polynôme ajusté rend à l'arrondi près : R² vaut 1 (0.27).
    for x, y, deg in (([3.686, 4.731, 1.693], [-3.0] * 3, 1), ([0.0, 1.0, 2.0, 3.0, 4.5], [0.1] * 5, 2), ([1.0, 2.0], [0.0, 0.0], 1)):
        cases.append((f"polyfit {wvec(x)} {wvec(y)} {deg}", ("polyfit", x, y, deg)))
        cases.append((f"linfit {wvec(x)} {wvec(y)}", ("linfit", x, y)))
    code, lines = run_bench(exe, stdin="\n".join(c[0] for c in cases) + "\n")
    assert code == 0 and len(lines) == len(cases), lines[-3:]
    assert [parse(line)[1][-1] for line in lines[-6:]] == [1.0] * 6, lines[-6:]
    seen = {"E-4": 0, "E-5": 0, "E-6": 0, "ok": 0}
    for (sent, (op, *args)), line in zip(cases, lines):
        got = parse(line)
        where = f"{sent} -> {line}"

        def expect_error(code, text):
            assert got[0] == "E" and got[1] == code and text in got[2], where
            seen["E%d" % code] += 1

        def expect(*want, scale=1.0, tol=1e-9):
            assert got[0] == "OK" and len(got[1]) == len(want), where
            for g, w in zip(got[1], want):
                assert all_close(g, w, scale, tol), where
            seen["ok"] += 1

        if op == "diff":
            expect(np.diff(args[0]).tolist() if args[0] else [])
        elif op == "cumsum":
            expect(np.cumsum(args[0]).tolist() if args[0] else [], scale=sum(abs(v) for v in args[0]))
        elif op == "median":
            y = args[0]
            expect(float(np.median(y)) if y else 0.0)
        elif op == "rms":
            y = args[0]
            expect(math.sqrt(sum(v * v for v in y) / len(y)) if y else 0.0)
        elif op in ("deriv", "integ", "simpson", "cumint"):
            y, h = args
            if op == "deriv":
                if h == 0:
                    expect_error(-4, "dérivée : le pas doit être un nombre non nul")
                    continue
                expect(gradient(y, h), scale=sum(abs(v) for v in y) / abs(h))
            elif op == "integ":
                expect(float(scipy_integrate.trapezoid(y, dx=h)) if len(y) > 1 else 0.0, scale=sum(abs(v) for v in y) * abs(h))
            elif op == "simpson":
                want = float(scipy_integrate.simpson(y, dx=h)) if len(y) > 2 else (h * (y[0] + y[1]) / 2 if len(y) == 2 else 0.0)
                expect(want, scale=sum(abs(v) for v in y) * abs(h) * 2)
            else:
                expect(scipy_integrate.cumulative_trapezoid(y, dx=h, initial=0).tolist() if y else [], scale=sum(abs(v) for v in y) * abs(h))
        elif op in ("derivxy", "integxy"):
            x, y = args
            what = "dérivée selon des abscisses" if op == "derivxy" else "intégrale selon des abscisses"
            if len(x) != len(y):
                expect_error(-5, f"{what} : les deux séries n'ont pas la même taille ({len(x)} et {len(y)})")
                continue
            if op == "integxy":
                expect(float(scipy_integrate.trapezoid(y, x)) if len(y) > 1 else 0.0, scale=sum(abs(v) for v in y) * 20)
                continue
            diffs = [b - a for a, b in zip(x, x[1:])]
            if diffs and not (all(d > 0 for d in diffs) or all(d < 0 for d in diffs)):
                expect_error(-4, "les abscisses doivent croître, ou décroître, strictement")
                continue
            if len(y) < 2:
                expect([0.0] * len(y))
                continue
            span = min(abs(d) for d in diffs)
            expect(np.gradient(np.array(y), np.array(x)).tolist(), scale=sum(abs(v) for v in y) / span ** 2)
        elif op in ("grad", "lap"):
            f, dx, dy = args
            if dx == 0 or dy == 0:
                expect_error(-4, "le pas d%s doit être un nombre non nul" % ("x" if dx == 0 else "y"))
                continue
            if f and any(len(r) != len(f[0]) for r in f):
                expect_error(-5, "les rangées du champ n'ont pas toutes la même longueur")
                continue
            scale = sum(abs(v) for r in f for v in r) / min(abs(dx), abs(dy)) ** 2
            if op == "grad":
                expect(along(f, dx, 1), along(f, dy, 0), scale=scale)
            else:
                lx, ly = along(f, dx, 1, second_diff), along(f, dy, 0, second_diff)
                expect([[a + b for a, b in zip(ra, rb)] for ra, rb in zip(lx, ly)], scale=scale)
        elif op in ("div", "curl"):
            fx, fy, dx, dy = args
            what = "divergence" if op == "div" else "rotationnel"
            if dx == 0 or dy == 0:
                expect_error(-4, "%s : le pas d%s doit être un nombre non nul" % (what, "x" if dx == 0 else "y"))
                continue
            shape = lambda m: (len(m), len(m[0]) if m else 0)
            if shape(fx) != shape(fy):
                expect_error(-5, "%s : les deux composantes du champ n'ont pas les mêmes dimensions" % what)
                continue
            scale = sum(abs(v) for r in fx + fy for v in r) / min(abs(dx), abs(dy))
            if op == "div":
                a, b = along(fx, dx, 1), along(fy, dy, 0)
                expect([[p + q for p, q in zip(ra, rb)] for ra, rb in zip(a, b)], scale=scale)
            else:
                a, b = along(fy, dx, 1), along(fx, dy, 0)
                expect([[p - q for p, q in zip(ra, rb)] for ra, rb in zip(a, b)], scale=scale)
        elif op == "std":
            x, sample = args
            if not x or (sample and len(x) < 2):
                expect(float(np.mean(x)) if x else 0.0, 0.0, 0.0)
                continue
            ddof = 1 if sample else 0
            expect(float(np.mean(x)), float(np.std(x, ddof=ddof)), float(np.var(x, ddof=ddof)), scale=100)
        elif op == "pct":
            x, p = args
            expect(float(np.percentile(x, min(100.0, max(0.0, p)))) if x else 0.0)
        elif op == "hist":
            x, bins = args
            if bins < 1:
                expect_error(-4, "histogramme : le nombre de classes doit aller de 1 à 1 000 000 (0 reçu)")
                continue
            counts, edges = np.histogram(x, bins=bins) if x else np.histogram([], bins=bins, range=(0, 1))
            assert got[0] == "OK" and [int(v) for v in got[1][0]] == counts.tolist(), where
            assert all_close(got[1][1], ((edges[:-1] + edges[1:]) / 2).tolist()), where
            seen["ok"] += 1
        elif op == "cov":
            x, y = args
            if len(x) != len(y):
                expect_error(-5, f"covariance : les deux séries n'ont pas la même taille ({len(x)} et {len(y)})")
                continue
            if len(x) < 2:
                expect(0.0, 0.0)
                continue
            cov = float(np.cov(x, y, ddof=1)[0][1])
            r = 0.0 if np.std(x) == 0 or np.std(y) == 0 else float(np.corrcoef(x, y)[0][1])
            expect(cov, r, scale=100)
        elif op in ("interp", "spline"):
            xs, ys, x = args
            what = "interpoler" if op == "interp" else "spline cubique"
            if len(xs) != len(ys):
                expect_error(-5, f"{what} : les deux séries n'ont pas la même taille")
                continue
            if not xs:
                expect_error(-5, f"{what} : la courbe n'a aucun point")
                continue
            if any(b <= a for a, b in zip(xs, xs[1:])):
                expect_error(-4, f"{what} : les abscisses doivent croître strictement")
                continue
            if x <= xs[0] or x >= xs[-1] or len(xs) == 1:
                expect(ys[0] if x <= xs[0] else ys[-1])
            elif op == "interp":
                expect(float(np.interp(x, xs, ys)), scale=10)
            else:
                expect(float(scipy_interpolate.CubicSpline(xs, ys, bc_type="natural")(x)), scale=1000, tol=1e-8)
        elif op in ("linfit", "expfit"):
            x, y = args
            what = "ajustement linéaire" if op == "linfit" else "ajustement exponentiel"
            if op == "expfit" and any(v <= 0 for v in y):
                expect_error(-4, "ajustement exponentiel : les ordonnées doivent être positives")
                continue
            if len(x) < 2:
                expect_error(-6, f"{what} : il faut au moins deux points")
                continue
            if len(set(x)) == 1:
                expect_error(-6, f"{what} : les points ont tous la même abscisse")
                continue
            ly = [math.log(v) for v in y] if op == "expfit" else y
            slope, intercept = np.polyfit(x, ly, 1).tolist()
            if op == "linfit":
                fitted = [slope * v + intercept for v in x]
                a, b = slope, intercept
            else:
                a, b = math.exp(intercept), slope
                fitted = [a * math.exp(b * v) for v in x]
            tot = sum((v - sum(y) / len(y)) ** 2 for v in y)
            res = sum((v - w) ** 2 for v, w in zip(y, fitted))
            r2 = determination(tot, res, y)
            expect(a, b, r2, scale=1e3, tol=1e-7)
        elif op == "polyfit":
            x, y, deg = args
            if deg < 0 or deg > 20:
                expect_error(-4, "ajustement polynomial : le degré doit aller de 0 à 20 (%d reçu)" % deg)
                continue
            if len(x) < deg + 1:
                expect_error(-6, "ajustement polynomial : il faut au moins %d points pour un degré %d" % (deg + 1, deg))
                continue
            if len(set(x)) < deg + 1:
                expect_error(-6, "les abscisses ne sont pas assez distinctes pour fixer un polynôme de degré %d" % deg)
                continue
            want = np.polynomial.polynomial.polyfit(x, y, deg)
            assert got[0] == "OK" and len(got[1][0]) == deg + 1, where
            # Les coefficients d'un polynôme de haut degré sont mal conditionnés : on compare ses valeurs.
            ymax = max([abs(v) for v in y] + [1.0])
            for v in x + [min(x), max(x), (min(x) + max(x)) / 2]:
                assert abs(np.polynomial.polynomial.polyval(v, got[1][0]) - np.polynomial.polynomial.polyval(v, want)) <= 1e-6 * ymax, where
            fitted = np.polynomial.polynomial.polyval(np.array(x), want)
            tot = float(np.sum((np.array(y) - np.mean(y)) ** 2))
            res = float(np.sum((np.array(y) - fitted) ** 2))
            r2 = determination(tot, res, y)
            assert abs(got[1][1] - r2) <= 1e-6, where
            seen["ok"] += 1
        else:
            c, x = args
            expect(float(np.polynomial.polynomial.polyval(x, c)) if c else 0.0, scale=sum(abs(v) for v in c) * max(1.0, abs(x)) ** max(len(c), 1))
    # La campagne couvre les quatre issues.
    assert seen["ok"] > 900 and seen["E-4"] > 30 and seen["E-5"] > 30 and seen["E-6"] > 10, seen


SQUARES = [0, 1, 4, 9, 16]       # x² pour x de 0 à 4
DATA = [2, 4, 4, 4, 5, 5, 7, 9]


def test_les_blocs_dans_un_programme(tmp_path):
    """Les vingt-quatre blocs de la famille, dans un programme généré, sur des données dont le résultat se
    calcule à la main. « Interpoler » et « Évaluer un polynôme » s'appliquent aussi à un tableau de x."""
    arr = lambda nid, v, y: node(nid, "const.f64_array", 20, y, value=v)
    grid = lambda nid, v, y: node(nid, "alg.matrix", 20, y, value=v)
    nodes = [
        arr("y", SQUARES, 20), arr("xn", [0, 1, 3, 4, 6], 60), arr("yn", [0, 1, 9, 16, 36], 100),
        grid("F", [[0, 1, 2], [1, 2, 3], [2, 3, 4]], 140), grid("G", [[0, 1, 4], [1, 2, 5], [4, 5, 8]], 180),
        arr("d", DATA, 220), arr("v", [3, 4], 260), arr("x4", [1, 2, 3, 4], 300), arr("y4", [2, 4, 6, 8], 340), arr("l4", [3, 5, 7, 9], 380),
        arr("xs", [0, 1, 2], 420), arr("ys", [0, 10, 20], 460), arr("xq", [-1, 0.5, 3], 500), arr("sx", [0, 1, 2, 3], 540), arr("sy", [0, 1, 8, 27], 580),
        arr("px", [0, 1, 2, 3, 4], 620), arr("py", [1, 3, 7, 13, 21], 660), arr("ex", [0, 1, 2, 3], 700),
        arr("ey", [2 * math.exp(-0.5 * k) for k in range(4)], 740),
        const("p90", "f64", 90, 20, 780), const("pop", "bool", False, 20, 820), const("n7", "i32", 7, 20, 860), const("x125", "f64", 1.25, 20, 900),
        const("x15", "f64", 1.5, 20, 940),
    ]
    wires = []
    rows = []   # (bloc, entrées, sorties à afficher)

    def block(nid, type, inputs, outs=("out",)):
        rows.append((nid, type, inputs, outs))

    block("b1", "ana.diff", {"y": "y"})
    block("b2", "ana.cumsum", {"y": "y"})
    block("b3", "ana.deriv", {"y": "y"})
    block("b4", "ana.deriv_xy", {"x": "xn", "y": "yn"})
    block("b5", "ana.integ", {"y": "y"})
    block("b6", "ana.integ_xy", {"x": "xn", "y": "yn"})
    block("b7", "ana.simpson", {"y": "y"})
    block("b8", "ana.cumint", {"y": "y"})
    block("b9", "ana.grad", {"f": "F"}, ("gx", "gy"))
    block("b10", "ana.div", {"fx": "F", "fy": "F"})
    block("b11", "ana.curl", {"fx": "F", "fy": "F"})
    block("b12", "ana.laplacian", {"f": "G"})
    block("b13", "stat.std", {"x": "d", "sample": "pop"}, ("mean", "sd", "var"))
    block("b14", "stat.median", {"x": "d"})
    block("b15", "stat.percentile", {"x": "d", "p": "p90"})
    block("b16", "stat.rms", {"x": "v"})
    block("b17", "stat.histogram", {"x": "d", "n": "n7"}, ("counts", "centers"))
    block("b18", "stat.correl", {"x": "x4", "y": "y4"}, ("cov", "r"))
    block("b19", "fit.interp", {"xs": "xs", "ys": "ys", "x": "x125"})
    block("b20", "fit.interp", {"xs": "xs", "ys": "ys", "x": "xq"})
    block("b21", "fit.spline", {"xs": "sx", "ys": "sy", "x": "x15"})
    block("b22", "fit.linear", {"x": "x4", "y": "l4"}, ("slope", "intercept", "r2"))
    block("b23", "fit.poly", {"x": "px", "y": "py"}, ("coefs", "r2"))
    block("b24", "fit.polyval", {"x": "xs"}, ("out",))
    block("b25", "fit.exp", {"x": "ex", "y": "ey"}, ("a", "b", "r2"))
    y, w = 20, 100
    for nid, type, inputs, outs in rows:
        nodes.append(node(nid, type, 300, y))
        for pin, src in inputs.items():
            wires.append(wire(w, (src, "out"), (nid, pin)))
            w += 1
        for k, o in enumerate(outs):
            nodes.append(show(f"{nid}s{k}", 600, y + 30 * k))
            wires.append(wire(w, (nid, o), (f"{nid}s{k}", "x")))
            w += 1
        y += 30 * len(outs) + 20
    wires.append(wire(w, ("b23", "coefs"), ("b24", "c")))   # « Évaluer un polynôme » reçoit les coefficients ajustés
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == [
        "[1, 3, 5, 7]", "[0, 1, 5, 14, 30]", "[1, 2, 4, 6, 7]", "[1, 2, 6, 8, 10]", "22", "75", "21.3333333333333", "[0, 0.5, 3, 9.5, 22]",
        "[[1, 1, 1], [1, 1, 1], [1, 1, 1]]", "[[1, 1, 1], [1, 1, 1], [1, 1, 1]]", "[[2, 2, 2], [2, 2, 2], [2, 2, 2]]", "[[0, 0, 0], [0, 0, 0], [0, 0, 0]]",
        "[[4, 4, 4], [4, 4, 4], [4, 4, 4]]",
        "5", "2", "4", "4.5", "7.6", "3.53553390593274", "[1, 0, 3, 2, 0, 1, 1]", "[2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5]",
        "3.33333333333333", "1", "12.5", "[0, 5, 20]", "3.15", "2", "1", "1", "[1, 1, 1]", "1", "[1, 3, 7]", "2", "-0.5", "1",
    ]
    cpp = (tmp_path / "P" / "build" / "gen" / "vi_Main.cpp").read_text(encoding="utf-8")
    assert '#include "fl_analysis.h"' in cpp
    # « Interpoler » sur un tableau de x : la courbe passe entière, chaque x est interpolé.
    assert "flrt::map_n([&](double e0) -> double { return flrt::interpolate(f64_array_xs, f64_array_ys, e0, " in cpp
    strict(d)


def test_les_erreurs_attrapees(tmp_path):
    """Un pas nul (−4), deux séries de tailles différentes (−5), une droite par des points de même abscisse
    (−6) : trois gestions d'erreur les attrapent, avec leur code et leur message."""
    def guarded(nid, y, body):
        handler = ([show(nid + "c", 60, 20), show(nid + "m", 60, 80)],
                   [wire(nid + "w1", (nid, "code"), (nid + "c", "x")), wire(nid + "w2", (nid, "message"), (nid + "m", "x"))])
        return struct(nid, "try", 20, y, 620, 220, frames=[body, handler, ([], [])])

    t1 = guarded("T1", 20, ([node("y", "const.f64_array", 20, 20, value=[1, 2, 3]), const("h", "f64", 0, 20, 80), node("d", "ana.deriv", 180, 20),
                             show("s", 400, 20)],
                            [wire(1, ("y", "out"), ("d", "y")), wire(2, ("h", "out"), ("d", "h")), wire(3, ("d", "out"), ("s", "x"))]))
    t2 = guarded("T2", 300, ([node("a", "const.f64_array", 20, 20, value=[0, 1]), node("b", "const.f64_array", 20, 80, value=[0, 1, 2]),
                              const("x", "f64", 0.5, 20, 140), node("i", "fit.interp", 180, 20), show("s2", 400, 20)],
                             [wire(4, ("a", "out"), ("i", "xs")), wire(5, ("b", "out"), ("i", "ys")), wire(6, ("x", "out"), ("i", "x")),
                              wire(7, ("i", "out"), ("s2", "x"))]))
    t3 = guarded("T3", 580, ([node("p", "const.f64_array", 20, 20, value=[2, 2, 2]), node("q", "const.f64_array", 20, 80, value=[1, 2, 3]),
                              node("l", "fit.linear", 180, 20), show("s3", 400, 20)],
                             [wire(8, ("p", "out"), ("l", "x")), wire(9, ("q", "out"), ("l", "y")), wire(10, ("l", "slope"), ("s3", "x"))]))
    code, out, d = run_project(tmp_path, {"Main": ([t1, t2, t3], [])})
    assert code == 0, out
    assert program_output(out) == [
        "-4", "dérivée : le pas doit être un nombre non nul (0 reçu)",
        "-5", "interpoler : les deux séries n'ont pas la même taille (2 et 3)",
        "-6", "ajustement linéaire : les points ont tous la même abscisse, la pente n'est pas définie",
    ]
    strict(d)


def test_types_dans_l_analyse(tmp_path):
    """Un tableau d'entiers se convertit ; un tableau à une dimension sur un champ, un tableau sur la courbe
    d'« Interpoler » qui attend un tableau, sont des erreurs de type. Deux tableaux de x de dimensions
    différentes ne vont pas sur le même « Interpoler »."""
    nodes = [node("ints", "const.i32_array", 20, 20, value=[1, 4, 9]), node("d", "ana.deriv", 160, 20), show("s1", 320, 20),
             node("v", "const.f64_array", 20, 100, value=[1, 2]), node("g", "ana.grad", 160, 100), show("s2", 320, 100),
             const("one", "f64", 1, 20, 180), node("i", "fit.interp", 160, 180), show("s3", 320, 180),
             node("m", "alg.matrix", 20, 260, value=[[1, 2], [3, 4]]), node("i2", "fit.interp", 160, 260), show("s4", 320, 260)]
    wires = [wire(1, ("ints", "out"), ("d", "y")), wire(2, ("d", "out"), ("s1", "x")),
             wire(3, ("v", "out"), ("g", "f")), wire(4, ("g", "gx"), ("s2", "x")),
             wire(5, ("one", "out"), ("i", "xs")), wire(6, ("v", "out"), ("i", "ys")), wire(7, ("v", "out"), ("i", "x")), wire(8, ("i", "out"), ("s3", "x")),
             wire(9, ("v", "out"), ("i2", "xs")), wire(10, ("v", "out"), ("i2", "ys")), wire(11, ("m", "out"), ("i2", "x")), wire(12, ("i2", "out"), ("s4", "x"))]
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1
    assert "Types incompatibles sur l'entrée « champ » de « Gradient d'un champ » : attendu tableau à 2 dimensions de flottants (DBL), reçu tableau de flottants (DBL)." in out
    assert "Types incompatibles sur l'entrée « abscisses » de « Interpoler » : attendu tableau de flottants (DBL), reçu flottant (DBL)." in out
    assert "[Main / d]" not in out          # un tableau d'entiers se dérive
    assert "[Main / i2]" not in out         # une matrice de x : chacun de ses éléments est interpolé
