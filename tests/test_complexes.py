"""Nombres complexes (0.17) : le type c64 (flrt::Complex, std::complex<double>, CDB dans LabVIEW), sa constante et
l'unité i, les blocs numériques qui calculent aussi en complexes (« complex »), ceux qui les écartent
parce qu'ils rangent leurs valeurs (« ordered »), le groupe « Complexes » (Re/Im, polaire, module,
argument, conjugué), les tableaux de complexes élément par élément ; FLRT_COMPLEX, qui n'inclut
<complex> que dans un projet qui en emploie. Les résultats sont comparés à cmath.

    python3 -m pytest tests/test_complexes.py
"""
import cmath
import math
import random
import re

from test_arrays import strict
from test_comparaisons import Program
from test_core import check, make_project, node, program_output, run_project, wire, cli
from test_structures import generated
from test_variables import const, rd, show, var, wr


def parse_complex(text):
    """« 1+2i », « -0.5-3i », « 1e-05+2.5e+20i » : le complexe tel que le programme l'écrit. Les deux
    parties se séparent au dernier signe qui ne suit pas un « e »."""
    assert text.endswith("i"), text
    body = text[:-1]
    k = max(i for i, ch in enumerate(body) if ch in "+-" and i > 0 and body[i - 1] not in "eE")
    return complex(float(body[:k]), float(body[k:]))


def close(got, want, tol=1e-11):
    if isinstance(want, list):
        return isinstance(got, list) and len(got) == len(want) and all(close(g, w, tol) for g, w in zip(got, want))
    if isinstance(want, complex):
        got = parse_complex(got) if isinstance(got, str) else got
        return isinstance(got, complex) and all(abs(a - b) <= tol * max(1.0, abs(b)) for a, b in ((got.real, want.real), (got.imag, want.imag)))
    if isinstance(want, bool):
        return got == ("true" if want else "false")
    return abs(float(got) - want) <= tol * max(1.0, abs(want))


def items(line):
    """Ligne affichée : une valeur, ou un tableau de valeurs (« [1+2i, 3-4i] »), emboîtés au besoin."""
    line = line.strip()
    if not line.startswith("["):
        return line
    depth, start, out = 0, 1, []
    inner = line[1:-1]
    if not inner:
        return []
    for k, ch in enumerate(inner + ","):
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(items(inner[start - 1:k]))
            start = k + 2
    return out


def c64(z):
    return [z.real, z.imag]


class CProgram(Program):
    """Les lignes d'un Program, chaque résultat comparé par close (complexes, réels, booléens)."""

    def run_with(self, tmp_path, compare):
        d = make_project(str(tmp_path / "p"), {"Main": (self.nodes, self.wires, self.variables)})
        code, out = cli("run", d)
        assert code == 0, out[-3000:]
        lines = program_output(out)
        assert len(lines) == len(self.expected)
        for k, (line, want) in enumerate(zip(lines, self.expected)):
            assert compare(items(line), want), (k, line, want)
        return d


ONE = {
    "num.neg": lambda z: -z, "num.square": lambda z: z * z, "num.inv": lambda z: 1 / z, "num.sqrt": cmath.sqrt,
    "num.exp": cmath.exp, "num.ln": cmath.log, "num.log10": cmath.log10, "num.sin": cmath.sin, "num.cos": cmath.cos,
    "num.tan": cmath.tan, "num.asin": cmath.asin, "num.acos": cmath.acos, "num.atan": cmath.atan, "num.sinh": cmath.sinh,
    "num.cosh": cmath.cosh, "num.tanh": cmath.tanh, "num.asinh": cmath.asinh, "num.acosh": cmath.acosh, "num.atanh": cmath.atanh,
    "num.conj": lambda z: z.conjugate(),
}
TWO = {
    "num.add": ("x", "y", lambda a, b: a + b), "num.sub": ("x", "y", lambda a, b: a - b), "num.mul": ("x", "y", lambda a, b: a * b),
    "num.div": ("x", "y", lambda a, b: a / b), "num.pow": ("x", "y", lambda a, b: cmath.exp(b * cmath.log(a))),
    "num.logn": ("x", "b", lambda a, b: cmath.log(a) / cmath.log(b)),
}
TO_REAL = {"num.real": lambda z: z.real, "num.imag": lambda z: z.imag, "num.modulus": abs, "num.arg": cmath.phase}


