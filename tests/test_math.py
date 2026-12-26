"""Fonctions mathématiques ajoutées en 0.9 : trigonométrie inverse, fonctions hyperboliques, racines,
logarithmes, signe, limites, conversions d'angles, constante e, « pas un nombre ».

Chaque bloc est exécuté dans un programme généré et comparé à la bibliothèque mathématique de Python.

    python3 -m pytest tests/test_math.py
"""
import json
import math
import os

from harness import ROOT
from test_arrays import strict
from test_core import node, program_output, run_project, wire
from test_structures import generated
from test_variables import const, show


def table(rows):
    """Un programme qui applique chaque bloc à ses constantes et affiche le résultat.
    rows : [(bloc, [valeurs], type des constantes)]. Renvoie (nœuds, fils)."""
    nodes, wires = [], []
    k = 0
    for row, (block, values, typ) in enumerate(rows):
        k += 10
        y = 20 + 60 * row
        pins = BLOCKS[block]["inputs"]
        for j, value in enumerate(values):
            nodes.append(const(f"n{k + j + 1}", typ, value, 20, y + 20 * j))
            wires.append(wire(k + j + 1, (f"n{k + j + 1}", "out"), (f"n{k}", pins[j]["id"])))
        nodes.append(node(f"n{k}", block, 160, y))
        for j, out in enumerate(BLOCKS[block]["outputs"]):
            nodes.append(show(f"n{k + 6 + j}", 300, y + 20 * j))
            wires.append(wire(k + 6 + j, (f"n{k}", out["id"]), (f"n{k + 6 + j}", "x")))
    return nodes, wires


with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as f:
    BLOCKS = {b["id"]: b for b in json.load(f)["blocks"]}


def values_of(out):
    return [float(line) for line in program_output(out)]


def test_fonctions_d_une_variable(tmp_path):
    cases = [
        ("num.asin", 0.5, math.asin), ("num.acos", 0.5, math.acos), ("num.atan", 0.5, math.atan),
        ("num.sinh", 0.5, math.sinh), ("num.cosh", 0.5, math.cosh), ("num.tanh", 0.5, math.tanh),
        ("num.asinh", 0.5, math.asinh), ("num.acosh", 1.5, math.acosh), ("num.atanh", 0.5, math.atanh),
        ("num.cbrt", -27.0, lambda x: -3.0), ("num.log2", 10.0, math.log2), ("num.inv", 8.0, lambda x: 0.125),
        ("num.deg2rad", 180.0, math.radians), ("num.rad2deg", math.pi / 2, math.degrees),
        ("num.square", 1.5, lambda x: 2.25), ("num.sign", -3.5, lambda x: -1.0),
    ]
    nodes, wires = table([(block, [x], "f64") for block, x, _ in cases])
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    got = values_of(out)
    assert len(got) == len(cases), out
    for (block, x, ref), value in zip(cases, got):
        assert math.isclose(value, ref(x), rel_tol=1e-12, abs_tol=1e-15), (block, x, value, ref(x))
    strict(d)
    cpp = generated(d)
    assert "const double asin_n10 = std::asin(0.5);" in cpp and "const double sign_n160 = flrt::sign<double>((-3.5));" in cpp


def test_fonctions_de_deux_et_trois_variables(tmp_path):
    cases = [
        ("num.hypot", [3.0, 4.0], [5.0]), ("num.logn", [8.0, 2.0], [3.0]), ("num.logn", [1000.0, 10.0], [3.0]),
        ("num.root", [32.0, 5.0], [2.0]), ("num.root", [-8.0, 3.0], [-2.0]), ("num.root", [2.0, 2.0], [math.sqrt(2)]),
        ("num.clamp", [7.5, 0.0, 5.0], [5.0]), ("num.clamp", [-2.0, 0.0, 5.0], [0.0]), ("num.clamp", [3.0, 0.0, 5.0], [3.0]),
        ("num.clamp", [9.0, 5.0, 0.0], [5.0]),      # limites données à l'envers
    ]
    nodes, wires = table([(block, values, "f64") for block, values, _ in cases])
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    got = values_of(out)
    expected = [v for _, _, outs in cases for v in outs]
    assert len(got) == len(expected), out
    for value, ref, (block, values, _) in zip(got, expected, cases):
        assert math.isclose(value, ref, rel_tol=1e-12), (block, values, value, ref)
    strict(d)

    # Les entrées « base » et « n » ont une valeur d'origine : base 10, racine carrée.
    nodes = [const("n1", "f64", 100.0, 20, 20), node("n2", "num.logn", 160, 20), show("n3", 300, 20),
             const("n4", "f64", 49.0, 20, 100), node("n5", "num.root", 160, 100), show("n6", 300, 100)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x")),
             wire(3, ("n4", "out"), ("n5", "x")), wire(4, ("n5", "out"), ("n6", "x"))]
    code, out, d = run_project(tmp_path / "defauts", {"Main": (nodes, wires)})
    assert code == 0 and values_of(out) == [2.0, 7.0], out


