"""Sortie répétable d'un VI (0.21) : un tableau dont chaque élément sort par sa propre sortie de l'appel.
Avec une entrée répétable, l'appel a une sortie en face de chaque entrée, comme les indices et les éléments
d'« Indexer un tableau » ; seule, elle a son propre nombre de sorties, réglé de la même façon. Au-delà de la
taille du tableau rendu, une sortie donne la valeur nulle du type.

    python3 -m pytest tests/test_vi_sorties_repetables.py
"""
import json
import os

from harness import Server
from test_arrays import strict
from test_core import check, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def repeated(v):
    return dict(v, repeat=True)


# Le carré de chaque valeur reçue : l'entrée et la sortie se répètent ensemble.
CARRES = ([rd("a", "vals", 20, 20), node("m", "num.mul", 160, 20), wr("b", "car", 300, 20)],
          [wire(1, ("a", "out"), ("m", "x")), wire(2, ("a", "out"), ("m", "y")), wire(3, ("m", "out"), ("b", "in"))],
          [repeated(var("vals", "valeurs", "f64[]", "in", [0, 0, 5])), repeated(var("car", "carrés", "f64[]", "out", []))])

# Le minimum, le maximum et la moyenne d'un tableau : une sortie répétable seule, placée plus haut sur la
# feuille qu'une sortie ordinaire, et qui vient pourtant la dernière.
STATS = ([rd("a", "vals", 20, 20), node("mm", "arr.minmax", 160, 20), node("me", "arr.mean", 160, 120),
          node("bd", "arr.build", 320, 20, repeat=3), wr("b", "res", 460, 20), node("z", "arr.size", 320, 160), wr("c", "nb", 460, 160)],
         [wire(1, ("a", "out"), ("mm", "a")), wire(2, ("a", "out"), ("me", "a")), wire(3, ("mm", "min"), ("bd", "e")),
          wire(4, ("mm", "max"), ("bd", "e2")), wire(5, ("me", "out"), ("bd", "e3")), wire(6, ("bd", "out"), ("b", "in")),
          wire(7, ("a", "out"), ("z", "a")), wire(8, ("z", "out"), ("c", "in"))],
         [var("vals", "valeurs", "f64[]", "in", [1, 2, 6]), repeated(var("res", "résultats", "f64[]", "out", [])),
          var("nb", "nombre", "i32", "out", 0)])


def test_une_sortie_en_face_de_chaque_entree(tmp_path):
    """Trois entrées « valeurs » et trois sorties « carrés » : une constante, un entier converti, une entrée
    non câblée qui prend l'élément de même rang de la valeur initiale. Chaque sortie prend l'élément de son
    rang du tableau que rend le VI, sur sa propre ligne de C++."""
    main = ([const("c1", "f64", 1.5, 20, 20), const("c2", "i32", 2, 20, 80),
             node("s", "subvi", 200, 20, vi="Carres", repeat=3), show("o1", 400, 20), show("o2", 400, 80), show("o3", 400, 140),
             node("s2", "subvi", 200, 220, vi="Carres"), show("o4", 400, 240)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("c2", "out"), ("s", "vals2")),
             wire(3, ("s", "car"), ("o1", "x")), wire(4, ("s", "car2"), ("o2", "x")), wire(5, ("s", "car3"), ("o3", "x")),
             wire(6, ("c1", "out"), ("s2", "vals2")), wire(7, ("s2", "car2"), ("o4", "x"))])
    code, out, d = run_project(tmp_path, {"Main": main, "Carres": CARRES})
    assert code == 0, out
    # Un appel tout juste posé a deux entrées et deux sorties.
    assert program_output(out) == ["2.25", "4", "25", "2.25"]
    cpp = generated(d)
    assert ("    std::vector<double> Carres_s_carres{};\n"
            "    vi_Carres({1.5, static_cast<double>(2), 5.0}, Carres_s_carres);\n"
            "    const double Carres_s_carres_1 = flrt::at(Carres_s_carres, 0);\n"
            "    const double Carres_s_carres_2 = flrt::at(Carres_s_carres, 1);\n"
            "    const double Carres_s_carres_3 = flrt::at(Carres_s_carres, 2);\n") in cpp
    # Une sortie d'où ne part aucun fil ne s'écrit pas.
    assert "    vi_Carres({0.0, 1.5}, Carres_s2_carres);\n    const double Carres_s2_carres_2 = flrt::at(Carres_s2_carres, 1);\n" in cpp
    assert "Carres_s2_carres_1" not in cpp
    header = open(os.path.join(d, "build", "gen", "vi_Carres.h"), encoding="utf-8").read()
    assert "void vi_Carres(const std::vector<double>& valeurs, std::vector<double>& carres);" in header
    strict(d)


