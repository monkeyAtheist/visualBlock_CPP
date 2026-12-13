"""Comparaisons et booléens sur des tableaux (0.16). « Égal ? », « Supérieur ? » et les autres comparent
deux tableaux en entier, dans l'ordre du dictionnaire, comme std::vector en C++ (et le mode « comparer
des ensembles » de LabVIEW) ; « Égal élément par élément ? » les compare élément par élément et rend un
tableau de booléens. « Et », « Ou », « Ou exclusif » et « Non » s'appliquent aussi à des tableaux de
booléens ; « Tous vrais ? » et « Au moins un vrai ? » résument un tableau de booléens.

    python3 -m pytest tests/test_comparaisons.py
"""
import random

from test_arrays import strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_element_par_element import apply, parse_output, same
from test_structures import generated
from test_variables import const, rd, show, var

ORDER = {
    "cmp.eq": lambda a, b: a == b, "cmp.ne": lambda a, b: a != b, "cmp.lt": lambda a, b: a < b,
    "cmp.le": lambda a, b: a <= b, "cmp.gt": lambda a, b: a > b, "cmp.ge": lambda a, b: a >= b,
}


class Program:
    """Un VI fait de lignes « variables → bloc → Afficher », une par calcul, et ce que chacune doit afficher."""

    def __init__(self):
        self.nodes, self.wires, self.variables, self.expected = [], [], [], []
        self.w = 0

    def line(self, block, inputs, want, **props):
        """inputs : (broche, type, valeur) ; une ligne de plus, son résultat attendu."""
        k = len(self.expected)
        y = 40 * k
        bid = f"b{k}"
        self.nodes.append(node(bid, block, 200, y, **props))
        for pin, typ, value in inputs:
            vid = f"v{k}_{pin}"
            self.variables.append(var(vid, f"x{k}_{pin}", typ, "local", value))
            self.nodes.append(rd(f"r{k}_{pin}", vid, 20, y))
            self.w += 1
            self.wires.append(wire(self.w, (f"r{k}_{pin}", "out"), (bid, pin)))
        self.nodes.append(show(f"s{k}", 400, y))
        self.w += 1
        self.wires.append(wire(self.w, (bid, "out"), (f"s{k}", "x")))
        self.expected.append(want)

    def run(self, tmp_path):
        d = make_project(str(tmp_path / "p"), {"Main": (self.nodes, self.wires, self.variables)})
        code, out = cli("run", d)
        assert code == 0, out[-3000:]
        lines = program_output(out)
        assert len(lines) == len(self.expected)
        for k, (line, want) in enumerate(zip(lines, self.expected)):
            assert same(parse_output(line), want), (k, line, want)
        return d


def test_deux_tableaux_compares_en_entier(tmp_path):
    """Les six comparaisons sur deux tableaux : élément par élément jusqu'au premier qui diffère, et un
    tableau qui commence comme l'autre en est plus petit. Entiers et flottants, chaînes, booléens,
    matrices, tableaux vides."""
    cases = [
        ("f64[]", [1, 2, 3], "f64[]", [1, 2.5]),
        ("i32[]", [1, 2, 3], "f64[]", [1, 2, 3]),
        ("i32[]", [], "i32[]", []),
        ("i32[]", [], "i32[]", [0]),
        ("string[]", ["abc", "b"], "string[]", ["abc", "ab"]),
        ("string[]", ["a"], "string[]", ["a", ""]),
        ("string[]", ["été"], "string[]", ["ez"]),
        ("bool[]", [True, False], "bool[]", [True]),
        ("bool[]", [False], "bool[]", [True]),
        ("f64[][]", [[1, 2], [3, 4]], "f64[][]", [[1, 2], [3, 5]]),
        ("i32[][]", [[1]], "i32[][]", [[1], []]),
    ]
    p = Program()
    for left_t, left, right_t, right in cases:
        for block, f in ORDER.items():
            p.line(block, [("x", left_t, left), ("y", right_t, right)], f(left, right))
    d = p.run(tmp_path)
    # L'opérateur du C++ sur std::vector, sans rien de plus.
    assert "const bool gt_b4 = x4_x > x4_y;" in generated(d)
    strict(d)


