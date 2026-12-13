"""Blocs numériques appliqués à des tableaux, élément par élément (0.15) : « Additionner » un tableau et
un nombre, deux tableaux, deux matrices ; « Sinus » d'un tableau. Le résultat a la forme des tableaux, et
la taille du plus court, comme dans LabVIEW. Les blocs qui le permettent portent « map » dans leur
définition ; un bloc du projet peut le porter aussi.

    python3 -m pytest tests/test_element_par_element.py
"""
import json
import math
import os
import random
import re

from test_arrays import strict
from test_core import check, make_project, node, program_output, run_project, wire, cli
from test_structures import generated
from test_variables import const, rd, show, var


def test_operations_sur_des_tableaux(tmp_path):
    """Un tableau et un tableau d'entiers, un tableau et un nombre, une matrice aux rangées de longueurs
    différentes, des blocs à la suite ; le code généré applique l'expression du bloc à chaque élément."""
    nodes = [
        node("c1", "const.f64_array", 20, 20, value=[1, 2, 3, 4]), node("c2", "const.i32_array", 20, 80, value=[10, 20, 30]),
        node("a1", "num.add", 200, 20), show("s1", 400, 20),
        const("k", "f64", 0.5, 20, 140), node("a2", "num.mul", 200, 140), show("s2", 400, 140),
        node("a3", "num.sin", 200, 220), show("s3", 400, 220),
        rd("r1", "v1", 20, 300), node("a4", "num.add", 200, 300, repeat=3), show("s4", 400, 300),
        node("a5", "num.to_i32", 200, 380), show("s5", 400, 380),
        node("a6", "cmp.isnan", 200, 440), show("s6", 400, 440),
        node("a7", "num.add", 200, 500), show("s7", 400, 500),
    ]
    wires = [
        wire(1, ("c1", "out"), ("a1", "x")), wire(2, ("c2", "out"), ("a1", "y")), wire(3, ("a1", "out"), ("s1", "x")),
        wire(4, ("c1", "out"), ("a2", "x")), wire(5, ("k", "out"), ("a2", "y")), wire(6, ("a2", "out"), ("s2", "x")),
        wire(7, ("c2", "out"), ("a3", "x")), wire(8, ("a3", "out"), ("s3", "x")),
        wire(9, ("r1", "out"), ("a4", "x")), wire(10, ("k", "out"), ("a4", "y")), wire(11, ("r1", "out"), ("a4", "y2")),
        wire(12, ("r1", "out"), ("a4", "y3")), wire(13, ("a4", "out"), ("s4", "x")),
        wire(14, ("a2", "out"), ("a5", "x")), wire(15, ("a5", "out"), ("s5", "x")),
        wire(16, ("a3", "out"), ("a6", "x")), wire(17, ("a6", "out"), ("s6", "x")),
        wire(18, ("c2", "out"), ("a7", "x")), wire(19, ("c2", "out"), ("a7", "y")), wire(20, ("a7", "out"), ("s7", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, [var("v1", "matrice", "f64[][]", "local", [[1, 2], [3, 4, 5]])])})
    assert code == 0, out
    assert program_output(out) == [
        "[11, 22, 33]", "[0.5, 1, 1.5, 2]", "[-0.54402111088937, 0.912945250727628, -0.988031624092862]",
        "[[3.5, 6.5], [9.5, 12.5, 15.5]]", "[0, 1, 2, 2]", "[false, false, false]", "[20, 40, 60]",
    ]
    cpp = generated(d)
    assert ("const std::vector<double> add_a1 = flrt::map_n([](double e0, double e1) -> double { return e0 + e1; }, "
            "f64_array_c1, flrt::converted<std::vector<double>>(i32_array_c2));") in cpp
    assert "const std::vector<double> mul_a2 = flrt::map_n([](double e0, double e1) -> double { return e0 * e1; }, f64_array_c1, 0.5);" in cpp
    assert ("const std::vector<std::vector<double>> add_a4 = flrt::map_n([](double e0, double e1, double e2, double e3) -> double "
            "{ return e0 + e1 + e2 + e3; }, matrice, 0.5, matrice, matrice);") in cpp
    assert "const std::vector<int32_t> to_i32_a5 = flrt::map_n([](double e0) -> int32_t { return flrt::to_i32(e0); }, mul_a2);" in cpp
    assert "const std::vector<bool> isnan_a6 = flrt::map_n([](double e0) -> bool { return std::isnan(e0); }, sin_a3);" in cpp
    assert "const std::vector<int32_t> add_a7 = flrt::map_n([](int32_t e0, int32_t e1) -> int32_t { return e0 + e1; }, i32_array_c2, i32_array_c2);" in cpp
    strict(d)


