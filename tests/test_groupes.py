"""Blocs à exemplaires (0.12) : un groupe d'entrées répété, une sortie par exemplaire ou un repli
d'un exemplaire sur l'autre, et les entrées non câblées qui suivent la précédente (« next »).

    python3 -m pytest tests/test_groupes.py
"""
import json
import os

from harness import Server
from test_arrays import strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated
from test_variables import const, rd, show, var


def shows(start, count, x=600, y=40):
    """Des blocs « Afficher » les uns sous les autres : n<start>, n<start+1>…"""
    return [show(f"n{start + k}", x, y + 40 * k) for k in range(count)]


def test_indexer_plusieurs_elements(tmp_path):
    """Trois indices, trois sorties : le premier câblé, les suivants le suivent. Sans rien câbler, les
    premiers éléments du tableau ; un indice câblé plus bas repart de lui."""
    nodes = [
        node("n1", "const.f64_array", 20, 40, value=[10, 11, 12, 13, 14, 15]),
        node("n2", "arr.index", 200, 40, repeat=3), const("n3", "i32", 2, 60, 120),
        node("n4", "arr.index", 200, 240, repeat=4), const("n5", "i32", 1, 60, 320),
        *shows(10, 7),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n3", "out"), ("n2", "i")),
        wire(3, ("n1", "out"), ("n4", "a")), wire(4, ("n5", "out"), ("n4", "i3")),
        wire(5, ("n2", "out"), ("n10", "x")), wire(6, ("n2", "out2"), ("n11", "x")), wire(7, ("n2", "out3"), ("n12", "x")),
        wire(8, ("n4", "out"), ("n13", "x")), wire(9, ("n4", "out2"), ("n14", "x")), wire(10, ("n4", "out3"), ("n15", "x")),
        wire(11, ("n4", "out4"), ("n16", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == ["12", "13", "14", "10", "11", "11", "12"]
    cpp = generated(d)
    assert (
        "    // Indexer un tableau [n2]\n"
        "    const double index_n2 = flrt::at(f64_array_n1, 2);\n"
        "    const double index_n2_out2 = flrt::at(f64_array_n1, 3);\n"
        "    const double index_n2_out3 = flrt::at(f64_array_n1, 4);\n"
    ) in cpp
    assert "flrt::at(f64_array_n1, 1);" in cpp and "index_n4_out4 = flrt::at(f64_array_n1, 2);" in cpp
    strict(d)


def test_indice_venu_d_un_calcul(tmp_path):
    """Quand l'indice précédent n'est connu qu'à l'exécution, le suivant est calculé par flrt::after,
    qui reste dans les limites d'un entier : le dernier entier suivi de « +1 » reste hors du tableau."""
    nodes = [
        node("n1", "const.i32_array", 20, 40, value=[5, 6, 7, 8]), rd("n2", "v1", 20, 120),
        node("n3", "arr.index", 200, 40, repeat=3),
        const("n4", "i32", 2147483647, 20, 200), node("n5", "arr.index", 200, 200, repeat=2),
        *shows(10, 5),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n3", "a")), wire(2, ("n2", "out"), ("n3", "i")),
        wire(3, ("n1", "out"), ("n5", "a")), wire(4, ("n4", "out"), ("n5", "i")),
        wire(5, ("n3", "out"), ("n10", "x")), wire(6, ("n3", "out2"), ("n11", "x")), wire(7, ("n3", "out3"), ("n12", "x")),
        wire(8, ("n5", "out"), ("n13", "x")), wire(9, ("n5", "out2"), ("n14", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, [var("v1", "début", "i32", "in", 1)])})
    assert code == 0, out
    assert program_output(out) == ["6", "7", "8", "0", "0"]
    cpp = generated(d)
    assert "flrt::at(i32_array_n1, flrt::after(debut, 1))" in cpp
    assert "flrt::at(i32_array_n1, flrt::after(debut, 2))" in cpp
    assert "flrt::at(i32_array_n1, 2147483647)" in cpp      # 2147483647 + 1, ramené à la limite
    strict(d)


def test_sous_tableaux_et_sous_chaines_qui_se_suivent(tmp_path):
    """Un début non câblé reprend où le morceau précédent s'arrête : un tableau se découpe en morceaux
    qui se suivent, une trame en champs de largeur fixe."""
    nodes = [
        node("n1", "const.f64_array", 20, 40, value=[1, 2, 3, 4, 5, 6]),
        node("n2", "arr.subset", 200, 40, repeat=3), const("n3", "i32", 2, 60, 120), const("n4", "i32", 3, 60, 160),
        const("n5", "string", "AB1234xyz", 20, 300), node("n6", "str.sub", 200, 300, repeat=3),
        const("n7", "i32", 2, 60, 360), const("n8", "i32", 4, 60, 400),
        *shows(10, 6),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n3", "out"), ("n2", "count")), wire(3, ("n4", "out"), ("n2", "count2")),
        wire(4, ("n5", "out"), ("n6", "s")), wire(5, ("n7", "out"), ("n6", "count")), wire(6, ("n8", "out"), ("n6", "count2")),
        wire(7, ("n2", "out"), ("n10", "x")), wire(8, ("n2", "out2"), ("n11", "x")), wire(9, ("n2", "out3"), ("n12", "x")),
        wire(10, ("n6", "out"), ("n13", "x")), wire(11, ("n6", "out2"), ("n14", "x")), wire(12, ("n6", "out3"), ("n15", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    # Le dernier sous-tableau garde sa longueur par défaut (1) ; la dernière sous-chaîne, la sienne (jusqu'au bout).
    assert program_output(out) == ["[1, 2]", "[3, 4, 5]", "[6]", "AB", "1234", "xyz"]
    cpp = generated(d)
    assert "flrt::subset(f64_array_n1, 2, 3)" in cpp and "flrt::subset(f64_array_n1, 5, 1)" in cpp
    assert 'flrt::substring(std::string("AB1234xyz"), 6, (-1))' in cpp
    strict(d)


def test_longueur_negative_va_jusqu_au_bout(tmp_path):
    """Une longueur négative va jusqu'au bout : la sous-chaîne suivante commence au-delà, et elle est
    vide. Une longueur connue seulement à l'exécution passe par flrt::extent ; donnée en option, elle
    redécoupe la chaîne. Un sous-tableau de longueur négative est vide, et les suivants aussi."""
    nodes = [
        const("n1", "string", "AB1234xyz", 20, 40), node("n2", "str.sub", 200, 40, repeat=3),
        rd("n3", "v1", 20, 200), node("n4", "str.sub", 200, 200, repeat=2),
        node("n5", "const.f64_array", 20, 360, value=[1, 2, 3]), const("n6", "i32", -1, 20, 420),
        node("n7", "arr.subset", 200, 360, repeat=2),
        *shows(10, 7),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "s")), wire(2, ("n1", "out"), ("n4", "s")), wire(3, ("n3", "out"), ("n4", "count")),
        wire(4, ("n5", "out"), ("n7", "a")), wire(5, ("n6", "out"), ("n7", "count")),
        wire(6, ("n2", "out"), ("n10", "x")), wire(7, ("n2", "out2"), ("n11", "x")), wire(8, ("n2", "out3"), ("n12", "x")),
        wire(9, ("n4", "out"), ("n13", "x")), wire(10, ("n4", "out2"), ("n14", "x")),
        wire(11, ("n7", "out"), ("n15", "x")), wire(12, ("n7", "out2"), ("n16", "x")),
    ]
    vis = {"Main": (nodes, wires, [var("v1", "longueur", "i32", "in", -1)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["AB1234xyz", "", "", "AB1234xyz", "", "[]", "[]"]
    cpp = generated(d)
    assert 'flrt::substring(std::string("AB1234xyz"), 2147483647, (-1))' in cpp
    assert 'flrt::substring(std::string("AB1234xyz"), flrt::after(0, flrt::extent(longueur)), (-1))' in cpp
    assert "flrt::subset(f64_array_n5, 2147483647, 1)" in cpp
    strict(d)
    code, out = cli("run", d, "--", "--longueur=2")
    assert code == 0, out
    assert program_output(out)[3:5] == ["AB", "1234xyz"]


def test_remplacements_dans_l_ordre(tmp_path):
    """Chaque remplacement s'applique au résultat du précédent, comme des blocs à la suite : le même
    indice remplacé deux fois garde la dernière valeur. Un entier est converti dans un tableau flottant."""
    nodes = [
        node("n1", "const.f64_array", 20, 40, value=[0, 0, 0, 0]),
        node("n2", "arr.replace", 200, 40, repeat=3),
        const("n3", "f64", 1.5, 20, 100), const("n4", "i32", 7, 20, 140),
        const("n5", "i32", 1, 20, 180), const("n6", "f64", 9, 20, 220), show("n7", 400, 40),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n3", "out"), ("n2", "x")), wire(3, ("n4", "out"), ("n2", "x2")),
        wire(4, ("n5", "out"), ("n2", "i3")), wire(5, ("n6", "out"), ("n2", "x3")), wire(6, ("n2", "out"), ("n7", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == ["[1.5, 9, 0, 0]"]
    assert ("const std::vector<double> replace_n2 = flrt::replaced(flrt::replaced(flrt::replaced(f64_array_n1, 0, 1.5), 1, "
            "static_cast<double>(7)), 1, 9.0);") in generated(d)
    strict(d)


def test_bits_et_champs(tmp_path):
    """Les huit bits de poids faible de 0xA5 ; ses quatre octets, champs accolés de 8 bits par défaut ;
    quatre octets réunis par des insertions successives ; trois bits inversés à la suite."""
    nodes = [
        node("n1", "const.i32", 20, 40, value=0xA5), node("n2", "bits.test", 200, 40, repeat=8),
        node("n3", "arr.build", 400, 40, repeat=8), show("n4", 600, 40),
        node("n5", "const.i32", 20, 300, value=0x12345678), node("n6", "bits.field", 200, 300, repeat=4),
        node("n7", "arr.build", 400, 300, repeat=4), show("n8", 600, 300),
        node("n9", "const.i32", 20, 500, value=0), node("n10", "bits.set_field", 200, 500, repeat=4),
        const("n11", "i32", 0x78, 20, 540), const("n12", "i32", 0x56, 20, 580), const("n13", "i32", 0x34, 20, 620),
        const("n14", "i32", 0x12, 20, 660), show("n15", 600, 500),
        node("n16", "bits.toggle", 200, 760, repeat=3), const("n17", "i32", 4, 20, 800), show("n18", 600, 760),
    ]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x")),
             wire(3, ("n5", "out"), ("n6", "x")), wire(4, ("n7", "out"), ("n8", "x")),
             wire(5, ("n9", "out"), ("n10", "x")), wire(6, ("n10", "out"), ("n15", "x")),
             wire(7, ("n11", "out"), ("n10", "v")), wire(8, ("n12", "out"), ("n10", "v2")),
             wire(9, ("n13", "out"), ("n10", "v3")), wire(10, ("n14", "out"), ("n10", "v4")),
             wire(11, ("n1", "out"), ("n16", "x")), wire(12, ("n17", "out"), ("n16", "pos")), wire(13, ("n16", "out"), ("n18", "x"))]
    for k in range(1, 9):
        suffix = "" if k == 1 else str(k)
        wires.append(wire(20 + k, ("n2", "out" + suffix), ("n3", "e" + suffix)))
    for k in range(1, 5):
        suffix = "" if k == 1 else str(k)
        wires.append(wire(40 + k, ("n6", "out" + suffix), ("n7", "e" + suffix)))
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == [
        "[true, false, true, false, false, true, false, true]",
        "[120, 86, 52, 18]",
        str(0x12345678),
        str(0xA5 ^ 0x70),
    ]
    cpp = generated(d)
    assert "flrt::bit_field(305419896, 8, 8)" in cpp and "flrt::bit_field(305419896, 24, 8)" in cpp
    assert "flrt::with_bit_field(flrt::with_bit_field(flrt::with_bit_field(flrt::with_bit_field(0, 120, 0, 8), 86, 8, 8), 52, 16, 8), 18, 24, 8)" in cpp
    strict(d)


def test_ajouter_et_rechercher_plusieurs_elements(tmp_path):
    """« Ajouter un élément » en ajoute plusieurs, dans l'ordre de ses entrées, un entier converti dans
    un tableau flottant ; « Rechercher un élément » en cherche plusieurs, chacun avec son indice."""
    nodes = [
        node("n1", "const.f64_array", 20, 40, value=[1, 2]), node("n2", "arr.append", 200, 40, repeat=3),
        const("n3", "f64", 2.5, 20, 100), const("n4", "i32", 7, 20, 140), const("n5", "f64", 1, 20, 180),
        node("n6", "arr.search", 400, 40, repeat=3), const("n7", "i32", 7, 300, 100), const("n8", "f64", 9, 300, 140),
        show("n9", 600, 40), *shows(10, 3, y=120),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n3", "out"), ("n2", "x")), wire(3, ("n4", "out"), ("n2", "x2")),
        wire(4, ("n5", "out"), ("n2", "x3")), wire(5, ("n2", "out"), ("n6", "a")), wire(6, ("n2", "out"), ("n9", "x")),
        wire(7, ("n7", "out"), ("n6", "x")), wire(8, ("n8", "out"), ("n6", "x2")), wire(9, ("n5", "out"), ("n6", "x3")),
        wire(10, ("n6", "out"), ("n10", "x")), wire(11, ("n6", "out2"), ("n11", "x")), wire(12, ("n6", "out3"), ("n12", "x")),
    ]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == ["[1, 2, 2.5, 7, 1]", "3", "-1", "0"]
    cpp = generated(d)
    assert ("flrt::appended(flrt::appended(flrt::appended(f64_array_n1, 2.5), static_cast<double>(7)), 1.0)") in cpp
    assert "flrt::index_of(append_n2, static_cast<double>(7))" in cpp
    strict(d)
    code, out = check(tmp_path / "b", {"Main": ([node("n1", "arr.append", 0, 0, repeat=17)], [])})
    assert "Le groupe d'entrées de « Ajouter un élément » se répète de 1 à 16 fois." in out
    code, out = check(tmp_path / "c", {"Main": ([node("n1", "num.add", 0, 0, repeat=17)], [])})
    assert "Le nombre d'entrées de « Additionner » va de 2 à 17." in out


def test_nombre_d_exemplaires_et_format(tmp_path):
    """Un nombre d'exemplaires hors des bornes est signalé ; un VI qui règle celui d'un de ces blocs est
    au format 12, et retrouve le sien quand le nombre revient à sa valeur d'origine (non écrite)."""
    code, out = check(tmp_path / "a", {"Main": ([node("n1", "arr.index", 0, 0, repeat=17)], [])})
    assert code == 1
    assert "Le groupe d'entrées de « Indexer un tableau » se répète de 1 à 16 fois." in out
    code, out = check(tmp_path / "b", {"Main": ([node("n1", "bits.test", 0, 0, repeat=33)], [])})
    assert "Le groupe d'entrées de « Tester un bit » se répète de 1 à 32 fois." in out

    # Les douze blocs de base à exemplaires, et eux seuls, demandent le format 12 ; un bloc de la 0.8 garde le 9.
    for typ, fmt in (("arr.append", 12), ("arr.search", 12), ("bits.toggle", 12), ("num.add", 9)):
        dd = make_project(str(tmp_path / ("g" + typ)), {"Main": ([node("n1", typ, 0, 0, repeat=2)], [])})
        with Server(workspace=os.path.dirname(dd)) as srv:
            _, vi = srv.get("/api/vi?project=P&vi=Main")
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})[0] == 200
        with open(os.path.join(dd, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == fmt, typ

    d = make_project(str(tmp_path / "f"), {"Main": ([node("n1", "arr.index", 0, 0, repeat=2)], [])})
    with Server(workspace=str(tmp_path / "f")) as srv:
        status, vi = srv.get("/api/vi?project=P&vi=Main")
        assert status == 200
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 12
        del vi["diagram"]["nodes"][0]["props"]
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 1
        # L'analyse rend le type de chaque exemplaire, sortie comprise.
        vi["diagram"]["nodes"][0]["props"] = {"repeat": 3}
        _, res = srv.post("/api/check", {"project": "P", "overrides": {"Main": vi}})
        pins = res["vis"]["Main"]["pins"]
        assert pins["n1.i3"] == "i32" and pins["n1.out3"] == "unknown"


GROUPE = {
    "id": "x.mesure", "name": "Mesure", "category": "X", "style": "block",
    "inputs": [{"id": "base", "name": "base", "type": "f64"},
               {"id": "voie", "name": "voie", "type": "i32", "default": 0, "repeat": 8, "next": 1},
               {"id": "gain", "name": "gain", "type": "f64", "default": 1, "repeat": True}],
    "outputs": [{"id": "out", "name": "valeur", "type": "f64", "repeat": True}],
    "repeatName": {"one": "une voie", "many": "voies"},
    "expr": "$base + $voie * $gain",
}


def test_bloc_du_projet_a_groupe(tmp_path):
    """Un bloc du projet déclare son groupe, sa sortie répétée et son pas : la même mécanique que
    les blocs de base."""
    nodes = [const("n1", "f64", 100, 20, 40), node("n2", "x.mesure", 200, 40, repeat=3),
             const("n3", "f64", 10, 20, 120), *shows(10, 3)]
    wires = [wire(1, ("n1", "out"), ("n2", "base")), wire(2, ("n3", "out"), ("n2", "gain2")),
             wire(3, ("n2", "out"), ("n10", "x")), wire(4, ("n2", "out2"), ("n11", "x")), wire(5, ("n2", "out3"), ("n12", "x"))]
    blocs = {"x.blocks.json": json.dumps({"format": 1, "library": "x", "blocks": [GROUPE]})}
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)}, blocs=blocs)
    assert code == 0, out
    assert program_output(out) == ["100", "110", "102"]
    strict(d)


def test_definitions_de_groupes_refusees(tmp_path):
    """Une définition de groupe mal formée est écartée avec un message qui dit quoi corriger."""
    def lib_with(**changes):
        block = json.loads(json.dumps(GROUPE))
        block.update(changes)
        return {"format": 1, "library": "x", "blocks": [block]}

    voie = {"id": "voie", "name": "voie", "type": "i32", "default": 0, "repeat": 8, "next": 1}
    gain = {"id": "gain", "name": "gain", "type": "f64", "default": 1, "repeat": True}
    base = {"id": "base", "name": "base", "type": "f64"}
    cases = [
        (dict(inputs=[voie, base, gain]), "les entrées répétables d'un bloc sont les dernières, à la suite (« voie »)"),
        (dict(inputs=[base, voie, dict(gain, repeat=4)]), "seule la première le précise (« gain »)"),
        (dict(inputs=[base, dict(voie, repeat=False), dict(gain, repeat=False)]), "une sortie ne se répète qu'avec un groupe d'entrées répétables"),
        (dict(expr=None, code=["$out = $base;"]), "une sortie qui se répète demande « expr »"),
        (dict(inputs=[base, dict(voie, next=1.5), gain]), "« next » attend un entier ou l'identifiant d'une entrée du groupe"),
        (dict(inputs=[base, dict(voie, next="base"), gain]), "« base » n'est pas une entrée entière du groupe répété"),
        (dict(inputs=[base, voie, dict(gain, next=1)]), "« next » ne vaut que pour une entrée entière (« gain »)"),
        (dict(inputs=[dict(base, next=1), voie, gain]), "« next » ne vaut que pour une entrée du groupe répété (« base »)"),
        (dict(expr="$base + $voie"), "l'entrée répétable « gain » n'y figure pas (« $gain »)"),
        (dict(outputs=[{"id": "out", "name": "valeur", "type": "f64"}], fold="voie"), "« fold » désigne une entrée hors du groupe répété (« voie »)"),
        (dict(outputs=[{"id": "out", "name": "valeur", "type": "i32"}], fold="base"), "« fold » : la sortie a le type de l'entrée « base »"),
        (dict(fold="base"), "« fold » demande « expr » et une seule sortie, qui ne se répète pas"),
        (dict(inputs=[base, voie, gain, {"id": "voie2", "name": "v", "type": "f64", "repeat": True}], expr="$base + $voie * $gain + $voie2"),
         "« voie2 » serait pris pour un exemplaire de la broche répétée « voie »"),
    ]
    for k, (changes, message) in enumerate(cases):
        lib = lib_with(**changes)
        for key in [key for key, value in lib["blocks"][0].items() if value is None]:
            del lib["blocks"][0][key]
        d = make_project(str(tmp_path / str(k)), {"Main": ([], [])}, blocs={"x.blocks.json": json.dumps(lib)})
        code, out = cli("check", d)
        assert message in out, (changes, out)