def test_une_sortie_repetable_seule(tmp_path):
    """Sans entrée répétable, l'appel règle le nombre de ses sorties : quatre, dont la dernière est au-delà
    des trois éléments que rend le VI et vaut zéro. La sortie répétable vient après la sortie ordinaire,
    dans la fonction comme sur l'appel."""
    main = ([node("t", "subvi", 200, 20, vi="Stats", repeat=4), show("p1", 400, 20), show("p2", 400, 80), show("p4", 400, 140),
             show("p5", 400, 200)],
            [wire(1, ("t", "res"), ("p1", "x")), wire(2, ("t", "res2"), ("p2", "x")), wire(3, ("t", "res4"), ("p4", "x")),
             wire(4, ("t", "nb"), ("p5", "x"))])
    code, out, d = run_project(tmp_path, {"Main": main, "Stats": STATS})
    assert code == 0, out
    assert program_output(out) == ["1", "6", "0", "3"]
    cpp = generated(d)
    assert ("    int32_t Stats_t_nombre{};\n    std::vector<double> Stats_t_resultats{};\n"
            "    vi_Stats(std::vector<double>{1.0, 2.0, 6.0}, Stats_t_nombre, Stats_t_resultats);\n") in cpp
    assert "const double Stats_t_resultats_4 = flrt::at(Stats_t_resultats, 3);" in cpp
    assert "Stats_t_resultats_3" not in cpp
    header = open(os.path.join(d, "build", "gen", "vi_Stats.h"), encoding="utf-8").read()
    assert "void vi_Stats(const std::vector<double>& valeurs, int32_t& nombre, std::vector<double>& resultats);" in header
    strict(d)


def test_l_interface_pour_l_editeur(tmp_path):
    """L'interface dit la sortie répétable comme l'entrée répétable : l'éditeur en tire les sorties de
    l'appel, sa poignée et son compteur. Les broches de l'appel ont le type de l'élément."""
    root = str(tmp_path / "ws")
    os.makedirs(root)
    main = ([node("s", "subvi", 200, 20, vi="Carres", repeat=3), node("t", "subvi", 200, 200, vi="Stats")], [])
    make_project(root, {"Main": main, "Carres": CARRES, "Stats": STATS})
    with Server(workspace=root) as srv:
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
    outputs = res["vis"]["Stats"]["interface"]["outputs"]
    assert [t["name"] for t in outputs] == ["nombre", "résultats"]
    assert outputs[1]["repeat"] == {"max": 16, "default": 2} and outputs[1]["type"] == "f64[]"
    assert "repeat" not in outputs[0]
    carres = res["vis"]["Carres"]["interface"]
    assert carres["inputs"][0]["repeat"] == carres["outputs"][0]["repeat"] == {"max": 16, "default": 2}
    pins = res["vis"]["Main"]["pins"]
    assert pins["s.car3"] == "f64" and pins["t.res2"] == "f64" and pins["t.nb"] == "i32"
    assert "t.res3" not in pins and "s.car4" not in pins