def test_ce_qui_reste_refuse(tmp_path):
    """Des tableaux de dimensions différentes sur un même bloc ; un tableau de chaînes ou de booléens ; un
    bloc qui n'est pas « map » : erreurs de type, signalées une fois."""
    nodes = [
        node("c1", "const.f64_array", 20, 20, value=[1]), rd("r1", "v1", 20, 80), node("a1", "num.add", 200, 20), show("s1", 400, 20),
        node("c2", "const.string_array", 20, 160, value=["a"]), node("a2", "num.neg", 200, 160), show("s2", 400, 160),
        node("c3", "const.bool_array", 20, 220, value=[True]), node("a3", "num.abs", 200, 220), show("s3", 400, 220),
        node("a4", "num.quotrem", 200, 280), show("s4", 400, 280), show("s5", 400, 320),
    ]
    wires = [
        wire(1, ("c1", "out"), ("a1", "x")), wire(2, ("r1", "out"), ("a1", "y")), wire(3, ("a1", "out"), ("s1", "x")),
        wire(4, ("c2", "out"), ("a2", "x")), wire(5, ("a2", "out"), ("s2", "x")),
        wire(6, ("c3", "out"), ("a3", "x")), wire(7, ("a3", "out"), ("s3", "x")),
        wire(8, ("c1", "out"), ("a4", "x")), wire(9, ("c1", "out"), ("a4", "y")), wire(10, ("a4", "q"), ("s4", "x")), wire(11, ("a4", "r"), ("s5", "x")),
    ]
    code, out = check(tmp_path, {"Main": (nodes, wires, [var("v1", "m", "f64[][]", "local", [[1]])])})
    assert code == 1
    for message in (
        "Les tableaux câblés sur « Additionner » doivent avoir le même nombre de dimensions (1 et 2 reçus).",
        "Types incompatibles sur l'entrée « x » de « Opposé » : attendu numérique, reçu tableau de chaînes.",
        "Types incompatibles sur l'entrée « x » de « Valeur absolue » : attendu numérique, reçu tableau de booléens.",
        "Types incompatibles sur l'entrée « x » de « Quotient et reste » : attendu numérique, reçu tableau de flottants (DBL).",
    ):
        assert message in out, message
    assert out.count("erreur [") == 5, out   # Quotient et reste : ses deux entrées


