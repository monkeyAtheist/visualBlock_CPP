"""Les blocs de chaînes de la 0.24 : Répéter, Compléter, Insérer, Retirer, Inverser la chaîne, Rechercher
depuis la fin, Compter, Égales sans la casse ?, Est un nombre ?, et les espaces au début ou à la fin. Les
positions et les longueurs se comptent en caractères, comme pour les autres blocs de chaînes.

    python3 -m pytest tests/test_chaines_completees.py
"""
from test_arrays import strict
from test_core import node, program_output, run_project, wire
from test_structures import generated
from test_variables import const, show

CASES = [   # bloc, entrées (broche, type, valeur), attendu tel qu'affiché
    ("str.repeat", [("s", "string", "-="), ("n", "i32", 3)], "-=-=-="),
    ("str.repeat", [("s", "string", "x"), ("n", "i32", 0)], ""),
    ("str.pad", [("s", "string", "42"), ("width", "i32", 6), ("fill", "string", "0"), ("left", "bool", True)], "000042"),
    ("str.pad", [("s", "string", "été"), ("width", "i32", 5), ("fill", "string", "·"), ("left", "bool", False)], "été··"),
    ("str.pad", [("s", "string", "trop long"), ("width", "i32", 3), ("fill", "string", ""), ("left", "bool", False)], "trop long"),
    ("str.insert", [("s", "string", "Bnc"), ("pos", "i32", 1), ("what", "string", "a")], "Banc"),
    ("str.insert", [("s", "string", "fin"), ("pos", "i32", 99), ("what", "string", "!")], "fin!"),
    ("str.remove", [("s", "string", "Ébauche"), ("start", "i32", 0), ("count", "i32", 2)], "auche"),
    ("str.remove", [("s", "string", "voie 12"), ("start", "i32", 4), ("count", "i32", -1)], "voie"),
    ("str.reverse", [("s", "string", "àbc")], "cbà"),
    ("str.rfind", [("s", "string", "a/é/c"), ("what", "string", "/")], "3"),
    ("str.rfind", [("s", "string", "abc"), ("what", "string", "z")], "-1"),
    ("str.count", [("s", "string", "aaaa"), ("what", "string", "aa")], "2"),
    ("str.count", [("s", "string", "abc"), ("what", "string", "")], "0"),
    ("str.equal_nocase", [("a", "string", "Banc Été"), ("b", "string", "BANC ÉTÉ")], "true"),
    ("str.equal_nocase", [("a", "string", "a"), ("b", "string", "b")], "false"),
    ("str.is_num", [("s", "string", " -3.5e2 ")], "true"),
    ("str.is_num", [("s", "string", "12 V")], "false"),
    ("str.is_num", [("s", "string", "")], "false"),
    ("str.trim_start", [("s", "string", "  a b  ")], "a b  "),
    ("str.trim_end", [("s", "string", "  a b  ")], "  a b"),
]


def test_les_nouveaux_blocs_de_chaines(tmp_path):
    nodes, wires, w = [], [], 0
    for k, (block, inputs, _) in enumerate(CASES):
        y = 60 * k
        nodes += [node(f"b{k}", block, 240, y), show(f"s{k}", 480, y)]
        for j, (pin, typ, value) in enumerate(inputs):
            nodes.append(const(f"c{k}_{j}", typ, value, 20, y + 10 * j))
            w += 1
            wires.append(wire(w, (f"c{k}_{j}", "out"), (f"b{k}", pin)))
        w += 1
        wires.append(wire(w, (f"b{k}", "out"), (f"s{k}", "x")))
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out[-3000:]
    assert program_output(out) == [c[2] for c in CASES]
    cpp = generated(d)
    assert 'const std::string pad_b2 = flrt::padded(std::string("42"), 6, std::string("0"), true);' in cpp
    assert "const bool equal_nocase_b14 = flrt::to_lower(std::string(\"Banc Été\")) == flrt::to_lower(std::string(\"BANC ÉTÉ\"));" in cpp
    strict(d)