def test_operations_sur_des_complexes(tmp_path):
    """Chaque bloc qui calcule en complexes, sur 1,5−2i (et 0,75+0,5i pour ceux à deux entrées) ; un réel
    et un entier mêlés à un complexe ; les blocs du groupe Complexes ; l'affichage."""
    z, w = complex(1.5, -2), complex(0.75, 0.5)
    p = CProgram()
    for block, f in ONE.items():
        p.line(block, [("x" if block != "num.conj" else "z", "c64", c64(z))], f(z))
    for block, (a, b, f) in TWO.items():
        p.line(block, [(a, "c64", c64(z)), (b, "c64", c64(w))], f(z, w))
    for block, f in TO_REAL.items():
        p.line(block, [("z", "c64", c64(z))], f(z))
    p.line("num.add", [("x", "i32", 2), ("y", "c64", c64(w))], 2 + w)
    p.line("num.mul", [("x", "c64", c64(w)), ("y", "f64", -0.5)], w * -0.5)
    p.line("num.sin", [("x", "f64", 0.5)], math.sin(0.5))                # un réel reste un réel
    p.line("num.complex", [("re", "f64", 3), ("im", "i32", -4)], complex(3, -4))
    p.line("num.polar", [("r", "f64", 2), ("t", "f64", math.pi / 6)], cmath.rect(2, math.pi / 6))
    p.line("num.polar", [("r", "f64", -1), ("t", "f64", 0.25)], complex(-math.cos(0.25), -math.sin(0.25)))   # module négatif
    p.line("num.real", [("z", "f64", 2.5)], 2.5)                       # un réel devient un complexe sur une broche complexe
    p.line("cmp.eq", [("x", "c64", c64(z)), ("y", "c64", c64(z))], True)
    p.line("cmp.ne", [("x", "c64", [2, 0]), ("y", "i32", 2)], False)
    d = p.run_with(tmp_path, close)
    cpp = generated(d)
    assert "#define FLRT_COMPLEX" in cpp
    assert "const flrt::Complex add_b20 = x20_x + x20_y;" in cpp
    strict(d)


def test_constantes_et_affichage(tmp_path):
    """La constante complexe et i ; i² vaut −1 ; l'affichage d'un complexe, d'un tableau de complexes
    et d'une sortie du VI principal."""
    nodes = [node("z", "const.c64", 20, 20, value=[1, -0.5]), show("s1", 300, 20),
             node("i", "const.i", 20, 80), node("q", "num.square", 120, 80), show("s2", 300, 80),
             node("b", "arr.build", 120, 140, repeat=2), show("s3", 300, 140), wr("w1", "v1", 300, 200)]
    wires = [wire(1, ("z", "out"), ("s1", "x")), wire(2, ("i", "out"), ("q", "x")), wire(3, ("q", "out"), ("s2", "x")),
             wire(4, ("z", "out"), ("b", "e")), wire(5, ("i", "out"), ("b", "e2")), wire(6, ("b", "out"), ("s3", "x")),
             wire(7, ("q", "out"), ("w1", "in"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, [var("v1", "carré", "c64", "out", [0, 0])])})
    assert code == 0, out
    assert program_output(out) == ["1-0.5i", "-1+0i", "[1-0.5i, 0+1i]", "carré = -1+0i"]
    cpp = generated(d)
    assert "flrt::Complex(1.0, -0.5)" in cpp
    header = open(str(d) + "/build/gen/vi_Main.h", encoding="utf-8").read()
    assert "#include <complex>" in header and "namespace flrt { using Complex = std::complex<double>; }" in header
    main = open(str(d) + "/build/gen/main.cpp", encoding="utf-8").read()
    assert "#define FLRT_COMPLEX" in main
    strict(d)