def test_type_automatique_et_boucle(tmp_path):
    """Une sortie répétable au type automatique : un tableau, celui que réunit le tunnel d'une boucle. Un
    appel dans une boucle : ses sorties se déclarent dans le tour, et un tunnel indexé les réunit."""
    doubles = ([rd("a", "vals", 20, 20),
                struct("n2", "for", 160, 20, 220, 120, tunnels=[("t1", "in", 40, "index"), ("t2", "out", 40, "index")], frames=[([
                    node("m", "num.mul", 80, 30), const("k", "f64", 2, 10, 80),
                ], [wire(10, ("n2", "t1"), ("m", "x")), wire(11, ("k", "out"), ("m", "y")), wire(12, ("m", "out"), ("n2", "t2"))])]),
                wr("b", "dbl", 420, 40)],
               [wire(1, ("a", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("b", "in"))],
               [repeated(var("vals", "valeurs", "f64[]", "in", [])), repeated(var("dbl", "doubles", "auto", "out"))])
    main = ([node("c", "const.f64_array", 20, 40, value=[1, 2, 3]),
             struct("n2", "for", 160, 20, 260, 140, tunnels=[("t1", "in", 40, "index"), ("t2", "out", 40, "index")], frames=[([
                 node("s", "subvi", 60, 20, vi="Doubles", repeat=1),
             ], [wire(10, ("n2", "t1"), ("s", "vals")), wire(11, ("s", "dbl"), ("n2", "t2"))])]),
             show("o", 480, 40)],
            [wire(1, ("c", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("o", "x"))])
    code, out, d = run_project(tmp_path, {"Main": main, "Doubles": doubles})
    assert code == 0, out
    assert program_output(out) == ["[2, 4, 6]"]
    assert "        const double Doubles_s_doubles_1 = flrt::at(Doubles_s_doubles, 0);\n" in generated(d)
    strict(d)


def test_ce_qui_est_refuse(tmp_path):
    """Deux sorties répétables ; une sortie répétable qui n'est pas un tableau, déclarée ou déduite ; une
    entrée et sortie ou une variable locale répétable ; un appel qui demande trop de sorties, ou trop
    d'entrées quand elles vont par paires ; un fil qui part d'une sortie que l'appel n'a pas."""
    deux = ([rd("a", "v0", 20, 20), wr("b", "v1", 200, 20), wr("c", "v2", 200, 60), wr("d", "v3", 200, 100)],
            [wire(1, ("a", "out"), ("b", "in")), wire(2, ("a", "out"), ("c", "in"))],
            [var("v0", "x", "f64[]", "in", []), repeated(var("v1", "a", "f64[]", "out", [])), repeated(var("v2", "b", "f64[]", "out", [])),
             repeated(var("v3", "c", "f64", "out", 0))])
    scalaire = ([const("k", "f64", 1, 20, 20), wr("h", "v7", 200, 20)], [wire(1, ("k", "out"), ("h", "in"))],
                [repeated(var("v7", "f", "auto", "out"))])
    portees = ([rd("a", "v5", 20, 20), wr("g", "v6", 200, 20), wr("e", "v4", 200, 80)], [wire(1, ("a", "out"), ("g", "in"))],
               [var("v5", "y", "f64", "in", 0), repeated(var("v6", "e", "auto", "local")), repeated(var("v4", "d", "f64[]", "inout", []))])
    main = ([node("s", "subvi", 200, 20, vi="Stats", repeat=40), node("t", "subvi", 200, 120, vi="Carres", repeat=0),
             node("u", "subvi", 200, 220, vi="Stats", repeat=2), show("o", 400, 220), node("v", "subvi", 200, 320, vi="Deux"),
             node("w", "subvi", 200, 420, vi="Scalaire"), node("x", "subvi", 200, 520, vi="Portees")],
            [wire(1, ("u", "res3"), ("o", "x"))])
    code, out = check(tmp_path, {"Main": main, "Deux": deux, "Scalaire": scalaire, "Portees": portees, "Stats": STATS, "Carres": CARRES})
    assert code == 1
    for message in (
        "Un VI n'a qu'une sortie répétable : « a » et « b » le sont toutes deux.",
        "La sortie répétable « c » doit être un tableau : chacun de ses éléments sort par sa propre sortie de l'appel.",
        "La sortie répétable « f » doit être un tableau : chacun de ses éléments sort par sa propre sortie de l'appel.",
        "« d » ne peut pas être répétable : seules une entrée et une sortie du VI le sont (ni une entrée et sortie, ni une variable locale).",
        "« e » ne peut pas être répétable : seules une entrée et une sortie du VI le sont (ni une entrée et sortie, ni une variable locale).",
        "Le nombre de sorties « résultats » du sous-VI « Stats » va de 1 à 16.",
        "Le nombre d'entrées « valeurs » du sous-VI « Carres » va de 1 à 16.",
        "Fil relié à une sortie qui n'existe pas (ou plus) sur ce bloc.",
    ):
        assert message in out, message
    # Le sous-VI « Scalaire » n'a pas d'autre erreur : sa sortie cesse d'être répétable pour ses appels.
    assert "Le sous-VI « Scalaire » contient des erreurs." in out


def test_format_14():
    """Un VI qui a une sortie répétable s'écrit au format 14 ; sans, il redescend. Une entrée répétable
    seule ne change pas le format, comme en 0.18."""
    with Server() as srv:
        assert srv.post("/api/project/create", {"name": "Rep"})[0] == 200
        nodes, wires, variables = STATS
        data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}
        assert srv.post("/api/vi/save", {"project": "Rep", "vi": "Stats", "data": data})[0] == 200
        path = os.path.join(srv.workspace, "Rep", "Stats.vi.json")
        saved = json.load(open(path, encoding="utf-8"))
        assert saved["format"] == 14
        assert [v for v in saved["variables"] if v["id"] == "res"][0]["repeat"] is True
        data["variables"] = [dict(v, repeat=False) for v in variables]
        assert srv.post("/api/vi/save", {"project": "Rep", "vi": "Stats", "data": data})[0] == 200
        assert json.load(open(path, encoding="utf-8"))["format"] < 14
        nodes, wires, variables = CARRES
        data = {"format": 1, "description": "", "variables": [variables[0], var("car", "carrés", "f64[]", "out", [])],
                "diagram": {"nodes": nodes, "wires": wires}}
        assert srv.post("/api/vi/save", {"project": "Rep", "vi": "Carres", "data": data})[0] == 200
        assert json.load(open(os.path.join(srv.workspace, "Rep", "Carres.vi.json"), encoding="utf-8"))["format"] < 14
