"""Blocs à nombre d'entrées réglable : l'entrée répétable d'une définition de bloc, ses exemplaires sur un
nœud (propriété « repeat »), la liste « $*nom » dans les gabarits, le format 9.

    python3 -m pytest tests/test_repeat.py
"""
import json
import os

from test_arrays import strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def chain(block, values, typ, count=None, nid="n50", first="x", more="y"):
    """Un bloc dont chaque entrée reçoit une constante, et dont la sortie est affichée.
    Renvoie (nœuds, fils). count : nombre d'exemplaires de l'entrée répétable (rien : celui d'origine)."""
    nodes = [const(f"n{k + 1}", typ, v, 20, 20 + 40 * k) for k, v in enumerate(values)]
    props = {} if count is None else {"repeat": count}
    nodes += [node(nid, block, 200, 20, **props), show("n60", 340, 20)]
    pins = [first] + [more if k == 0 else f"{more}{k + 1}" for k in range(len(values) - 1)]
    wires = [wire(k + 1, (f"n{k + 1}", "out"), (nid, pin)) for k, pin in enumerate(pins)]
    wires.append(wire(90, (nid, "out"), ("n60", "x")))
    return nodes, wires


# --- résultats à l'exécution, forme du C++ ----------------------------------------------------------

def test_additionner_et_multiplier_plusieurs_entrees(tmp_path):
    nodes, wires = chain("num.add", [1.5, 2, 3, 4], "f64", count=3)
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["10.5"], out
    assert "const double add_n50 = 1.5 + 2.0 + 3.0 + 4.0;" in generated(d)
    strict(d)

    nodes, wires = chain("num.mul", [2, 3, 4], "i32", count=2)
    code, out, d = run_project(tmp_path / "m", {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["24"], out
    assert "const int32_t mul_n50 = 2 * 3 * 4;" in generated(d)
    strict(d)


def test_sans_la_propriete_le_bloc_garde_ses_deux_entrees(tmp_path):
    """Un VI d'avant la 0.8 ne dit rien du nombre d'entrées : le code généré est celui d'avant."""
    nodes, wires = chain("num.add", [1.5, 2], "f64")
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["3.5"], out
    assert "const double add_n50 = 1.5 + 2.0;" in generated(d)
    assert json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))["format"] < 9