def test_tableaux_de_complexes(tmp_path):
    """Élément par élément : « Sinus » d'un tableau de complexes, un tableau de complexes et un réel,
    Re/Im de deux tableaux de flottants, la partie réelle d'une matrice ; somme et moyenne ;
    « Indexer », « Rechercher » et « Égal élément par élément ? » sur des complexes."""
    zs = [complex(1, 2), complex(-0.5, 0), complex(0, -3)]
    mat = [[complex(1, 1), complex(2, -1)], [complex(0, 0.5)]]
    p = CProgram()
    p.line("num.sin", [("x", "c64[]", [c64(z) for z in zs])], [cmath.sin(z) for z in zs])
    p.line("num.add", [("x", "c64[]", [c64(z) for z in zs]), ("y", "f64", 0.5)], [z + 0.5 for z in zs])
    p.line("num.complex", [("re", "f64[]", [1, 2, 3]), ("im", "i32[]", [4, 5])], [complex(1, 4), complex(2, 5)])
    p.line("num.real", [("z", "c64[][]", [[c64(z) for z in row] for row in mat])], [[z.real for z in row] for row in mat])
    p.line("num.modulus", [("z", "c64[]", [c64(z) for z in zs])], [abs(z) for z in zs])
    p.line("arr.sum", [("a", "c64[]", [c64(z) for z in zs])], sum(zs))
    p.line("arr.mean", [("a", "c64[]", [c64(z) for z in zs])], sum(zs) / 3)
    p.line("arr.mean", [("a", "c64[]", [])], complex(0, 0))
    p.line("arr.index", [("a", "c64[]", [c64(z) for z in zs]), ("i", "i32", 2)], zs[2])
    p.line("arr.search", [("a", "c64[]", [c64(z) for z in zs]), ("x", "c64", [-0.5, 0])], 1)
    p.line("cmp.eq_each", [("x", "c64[]", [c64(z) for z in zs]), ("y", "f64", -0.5)], [False, True, False])
    d = p.run_with(tmp_path, close)
    assert "flrt::map_n([](flrt::Complex e0) -> flrt::Complex { return std::sin(e0); }, x0_x)" in generated(d)
    strict(d)


def test_sous_vi_et_globales(tmp_path):
    """Un sous-VI qui reçoit et rend un complexe, une globale et une constante du projet complexes : tout
    le projet définit FLRT_COMPLEX, chaque en-tête inclut <complex> s'il en a besoin."""
    sub = ([rd("a", "in1", 20, 20), node("c", "num.conj", 160, 20), wr("b", "out1", 300, 20)],
           [wire(1, ("a", "out"), ("c", "z")), wire(2, ("c", "out"), ("b", "in"))],
           [var("in1", "z", "c64", "in", [0, 0]), var("out1", "z barre", "c64", "out", [0, 0])])
    main = ([node("k", "const.c64", 20, 20, value=[3, 4]), node("s", "subvi", 160, 20, vi="Conj"), show("o", 340, 20),
             rd("g", "G1", 20, 80), node("m", "num.mul", 160, 80), show("o2", 340, 80)],
            [wire(1, ("k", "out"), ("s", "in1")), wire(2, ("s", "out1"), ("o", "x")),
             wire(3, ("g", "out"), ("m", "x")), wire(4, ("s", "out1"), ("m", "y")), wire(5, ("m", "out"), ("o2", "x"))])
    globals_ = [{"id": "G1", "name": "gain", "type": "c64", "default": [0, 1], "const": True}]
    code, out, d = run_project(tmp_path, {"Main": main, "Conj": sub}, globals=globals_)
    assert code == 0, out
    assert program_output(out) == ["3-4i", "4+3i"]
    gen = str(d) + "/build/gen/"
    assert "#include <complex>" in open(gen + "vi_Conj.h", encoding="utf-8").read()
    assert "#include <complex>" in open(gen + "fl_globals.h", encoding="utf-8").read()
    assert "inline constexpr flrt::Complex gain = flrt::Complex(0.0, 1.0);" in open(gen + "fl_globals.h", encoding="utf-8").read()
    for name in ("vi_Main.cpp", "vi_Conj.cpp", "main.cpp"):
        assert "#define FLRT_COMPLEX" in open(gen + name, encoding="utf-8").read(), name
    strict(d)