def test_entiers_et_constante_e(tmp_path):
    """Signe, Carré et Limiter gardent le type de ce qu'ils reçoivent : un entier reste un entier."""
    nodes, wires = table([("num.sign", [-7], "i32"), ("num.sign", [0], "i32"), ("num.square", [12], "i32"), ("num.clamp", [42, 0, 10], "i32")])
    nodes += [node("n90", "const.e", 20, 400), node("n91", "num.ln", 160, 400), show("n92", 300, 400), show("n93", 300, 440)]
    wires += [wire(90, ("n90", "out"), ("n91", "x")), wire(91, ("n91", "out"), ("n92", "x")), wire(92, ("n90", "out"), ("n93", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["-1", "0", "144", "10", "1", "2.71828182845905"], out
    cpp = generated(d)
    assert "const int32_t sign_n10 = flrt::sign<int32_t>((-7));" in cpp and "flrt::clamped<int32_t>(42, 0, 10)" in cpp
    strict(d)


def test_pas_un_nombre_et_nombre_fini(tmp_path):
    """Hors de leur domaine, ces fonctions ne lèvent pas d'erreur : elles rendent « pas un nombre », qui se teste."""
    nodes = [const("n1", "f64", 2.0, 20, 20), node("n2", "num.asin", 140, 20), node("n3", "cmp.isnan", 260, 20), show("n4", 380, 20),
             node("n5", "cmp.isfinite", 260, 60), show("n6", 380, 60),
             const("n7", "f64", 0.0, 20, 140), node("n8", "num.inv", 140, 140), node("n9", "cmp.isnan", 260, 140), show("n10", 380, 140),
             node("n11", "cmp.isfinite", 260, 180), show("n12", 380, 180),
             const("n13", "f64", -8.0, 20, 260), const("n14", "f64", 2.0, 20, 300), node("n15", "num.root", 140, 260),
             node("n16", "cmp.isnan", 260, 260), show("n17", 380, 260),
             node("n18", "cmp.isfinite", 260, 340), show("n19", 380, 340)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n3", "out"), ("n4", "x")),
             wire(4, ("n2", "out"), ("n5", "x")), wire(5, ("n5", "out"), ("n6", "x")),
             wire(6, ("n7", "out"), ("n8", "x")), wire(7, ("n8", "out"), ("n9", "x")), wire(8, ("n9", "out"), ("n10", "x")),
             wire(9, ("n8", "out"), ("n11", "x")), wire(10, ("n11", "out"), ("n12", "x")),
             wire(11, ("n13", "out"), ("n15", "x")), wire(12, ("n14", "out"), ("n15", "n")), wire(13, ("n15", "out"), ("n16", "x")),
             wire(14, ("n16", "out"), ("n17", "x")), wire(15, ("n1", "out"), ("n18", "x")), wire(16, ("n18", "out"), ("n19", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    # asin(2) : pas un nombre, pas fini ; 1/0 : infini, donc un nombre, mais pas fini ; racine carrée de -8 : pas un nombre ; 2 : fini.
    assert code == 0 and program_output(out) == ["true", "false", "false", "false", "true", "true"], out
    strict(d)


def test_chaque_bloc_numerique_a_son_groupe():
    """La palette et le menu de pose rangent la famille Numérique en sous-groupes : aucun bloc n'en est privé."""
    numeric = [b for b in BLOCKS.values() if b["category"] == "Numérique"]
    assert len(numeric) == 60   # 45, les sept blocs des complexes (0.17), et les huit conversions vers les nombres de la 0.39
    assert all(b.get("group") for b in numeric), [b["id"] for b in numeric if not b.get("group")]
    groups = []
    for b in numeric:
        if b["group"] not in groups:
            groups.append(b["group"])
    assert groups == ["Opérations", "Puissances et logarithmes", "Trigonométrie", "Hyperboliques", "Arrondis et conversions", "Complexes"]
    # Les noms usuels en C et en mathématiques mènent au bloc.
    for block, word in (("num.asin", "arcsin"), ("num.acos", "arccos"), ("num.sinh", "sh"), ("num.atanh", "argth"), ("num.logn", "base")):
        assert word in BLOCKS[block]["keywords"].split()