def test_un_bloc_du_projet(tmp_path):
    """Un bloc du projet qui porte « map » s'applique aux tableaux, de nombres ou de chaînes ; une entrée
    déclarée tableau, d'un type précis, y passe entière (0.26) ; « map » mal employé écarte le bloc, avec la
    raison."""
    lib = {"format": 1, "library": "banc", "blocks": [
        {"id": "banc.gain", "name": "Gain", "category": "Banc", "map": True,
         "inputs": [{"id": "x", "name": "x", "type": "f64"}, {"id": "g", "name": "gain", "type": "f64", "default": 2}],
         "outputs": [{"id": "out", "name": "g·x", "type": "f64"}], "expr": "$g * $x"},
        {"id": "banc.deux", "name": "Deux", "category": "Banc", "map": True, "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "2", "type": "f64"}], "expr": "2.0"},
        {"id": "banc.code", "name": "Code", "map": True, "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "code": ["$out = $x;"]},
        {"id": "banc.tab", "name": "Tableau", "map": True, "inputs": [{"id": "x", "name": "x", "type": "f64[]"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$x[0]"},
        {"id": "banc.table", "name": "Table", "map": True,
         "inputs": [{"id": "t", "name": "table", "type": "f64[]"}, {"id": "k", "name": "k", "type": "i32"}],
         "outputs": [{"id": "out", "name": "t[k]", "type": "f64"}], "expr": "$t[static_cast<std::size_t>($k)]"},
        {"id": "banc.gen", "name": "Générique", "map": True,
         "inputs": [{"id": "t", "name": "t", "type": "num[]"}, {"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$x"},
        {"id": "banc.texte", "name": "Texte", "map": True, "inputs": [{"id": "x", "name": "x", "type": "string"}],
         "outputs": [{"id": "out", "name": "o", "type": "string"}], "expr": "$x + \"!\""},
        {"id": "banc.oui", "name": "Oui", "map": "oui", "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$x"},
        {"id": "banc.rien", "name": "Rien", "map": True, "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "1.0"},
    ]}
    nodes = [node("c1", "const.f64_array", 20, 20, value=[1, 2.5]), node("g1", "banc.gain", 200, 20), show("s1", 400, 20),
             node("d1", "banc.deux", 200, 80), show("s2", 400, 80),
             node("c2", "const.string_array", 20, 140, value=["a", "b"]), node("t1", "banc.texte", 200, 140), show("s3", 400, 140),
             node("c3", "const.i32_array", 20, 200, value=[1, 0, 1]), node("k1", "banc.table", 200, 200), show("s4", 400, 200)]
    wires = [wire(1, ("c1", "out"), ("g1", "x")), wire(2, ("g1", "out"), ("s1", "x")), wire(3, ("c1", "out"), ("d1", "x")),
             wire(4, ("d1", "out"), ("s2", "x")), wire(5, ("c2", "out"), ("t1", "x")), wire(6, ("t1", "out"), ("s3", "x")),
             wire(7, ("c1", "out"), ("k1", "t")), wire(8, ("c3", "out"), ("k1", "k")), wire(9, ("k1", "out"), ("s4", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)}, blocs={"banc.blocks.json": lib})
    assert code == 0, out
    # Une chaîne aussi, depuis la 0.16.
    # La table passe entière, et chaque indice y est lu (0.26).
    assert program_output(out) == ["[2, 5]", "[2, 2]", '["a!", "b!"]', "[2.5, 1, 2.5]"]
    # Une entrée que l'expression ne cite pas compte pour la taille du résultat ; son paramètre est marqué.
    assert "flrt::map_n([]([[maybe_unused]] double e0) -> double { return 2.0; }, f64_array_c1)" in generated(d)
    strict(d)
    for message in (
        "bloc « banc.code » ignoré — « map » demande « expr » et une seule sortie, qui ne se répète pas, sans « fold » ni « inline »",
        "bloc « banc.tab » ignoré — « map » demande au moins une entrée qui soit une valeur simple",
        "bloc « banc.gen » ignoré — « map » : l'entrée tableau « t » doit avoir un type précis, et ne pas se répéter",
        "bloc « banc.oui » ignoré — « map » vaut true ou false",
        "bloc « banc.rien » ignoré — « map » demande au moins une entrée",
    ):
        assert message in out, message


# --- Tirages au hasard, comparés à un calcul en Python -----------------------------------------

def to_i32(x):
    if isinstance(x, int):
        return x
    if math.isnan(x):
        return 0
    if x >= 2147483647:
        return 2147483647
    if x <= -2147483648:
        return -2147483648
    return int(round(x))


def div(x, y):
    if y == 0:
        return math.nan if x == 0 or math.isnan(x) else math.copysign(math.inf, x)
    return x / y


def pw(x, y):
    if x == 0 and y < 0:
        return math.inf   # pôle : le C rend l'infini, Python lève une erreur
    try:
        return math.pow(x, y)
    except ValueError:
        return math.nan
    except OverflowError:
        return math.inf


def clamp(x, lo, hi):
    if hi < lo:
        lo, hi = hi, lo
    return lo if x < lo else (hi if hi < x else x)


# bloc : (entrées, générique num ?, fonction sur des valeurs déjà converties, type rendu pour i32)
OPS = {
    "num.add": (["x", "y", "y2"], True, lambda *a: sum(a)),
    "num.sub": (["x", "y"], True, lambda x, y: x - y),
    "num.mul": (["x", "y"], True, lambda x, y: x * y),
    "num.neg": (["x"], True, lambda x: -x),
    "num.abs": (["x"], True, lambda x: abs(x)),
    "num.square": (["x"], True, lambda x: x * x),
    "num.inc": (["x"], True, lambda x: x + 1),
    "num.clamp": (["x", "lo", "hi"], True, clamp),
    "num.div": (["x", "y"], False, div),
    "num.sqrt": (["x"], False, lambda x: math.sqrt(x) if x >= 0 else math.nan),
    "num.hypot": (["x", "y"], False, math.hypot),
    "num.pow": (["x", "y"], False, pw),
    "num.sin": (["x"], False, math.sin),
    "num.atan2": (["y", "x"], False, math.atan2),
    "num.round": (["x"], False, lambda x: float(round(x))),
    "num.to_i32": (["x"], None, to_i32),
}


def apply(f, args):
    """f appliquée élément par élément : la taille du plus court, les valeurs simples pour chaque élément."""
    if any(isinstance(a, list) for a in args):
        n = min(len(a) for a in args if isinstance(a, list))
        return [apply(f, [a[k] if isinstance(a, list) else a for a in args]) for k in range(n)]
    return f(*args)


def parse_output(line):
    line = re.sub(r"(-?nan|-?inf)", r'"\1"', line)
    return json.loads(line)


def same(got, want):
    if isinstance(want, list):
        return isinstance(got, list) and len(got) == len(want) and all(same(g, w) for g, w in zip(got, want))
    if isinstance(want, bool):
        return got is want
    if isinstance(want, float) and math.isnan(want):
        return got in ("nan", "-nan")
    if isinstance(want, float) and math.isinf(want):
        return got == ("inf" if want > 0 else "-inf")
    if isinstance(got, str):
        return False
    return abs(got - want) <= 1e-13 * max(1.0, abs(want))


def test_tirages_au_hasard(tmp_path):
    """300 calculs tirés au hasard : seize blocs, des entrées simples ou en tableaux d'une ou deux
    dimensions, de tailles différentes (vides comprises), entières ou flottantes. Chaque résultat affiché
    est comparé au même calcul fait en Python."""
    rng = random.Random(150)

    def scalar(integer):
        return rng.randint(-20, 20) if integer else rng.choice([rng.uniform(-10, 10), float(rng.randint(-5, 5)), 0.5, -2.5])

    def value(integer, rank):
        if rank == 0:
            return scalar(integer)
        if rank == 1:
            return [scalar(integer) for _ in range(rng.randint(0, 4))]
        return [[scalar(integer) for _ in range(rng.randint(0, 4))] for _ in range(rng.randint(0, 3))]

    nodes, wires, variables, expected = [], [], [], []
    w = 0
    for k in range(300):
        op = rng.choice(list(OPS))
        pins, generic, f = OPS[op]
        rank = rng.choice([1, 1, 2])
        ins = []
        for i, pin in enumerate(pins):
            integer = rng.random() < 0.4
            r = rank if (i == 0 or rng.random() < 0.6) else 0
            ins.append((pin, integer, r, value(integer, r)))
        # Type des éléments : entiers si toutes les entrées le sont, pour un bloc générique.
        all_int = all(integer for _, integer, _, _ in ins)
        if generic is True and all_int:
            conv = int
        elif generic is None:
            conv = None   # to_i32 : l'entrée garde son type
        else:
            conv = float
        y = 40 * k
        block = f"b{k}"
        props = {"repeat": 2} if op == "num.add" else {}
        nodes.append(node(block, op, 200, y, **props))
        args = []
        for pin, integer, r, v in ins:
            vid = f"v{k}_{pin}"
            typ = ("i32" if integer else "f64") + "[]" * r
            variables.append(var(vid, f"{op.split('.')[1]}{k}_{pin}", typ, "local", v))
            nodes.append(rd(f"r{k}_{pin}", vid, 20, y))
            w += 1
            wires.append(wire(w, (f"r{k}_{pin}", "out"), (block, pin)))
            args.append(apply(conv, [v]) if conv else v)
        nodes.append(show(f"s{k}", 400, y))
        w += 1
        wires.append(wire(w, (block, "out"), (f"s{k}", "x")))
        expected.append(apply(f, args))

    root = tmp_path / "p"
    d = make_project(str(root), {"Main": (nodes, wires, variables)})
    code, out = cli("run", d)
    assert code == 0, out[-3000:]
    lines = program_output(out)
    assert len(lines) == len(expected)
    for k, (line, want) in enumerate(zip(lines, expected)):
        assert same(parse_output(line), want), (k, line, want)
    strict(d)