def test_types_melanges_et_conversions(tmp_path):
    """Les exemplaires partagent le type générique du bloc : un entier parmi des flottants est converti."""
    nodes = [const("n1", "i32", 3, 20, 20), const("n2", "f64", 1.5, 20, 60), const("n3", "i32", 10, 20, 100),
             node("n4", "num.add", 200, 20, repeat=2), show("n5", 340, 20),
             node("n6", "num.minmax", 200, 140, repeat=2), show("n7", 340, 140), show("n8", 340, 180)]
    wires = [wire(1, ("n1", "out"), ("n4", "x")), wire(2, ("n2", "out"), ("n4", "y")), wire(3, ("n3", "out"), ("n4", "y2")),
             wire(4, ("n4", "out"), ("n5", "x")),
             wire(5, ("n1", "out"), ("n6", "x")), wire(6, ("n2", "out"), ("n6", "y")), wire(7, ("n3", "out"), ("n6", "y2")),
             wire(8, ("n6", "max"), ("n7", "x")), wire(9, ("n6", "min"), ("n8", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["14.5", "10", "1.5"], out
    cpp = generated(d)
    assert "const double add_n4 = static_cast<double>(3) + 1.5 + static_cast<double>(10);" in cpp
    assert "minmax_n6_max = std::max<double>({static_cast<double>(3), 1.5, static_cast<double>(10)});" in cpp
    strict(d)


def test_et_ou_sur_plusieurs_booleens(tmp_path):
    for block, values, expected in (("bool.and", [True, True, True], "true"), ("bool.and", [True, False, True], "false"),
                                    ("bool.or", [False, False, True], "true"), ("bool.or", [False, False, False], "false")):
        nodes, wires = chain(block, values, "bool", count=2)
        code, out, d = run_project(tmp_path / (block + str(values)), {"Main": (nodes, wires)})
        assert code == 0 and program_output(out) == [expected], (block, values, out)
    assert "const bool or_n50 = false || false || false;" in generated(d)
    strict(d)


def test_concatener_des_chaines_et_des_tableaux(tmp_path):
    nodes, wires = chain("str.concat", ["Banc ", "n° ", "7", " prêt"], "string", count=3, first="a", more="b")
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["Banc n° 7 prêt"], out
    assert 'std::string("Banc ") + std::string("n° ") + std::string("7") + std::string(" prêt")' in generated(d)
    strict(d)

    # Trois tableaux, dont un d'entiers parmi des flottants : converti, élément par élément.
    nodes = [node("n1", "const.f64_array", 20, 20, value=[1.5, 2.5]), node("n2", "const.i32_array", 20, 60, value=[7]),
             node("n3", "const.f64_array", 20, 100, value=[]), node("n4", "arr.concat", 220, 20, repeat=3), show("n5", 400, 20)]
    wires = [wire(1, ("n1", "out"), ("n4", "a")), wire(2, ("n2", "out"), ("n4", "b")), wire(3, ("n3", "out"), ("n4", "b2")),
             wire(4, ("n1", "out"), ("n4", "b3")), wire(5, ("n4", "out"), ("n5", "x"))]
    code, out, d = run_project(tmp_path / "t", {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["[1.5, 2.5, 7, 1.5, 2.5]"], out
    assert "flrt::joined(" in generated(d) and generated(d).count("flrt::converted<std::vector<double>>") == 1
    strict(d)


def test_construire_un_tableau(tmp_path):
    """Nouveau bloc : un tableau de ses entrées, deux à la pose."""
    nodes, wires = chain("arr.build", [4, 5], "i32", first="e", more="e")
    wires[1]["to"] = ["n50", "e2"]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["[4, 5]"], out
    assert "const std::vector<int32_t> build_n50 = std::vector<int32_t>{4, 5};" in generated(d)
    assert json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))["format"] < 9      # rien n'y est réglé

    # Une seule entrée ; quatre, de types mélangés ; et des tableaux, qui donnent un tableau de tableaux.
    nodes = [const("n1", "i32", 4, 20, 20), const("n2", "f64", 0.5, 20, 60), const("n3", "string", "a", 20, 100),
             node("n4", "arr.build", 200, 20, repeat=1), show("n5", 340, 20),
             node("n6", "arr.build", 200, 80, repeat=4), show("n7", 340, 80),
             node("n8", "arr.build", 200, 200, repeat=2), show("n9", 340, 200),
             node("n10", "arr.build", 480, 20, repeat=2), node("n11", "arr.size", 620, 20), show("n12", 740, 20)]
    wires = [wire(1, ("n3", "out"), ("n4", "e")), wire(2, ("n4", "out"), ("n5", "x")),
             wire(3, ("n1", "out"), ("n6", "e")), wire(4, ("n2", "out"), ("n6", "e2")), wire(5, ("n1", "out"), ("n6", "e3")), wire(6, ("n2", "out"), ("n6", "e4")),
             wire(7, ("n6", "out"), ("n7", "x")),
             wire(8, ("n6", "out"), ("n8", "e")), wire(9, ("n6", "out"), ("n8", "e2")), wire(10, ("n8", "out"), ("n9", "x")),
             wire(11, ("n4", "out"), ("n10", "e")), wire(12, ("n4", "out"), ("n10", "e2")), wire(13, ("n10", "out"), ("n11", "a")), wire(14, ("n11", "out"), ("n12", "x"))]
    code, out, d = run_project(tmp_path / "b", {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ['["a"]', "[4, 0.5, 4, 0.5]", "[[4, 0.5, 4, 0.5], [4, 0.5, 4, 0.5]]", "2"], out
    strict(d)


def test_dans_une_boucle_et_en_mode_debogage(tmp_path):
    """Un bloc à cinq entrées dans une boucle For, alimenté par i et par un registre à décalage."""
    loop = struct("n2", "for", 150, 40, 300, 180, tunnels=[("t1", "shift", 60)], frames=[([
        node("n3", "num.add", 120, 50, repeat=4),
        const("n4", "i32", 1, 30, 120),
    ], [
        wire(2, ("n2", "t1"), ("n3", "x")), wire(3, ("n2", "i"), ("n3", "y")), wire(4, ("n2", "i"), ("n3", "y2")),
        wire(5, ("n4", "out"), ("n3", "y3")), wire(6, ("n4", "out"), ("n3", "y4")), wire(7, ("n3", "out"), ("n2", "t1")),
    ])])
    nodes = [const("n1", "i32", 4, 40, 70), loop, show("n9", 520, 100)]
    wires = [wire(1, ("n1", "out"), ("n2", "n")), wire(8, ("n2", "t1"), ("n9", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    # tour i : total += 2 i + 2  →  2 + 4 + 6 + 8 = 20
    assert code == 0 and program_output(out) == ["20"], out
    strict(d)
    strict(d, "-DFL_DEBUG")


# --- diagnostics --------------------------------------------------------------------------------

def test_entrees_non_cablees_et_broches_disparues(tmp_path):
    # Chaque exemplaire doit être câblé, et se nomme dans le message.
    nodes, wires = chain("num.add", [1, 2], "f64", count=3)
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1 and "L'entrée « y2 » de « Additionner » n'est pas câblée." in out and "L'entrée « y3 » de « Additionner » n'est pas câblée." in out
    nodes, wires = chain("str.concat", ["a", "b"], "string", count=2, first="a", more="b")
    code, out = check(tmp_path / "c", {"Main": (nodes, wires)})
    assert code == 1 and "L'entrée « chaîne 3 » de « Concaténer » n'est pas câblée." in out
    nodes, wires = chain("arr.build", [1], "f64", first="e", more="e")
    code, out = check(tmp_path / "e", {"Main": (nodes, wires)})
    assert code == 1 and "L'entrée « élément 2 » de « Construire un tableau » n'est pas câblée." in out

    # Un fil vers un exemplaire que le nœud n'a pas (ou plus) : la broche n'existe pas.
    nodes, wires = chain("num.add", [1, 2, 3], "f64", count=1)
    code, out = check(tmp_path / "d", {"Main": (nodes, wires)})
    assert code == 1 and "Fil relié à une entrée qui n'existe pas (ou plus) sur ce bloc." in out and "n'est pas câblée" not in out

    # Un type qui ne s'accorde pas avec les autres entrées est signalé sur son exemplaire.
    nodes, wires = chain("num.add", [1, 2], "f64", count=2)
    nodes.append(const("n9", "string", "trois", 20, 200))
    wires.append(wire(9, ("n9", "out"), ("n50", "y2")))
    code, out = check(tmp_path / "t", {"Main": (nodes, wires)})
    assert code == 1 and "chaîne" in out


def test_nombre_d_entrees_hors_bornes(tmp_path):
    for bad in (0, -3, 17, 2.5, "trois"):
        nodes, wires = chain("num.add", [1, 2], "f64")
        nodes[2]["props"] = {"repeat": bad}
        code, out = check(tmp_path / str(bad), {"Main": (nodes, wires)})
        assert code == 1 and "Le nombre d'entrées de « Additionner » va de 2 à 17." in out, (bad, out)
    # Sur un bloc qui n'a pas d'entrée répétable, la propriété est sans effet.
    nodes = [const("n1", "f64", 9, 20, 20), node("n2", "num.sqrt", 160, 20, repeat=3), show("n3", 300, 20)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x"))]
    code, out, d = run_project(tmp_path / "s", {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["3"], out


# --- format --------------------------------------------------------------------------------------

def test_format_9(tmp_path):
    """Un VI n'est au format 9 que si un bloc y porte un nombre d'entrées réglé : une version antérieure
    ne saurait pas dessiner ces broches."""
    from harness import Server
    with Server() as srv:
        assert srv.post("/api/project/create", {"name": "P"})[0] == 200
        nodes, wires = chain("num.add", [1, 2, 3], "f64", count=2)
        data = {"format": 9, "description": "", "diagram": {"nodes": nodes, "wires": wires}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        path = os.path.join(srv.workspace, "P", "Main.vi.json")
        text = open(path, encoding="utf-8").read()
        assert text.startswith('{\n  "format": 9,\n') and '"props": {"repeat": 2}' in text
        assert srv.post("/api/check", {"project": "P", "overrides": {}})[1]["diagnostics"] == []
        # L'analyse rend une broche par exemplaire, avec son type.
        pins = srv.post("/api/check", {"project": "P", "overrides": {}})[1]["vis"]["Main"]["pins"]
        assert {k: v for k, v in pins.items() if k.startswith("n50.")} == {"n50.x": "f64", "n50.y": "f64", "n50.y2": "f64", "n50.out": "f64"}
        # Sans réglage, le VI redescend au format que demande le reste.
        nodes, wires = chain("num.add", [1, 2], "f64")
        data = {"format": 9, "description": "", "diagram": {"nodes": nodes, "wires": wires}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert open(path, encoding="utf-8").read().startswith('{\n  "format": 1,\n')
        # La bibliothèque transmise à l'éditeur dit quelles entrées sont répétables.
        blocks = {b["id"]: b for b in srv.get("/api/blocks?project=P")[1]["blocks"]}
        assert blocks["num.add"]["inputs"][1]["repeat"] is True
        assert blocks["arr.build"]["inputs"][0]["repeat"] == {"max": 16, "default": 2}
        assert "repeat" not in blocks["num.sub"]["inputs"][1]


# --- bibliothèque d'un projet ------------------------------------------------------------------------

LIB = {"format": 1, "library": "banc", "categories": ["Banc"], "blocks": [
    {"id": "banc.moyenne", "name": "Moyenne de", "category": "Banc", "style": "block",
     "inputs": [{"id": "v", "name": "valeur 1", "type": "f64", "repeat": {"max": 8, "default": 3}}],
     "outputs": [{"id": "out", "name": "moyenne", "type": "f64"}],
     "expr": "banc::moyenne({$*v})", "includes": ["\"banc.h\""]},
    {"id": "banc.etiquette", "name": "Étiquette", "category": "Banc", "style": "block",
     "inputs": [{"id": "nom", "name": "nom", "type": "string"}, {"id": "champ", "name": "champ", "type": "string", "repeat": 4}],
     "outputs": [{"id": "out", "name": "texte", "type": "string"}],
     "code": ["$out = $nom;", "for (const std::string& c : {$*champ}) $out += \" | \" + c;"]},
]}
HEADER = """#pragma once
#include <initializer_list>
namespace banc {
inline double moyenne(std::initializer_list<double> v) { double s = 0; for (double x : v) s += x; return v.size() ? s / static_cast<double>(v.size()) : 0.0; }
}
"""


def test_bloc_c_plus_plus_du_projet(tmp_path):
    """Un bloc du projet déclare sa dernière entrée répétable ; son gabarit en reçoit la liste."""
    nodes = [const("n1", "f64", 2, 20, 20), const("n2", "f64", 4, 20, 60), const("n3", "f64", 9, 20, 100),
             node("n4", "banc.moyenne", 200, 20), show("n5", 360, 20),
             const("n6", "string", "U", 20, 180), const("n7", "string", "5 V", 20, 220), const("n8", "string", "ok", 20, 260),
             node("n9", "banc.etiquette", 200, 180, repeat=2), show("n10", 360, 180)]
    wires = [wire(1, ("n1", "out"), ("n4", "v")), wire(2, ("n2", "out"), ("n4", "v2")), wire(3, ("n3", "out"), ("n4", "v3")), wire(4, ("n4", "out"), ("n5", "x")),
             wire(5, ("n6", "out"), ("n9", "nom")), wire(6, ("n7", "out"), ("n9", "champ")), wire(7, ("n8", "out"), ("n9", "champ2")), wire(8, ("n9", "out"), ("n10", "x"))]
    blocs = {"banc.blocks.json": json.dumps(LIB), "banc.h": HEADER}
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)}, blocs=blocs)
    assert code == 0 and program_output(out) == ["5", "U | 5 V | ok"], out
    cpp = generated(d)
    assert "banc::moyenne({2.0, 4.0, 9.0})" in cpp
    assert 'for (const std::string& c : {std::string("5 V"), std::string("ok")})' in cpp


def test_definitions_refusees(tmp_path):
    """Une définition mal formée est écartée avec un message qui dit quoi corriger."""
    def lib_with(**changes):
        block = {"id": "x.f", "name": "F", "category": "X", "style": "block",
                 "inputs": [{"id": "a", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": True}],
                 "outputs": [{"id": "out", "name": "s", "type": "f64"}], "expr": "$a + $*b{ + }"}
        block.update(changes)
        return {"format": 1, "library": "x", "blocks": [block]}

    cases = [
        (dict(expr="$a + $b"), "l'entrée répétable « b » s'écrit « $*b »"),
        (dict(expr="$a"), "l'entrée répétable « b » n'y figure pas"),
        (dict(expr="$a + $*a{ + } + $*b"), "« $*a » ne désigne pas une entrée répétable du bloc"),
        (dict(inputs=[{"id": "a", "name": "a", "type": "f64", "repeat": True}, {"id": "b", "name": "b", "type": "f64"}], expr="$*a + $b"),
         "les entrées répétables d'un bloc sont les dernières, à la suite (« a »)"),
        (dict(inputs=[{"id": "a", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": 1}]), "va de 2 à 32"),
        (dict(inputs=[{"id": "a", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": 64}]), "va de 2 à 32"),
        (dict(inputs=[{"id": "a", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": {"max": 4, "default": 9}}]), "par défaut va de 1 au maximum"),
        (dict(inputs=[{"id": "a", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": "oui"}]), "« repeat » attend true"),
        (dict(inputs=[{"id": "b2", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": True}], expr="$b2 + $*b{ + }"),
         "« b2 » serait pris pour un exemplaire de la broche répétée « b »"),
        (dict(outputs=[{"id": "out", "name": "s", "type": "f64", "repeat": 3}]), "une sortie se répète avec le groupe : « repeat » y vaut true"),
        (dict(params=[{"id": "repeat", "name": "n", "type": "i32", "default": 1}]), "« repeat » est réservé"),
    ]
    for k, (changes, message) in enumerate(cases):
        blocs = {"x.blocks.json": json.dumps(lib_with(**changes))}
        d = make_project(str(tmp_path / str(k)), {"Main": ([], [])}, blocs=blocs)
        code, out = cli("check", d)
        assert message in out, (changes, out)

    # « repeat » à false : une entrée ordinaire, que le gabarit nomme comme les autres.
    blocs = {"x.blocks.json": json.dumps(lib_with(inputs=[{"id": "a", "name": "a", "type": "f64"}, {"id": "b", "name": "b", "type": "f64", "repeat": False}], expr="$a + $b"))}
    nodes, wires = chain("x.f", [1, 2], "f64", first="a", more="b")
    code, out, d = run_project(tmp_path / "ok", {"Main": (nodes, wires)}, blocs=blocs)
    assert code == 0 and program_output(out) == ["3"], out


def test_identifiants_reserves_aux_structures(tmp_path):
    """Un bloc ne peut pas prendre le nom d'un type de nœud de l'outil, y compris ceux de la 0.6."""
    for reserved in ("timed", "try", "sequence", "var"):
        lib = {"format": 1, "library": "x", "blocks": [{"id": reserved, "name": "F", "category": "X", "outputs": [{"id": "out", "name": "s", "type": "f64"}], "expr": "1.0"}]}
        d = make_project(str(tmp_path / reserved), {"Main": ([], [])}, blocs={"x.blocks.json": json.dumps(lib)})
        code, out = cli("check", d)
        assert "identifiant réservé" in out, (reserved, out)