def test_un_projet_sans_complexe(tmp_path):
    """Un projet sans complexe ne définit pas FLRT_COMPLEX : <complex> n'est pas compilé."""
    nodes = [const("k", "f64", 2, 20, 20), node("s", "num.sqrt", 160, 20), show("o", 300, 20)]
    wires = [wire(1, ("k", "out"), ("s", "x")), wire(2, ("s", "out"), ("o", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    gen = str(d) + "/build/gen/"
    for name in ("vi_Main.cpp", "vi_Main.h", "main.cpp"):
        text = open(gen + name, encoding="utf-8").read()
        assert "FLRT_COMPLEX" not in text and "<complex>" not in text, name


def test_ce_qui_reste_refuse(tmp_path):
    """Un complexe sur un bloc qui ne calcule pas en complexes, sur un bloc qui range ses valeurs, sur un
    indice, sur une variable flottante ; un tableau de complexes sur « Arrondir vers −∞ » : une erreur
    chacun, une seule pour « Inférieur ? »."""
    nodes = [
        node("z", "const.c64", 20, 20, value=[1, 2]),
        node("r", "num.round", 200, 20), show("s1", 400, 20),
        node("ab", "num.abs", 200, 80), show("s2", 400, 80),
        node("lt", "cmp.lt", 200, 140), show("s3", 400, 140),
        rd("r1", "v1", 20, 200), node("so", "arr.sort", 200, 200), show("s4", 400, 200),
        node("fl", "num.floor", 200, 260), show("s5", 400, 260),
        wr("w1", "v2", 400, 320),
        node("ix", "arr.index", 200, 380), show("s6", 400, 380),
    ]
    wires = [
        wire(1, ("z", "out"), ("r", "x")), wire(2, ("r", "out"), ("s1", "x")),
        wire(3, ("z", "out"), ("ab", "x")), wire(4, ("ab", "out"), ("s2", "x")),
        wire(5, ("z", "out"), ("lt", "x")), wire(6, ("z", "out"), ("lt", "y")), wire(7, ("lt", "out"), ("s3", "x")),
        wire(8, ("r1", "out"), ("so", "a")), wire(9, ("so", "out"), ("s4", "x")),
        wire(10, ("r1", "out"), ("fl", "x")), wire(11, ("fl", "out"), ("s5", "x")),
        wire(12, ("z", "out"), ("w1", "in")),
        wire(13, ("r1", "out"), ("ix", "a")), wire(14, ("z", "out"), ("ix", "i")), wire(15, ("ix", "out"), ("s6", "x")),
    ]
    code, out = check(tmp_path, {"Main": (nodes, wires, [var("v1", "zs", "c64[]", "local", [[1, 2]]), var("v2", "x", "f64", "local", 0)])})
    assert code == 1
    for message in (
        "Types incompatibles sur l'entrée « x » de « Arrondir » : attendu flottant (DBL), reçu complexe (CDB).",
        "Types incompatibles sur l'entrée « x » de « Valeur absolue » : attendu numérique, reçu complexe (CDB).",
        "« Inférieur ? » ne s'applique pas à des complexes : ils n'ont pas d'ordre.",
        "« Trier » ne s'applique pas à des complexes : ils n'ont pas d'ordre.",
        "Types incompatibles sur l'entrée « x » de « Arrondir vers −∞ » : attendu flottant (DBL), reçu tableau de complexes (CDB).",
        "Types incompatibles sur l'entrée « indice » de « Indexer un tableau » : attendu entier (I32), reçu complexe (CDB).",
        "Types incompatibles sur la variable « x » : attendu flottant (DBL), reçu complexe (CDB).",
    ):
        assert message in out, message
    assert out.count("erreur [") == 7, out


def test_un_bloc_du_projet(tmp_path):
    """Un bloc du projet qui porte « complex » calcule en complexes ; « complex » et « ordered » mal écrits
    écartent le bloc."""
    lib = {"format": 1, "library": "banc", "blocks": [
        {"id": "banc.moitie", "name": "Moitié", "category": "Banc", "complex": True, "map": True,
         "inputs": [{"id": "x", "name": "x", "type": "f64"}], "outputs": [{"id": "out", "name": "x/2", "type": "f64"}], "expr": "$x / 2.0"},
        {"id": "banc.a", "name": "A", "complex": "oui", "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$x"},
        {"id": "banc.b", "name": "B", "ordered": 1, "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$x"},
    ]}
    nodes = [node("z", "const.c64", 20, 20, value=[1, 3]), node("h", "banc.moitie", 200, 20), show("s1", 400, 20),
             rd("r", "v1", 20, 80), node("h2", "banc.moitie", 200, 80), show("s2", 400, 80)]
    wires = [wire(1, ("z", "out"), ("h", "x")), wire(2, ("h", "out"), ("s1", "x")),
             wire(3, ("r", "out"), ("h2", "x")), wire(4, ("h2", "out"), ("s2", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, [var("v1", "zs", "c64[]", "local", [[2, 0], [0, 4]])])},
                               blocs={"banc.blocks.json": lib})
    assert code == 0, out
    assert program_output(out) == ["0.5+1.5i", "[1+0i, 0+2i]"]
    for message in ("bloc « banc.a » ignoré — « complex » vaut true ou false", "bloc « banc.b » ignoré — « ordered » vaut true ou false"):
        assert message in out, message
    strict(d)


# --- Tirage au hasard, comparé à cmath ----------------------------------------------------------

def test_tirages_au_hasard(tmp_path):
    """300 calculs tirés au hasard : un bloc parmi ceux qui calculent en complexes et ceux du groupe
    Complexes, sur des complexes, des réels ou des entiers, en valeurs simples ou en tableaux d'une ou deux
    dimensions (vides compris). Les complexes restent loin des coupures des fonctions (partie imaginaire
    jamais nulle) et des débordements. Chaque résultat est comparé à cmath."""
    rng = random.Random(170)

    def cz():
        return complex(round(rng.uniform(-2, 2), 3), rng.choice([-1, 1]) * round(rng.uniform(0.1, 1.5), 3))

    def value(kind, rank):
        if rank == 0:
            return cz() if kind == "c64" else (rng.randint(-3, 3) or 1) if kind == "i32" else round(rng.uniform(-2, 2), 3) or 0.5
        if rank == 1:
            return [value(kind, 0) for _ in range(rng.randint(0, 3))]
        return [[value(kind, 0) for _ in range(rng.randint(0, 3))] for _ in range(rng.randint(0, 2))]

    def jsonv(kind, v):
        if isinstance(v, list):
            return [jsonv(kind, x) for x in v]
        return c64(v) if kind == "c64" else v

    def no_one(v):
        """Une base 1 n'a pas de logarithme : le calcul de référence de Python s'arrêterait."""
        if isinstance(v, list):
            return [no_one(x) for x in v]
        return 2 if v == 1 else v

    def apply(f, args):
        if any(isinstance(a, list) for a in args):
            n = min(len(a) for a in args if isinstance(a, list))
            return [apply(f, [a[k] if isinstance(a, list) else a for a in args]) for k in range(n)]
        return f(*args)

    p = CProgram()
    for _ in range(300):
        rank = rng.choice([0, 1, 1, 2])
        kind = rng.choice(["one", "one", "two", "real", "make"])
        if kind == "one":
            block = rng.choice(list(ONE))
            pin = "z" if block == "num.conj" else "x"
            v = value("c64", rank)
            p.line(block, [(pin, "c64" + "[]" * rank, jsonv("c64", v))], apply(ONE[block], [v]))
        elif kind == "two":
            block = rng.choice(list(TWO))
            a, b, f = TWO[block]
            k2 = rng.choice(["c64", "c64", "f64", "i32"])
            r2 = rank if rng.random() < 0.6 else 0
            x, y = value("c64", rank), value(k2, r2)
            if block == "num.logn":
                y = no_one(y)
            p.line(block, [(a, "c64" + "[]" * rank, jsonv("c64", x)), (b, k2 + "[]" * r2, jsonv(k2, y))],
                   apply(lambda s, t: f(complex(s), complex(t)), [x, y]))
        elif kind == "real":
            block = rng.choice(list(TO_REAL))
            v = value("c64", rank)
            p.line(block, [("z", "c64" + "[]" * rank, jsonv("c64", v))], apply(TO_REAL[block], [v]))
        else:
            block = rng.choice(["num.complex", "num.polar"])
            k1, k2 = rng.choice(["f64", "i32"]), rng.choice(["f64", "i32"])
            r2 = rank if rng.random() < 0.6 else 0
            x, y = value(k1, rank), value(k2, r2)
            pins = ("re", "im") if block == "num.complex" else ("r", "t")
            f = (lambda s, t: complex(s, t)) if block == "num.complex" else (lambda s, t: complex(s * math.cos(t), s * math.sin(t)))
            p.line(block, [(pins[0], k1 + "[]" * rank, x), (pins[1], k2 + "[]" * r2, y)], apply(f, [x, y]))
    d = p.run_with(tmp_path, lambda got, want: close(got, want, 1e-10))
    strict(d)