def test_egal_element_par_element(tmp_path):
    """Deux tableaux, un tableau et une valeur, deux matrices aux rangées inégales : un tableau de
    booléens, de la forme des tableaux et de la taille du plus court. Deux valeurs simples : un booléen."""
    p = Program()
    p.line("cmp.eq_each", [("x", "f64[]", [1, 2, 3.5]), ("y", "i32[]", [1, 5, 3, 9])], [True, False, False])
    p.line("cmp.eq_each", [("x", "string[]", ["ok", "ko", "ok"]), ("y", "string", "ok")], [True, False, True])
    p.line("cmp.eq_each", [("x", "bool", True), ("y", "bool[]", [True, False])], [True, False])
    p.line("cmp.eq_each", [("x", "f64[][]", [[1, 2], [3]]), ("y", "i32[][]", [[1, 0, 7], [3, 4], [5]])], [[True, False], [True]])
    p.line("cmp.eq_each", [("x", "i32[]", []), ("y", "i32[]", [1, 2])], [])
    p.line("cmp.eq_each", [("x", "f64", 2), ("y", "i32", 2)], True)
    p.line("cmp.eq_each", [("x", "string[][]", [["a", "b"]]), ("y", "string[][]", [["a", "c"]])], [[True, False]])
    d = p.run(tmp_path)
    cpp = generated(d)
    assert ("const std::vector<bool> eq_each_b1 = flrt::map_n([](const std::string& e0, const std::string& e1) -> bool "
            "{ return e0 == e1; }, x1_x, x1_y);") in cpp
    assert "const bool eq_each_b5 = x5_x == static_cast<double>(x5_y);" in cpp
    strict(d)


def test_booleens_sur_des_tableaux(tmp_path):
    """« Et » à trois entrées, « Ou » avec une valeur simple, « Ou exclusif », « Non » d'une matrice ;
    « Tous vrais ? » et « Au moins un vrai ? », vrai et faux pour un tableau vide."""
    p = Program()
    t, f = True, False
    p.line("bool.and", [("x", "bool[]", [t, t, f, t]), ("y", "bool[]", [t, f, f]), ("y2", "bool", t)], [t, f, f], repeat=2)
    p.line("bool.or", [("x", "bool[]", [f, t]), ("y", "bool", f)], [f, t])
    p.line("bool.xor", [("x", "bool[]", [f, t, t]), ("y", "bool[]", [t, t, f])], [t, f, t])
    p.line("bool.not", [("x", "bool[][]", [[t, f], [], [f]])], [[f, t], [], [t]])
    for a in ([], [t, t], [t, f], [f, f]):
        p.line("bool.all", [("a", "bool[]", a)], all(a))
        p.line("bool.any", [("a", "bool[]", a)], any(a))
    d = p.run(tmp_path)
    cpp = generated(d)
    assert "flrt::map_n([](bool e0, bool e1, bool e2) -> bool { return e0 && e1 && e2; }, x0_x, x0_y, x0_y2)" in cpp
    assert "const bool all_b4 = flrt::all_true(x4_a);" in cpp
    strict(d)


def test_ce_qui_reste_refuse(tmp_path):
    """Un tableau de chaînes et un nombre, deux tableaux de dimensions différentes, un tableau d'entiers
    sur « Non », un entier sur « Et », un tableau et un nombre sur « Supérieur ? », un tableau d'entiers
    sur « Tous vrais ? » : une erreur chacun, qui nomme ce qui a été câblé."""
    nodes = [
        node("sa", "const.string_array", 20, 20, value=["a"]), const("k", "f64", 1, 20, 80),
        node("e1", "cmp.eq_each", 200, 20), show("s1", 400, 20),
        node("a", "const.f64_array", 20, 140, value=[1]), node("M", "alg.matrix", 20, 200, value=[[1]]),
        node("Mt", "alg.to_array", 100, 200),   # une matrice est une classe depuis la 0.19 : son tableau
        node("e2", "cmp.eq_each", 200, 140), show("s2", 400, 140),
        node("ia", "const.i32_array", 20, 260, value=[1]), node("n1", "bool.not", 200, 260), show("s3", 400, 260),
        node("ba", "const.bool_array", 20, 320, value=[True]), const("j", "i32", 1, 20, 380), node("o1", "bool.and", 200, 320),
        show("s4", 400, 320), node("g1", "cmp.gt", 200, 440), show("s5", 400, 440),
        node("al", "bool.all", 200, 500), show("s6", 400, 500),
    ]
    wires = [
        wire(1, ("sa", "out"), ("e1", "x")), wire(2, ("k", "out"), ("e1", "y")), wire(3, ("e1", "out"), ("s1", "x")),
        wire(4, ("a", "out"), ("e2", "x")), wire(5, ("Mt", "out"), ("e2", "y")), wire(6, ("e2", "out"), ("s2", "x")),
        wire(17, ("M", "out"), ("Mt", "m")),
        wire(7, ("ia", "out"), ("n1", "x")), wire(8, ("n1", "out"), ("s3", "x")),
        wire(9, ("ba", "out"), ("o1", "x")), wire(10, ("j", "out"), ("o1", "y")), wire(11, ("o1", "out"), ("s4", "x")),
        wire(12, ("a", "out"), ("g1", "x")), wire(13, ("k", "out"), ("g1", "y")), wire(14, ("g1", "out"), ("s5", "x")),
        wire(15, ("ia", "out"), ("al", "a")), wire(16, ("al", "out"), ("s6", "x")),
    ]
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1
    for message in (
        "Types incompatibles : les entrées de ce bloc doivent être de même nature (tableau de chaînes et flottant (DBL) reçus).",
        "Les tableaux câblés sur « Égal élément par élément ? » doivent avoir le même nombre de dimensions (1 et 2 reçus).",
        "Types incompatibles sur l'entrée « x » de « Non » : attendu booléen, reçu tableau d'entiers (I32).",
        "Types incompatibles sur l'entrée « y » de « Et » : attendu booléen, reçu entier (I32).",
        "Types incompatibles : les entrées de ce bloc doivent être de même nature (tableau de flottants (DBL) et flottant (DBL) reçus).",
        "Types incompatibles sur l'entrée « tableau » de « Tous vrais ? » : attendu tableau de booléens, reçu tableau d'entiers (I32).",
    ):
        assert message in out, message
    assert out.count("erreur [") == 6, out


# --- Tirage au hasard, comparé à Python --------------------------------------------------------

def test_tirages_au_hasard(tmp_path):
    """300 calculs tirés au hasard : comparaisons de tableaux entiers, égalité élément par élément,
    blocs booléens et résumés, sur des nombres (entiers et flottants mêlés), des chaînes et des booléens
    pris dans peu de valeurs, pour que les égalités soient fréquentes ; tableaux d'une ou deux
    dimensions, vides compris. Chaque résultat est comparé au même calcul fait en Python."""
    rng = random.Random(160)
    kinds = {
        "i32": lambda: rng.randint(-2, 2),
        "f64": lambda: rng.choice([-1.5, 0.0, 1.0, 2.0, 2.5]),
        "string": lambda: rng.choice(["", "a", "ab", "b", "é"]),
        "bool": lambda: rng.random() < 0.5,
    }

    def array(kind, rank):
        if rank == 1:
            return [kinds[kind]() for _ in range(rng.randint(0, 4))]
        return [[kinds[kind]() for _ in range(rng.randint(0, 3))] for _ in range(rng.randint(0, 3))]

    def value(kind, rank):
        return kinds[kind]() if rank == 0 else array(kind, rank)

    def family(kind):
        """Une seconde entrée de même nature : un nombre s'accorde avec un entier ou un flottant."""
        return rng.choice(["i32", "f64"]) if kind in ("i32", "f64") else kind

    p = Program()
    for _ in range(300):
        what = rng.choice(["order", "order", "each", "each", "and", "or", "xor", "not", "all", "any"])
        rank = rng.choice([1, 1, 2])
        if what == "order":
            block = rng.choice(list(ORDER))
            k1 = rng.choice(list(kinds))
            k2 = family(k1)
            x, y = array(k1, rank), array(k2, rank)
            p.line(block, [("x", f"{k1}{'[]' * rank}", x), ("y", f"{k2}{'[]' * rank}", y)], ORDER[block](x, y))
        elif what == "each":
            k1 = rng.choice(list(kinds))
            k2 = family(k1)
            r1, r2 = (rank, rank) if rng.random() < 0.6 else rng.choice([(rank, 0), (0, rank)])
            x, y = value(k1, r1), value(k2, r2)
            p.line("cmp.eq_each", [("x", k1 + "[]" * r1, x), ("y", k2 + "[]" * r2, y)], apply(lambda a, b: a == b, [x, y]))
        elif what in ("and", "or", "xor"):
            count = 3 if what != "xor" and rng.random() < 0.4 else 2
            pins = ["x", "y", "y2"][:count]
            ranks = [rank] + [rank if rng.random() < 0.6 else 0 for _ in pins[1:]]
            vals = [value("bool", r) for r in ranks]
            f = {"and": lambda *a: all(a), "or": lambda *a: any(a), "xor": lambda a, b: a != b}[what]
            props = {"repeat": 2} if count == 3 else {}
            p.line(f"bool.{what}", [(pin, "bool" + "[]" * r, v) for pin, r, v in zip(pins, ranks, vals)], apply(f, vals), **props)
        elif what == "not":
            x = array("bool", rank)
            p.line("bool.not", [("x", "bool" + "[]" * rank, x)], apply(lambda a: not a, [x]))
        else:
            a = array("bool", 1)
            p.line(f"bool.{what}", [("a", "bool[]", a)], all(a) if what == "all" else any(a))
    d = p.run(tmp_path)
    strict(d)
