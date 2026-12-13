"""Entrée répétable d'un VI (0.18) : un tableau dont chaque élément arrive par sa propre entrée sur
l'appel, qu'on ajoute comme celles d'Additionner. Le VI la lit comme un tableau ; l'appel s'écrit avec ses
valeurs entre accolades. Et le code généré allégé de la même version : flrt::Complex, les tableaux écrits
avec leur type une seule fois.

    python3 -m pytest tests/test_vi_repetable.py
"""
import os

from harness import Server
from test_arrays import strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated
from test_variables import const, rd, show, var, wr


def repeated(vid, name, typ, default=None):
    return dict(var(vid, name, typ, "in", default if default is not None else []), repeat=True)


SOMME = ([rd("a", "vals", 20, 20), node("s", "arr.sum", 160, 20), wr("b", "tot", 300, 20), rd("c", "k", 20, 80),
          node("m", "num.mul", 160, 80), wr("d", "pond", 300, 80), node("z", "arr.size", 160, 140), wr("e", "nb", 300, 140)],
         [wire(1, ("a", "out"), ("s", "a")), wire(2, ("s", "out"), ("b", "in")), wire(3, ("s", "out"), ("m", "x")),
          wire(4, ("c", "out"), ("m", "y")), wire(5, ("m", "out"), ("d", "in")), wire(6, ("a", "out"), ("z", "a")),
          wire(7, ("z", "out"), ("e", "in"))],
         [repeated("vals", "valeurs", "f64[]", [0, 0, 10]), var("k", "gain", "f64", "in", 1),
          var("tot", "total", "f64", "out", 0), var("pond", "pondéré", "f64", "out", 0), var("nb", "nombre", "i32", "out", 0)])


def test_un_vi_a_entree_repetable(tmp_path):
    """Un appel à trois entrées « valeurs » : une constante, un entier converti, une non câblée, qui prend
    l'élément de même rang de la valeur initiale. L'entrée répétable vient la dernière, même placée plus
    haut sur la feuille ; l'appel écrit ses valeurs entre accolades."""
    main = ([const("c1", "f64", 1.5, 20, 20), const("c2", "i32", 2, 20, 80), const("g", "f64", 2, 20, 140),
             node("s", "subvi", 200, 20, vi="Somme", repeat=3), show("o1", 400, 20), show("o2", 400, 80), show("o3", 400, 140),
             node("s2", "subvi", 200, 200, vi="Somme"), show("o4", 400, 200)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("c2", "out"), ("s", "vals2")), wire(3, ("g", "out"), ("s", "k")),
             wire(4, ("s", "tot"), ("o1", "x")), wire(5, ("s", "pond"), ("o2", "x")), wire(6, ("s", "nb"), ("o3", "x")),
             wire(7, ("s2", "nb"), ("o4", "x"))])
    code, out, d = run_project(tmp_path, {"Main": main, "Somme": SOMME})
    assert code == 0, out
    # 1,5 + 2 + 10 ; un appel tout juste posé a deux entrées.
    assert program_output(out) == ["13.5", "27", "3", "2"]
    cpp = generated(d)
    assert "vi_Somme(2.0, {1.5, static_cast<double>(2), 10.0}, Somme_s_total, Somme_s_pondere, Somme_s_nombre);" in cpp
    assert "vi_Somme(1.0, {0.0, 0.0}, " in cpp
    header = open(os.path.join(d, "build", "gen", "vi_Somme.h"), encoding="utf-8").read()
    assert "void vi_Somme(double gain, const std::vector<double>& valeurs, double& total, double& pondere, int32_t& nombre);" in header
    strict(d)


def test_l_interface_pour_l_editeur(tmp_path):
    """L'interface du VI dit son entrée répétable, à la manière d'une entrée de bloc : l'éditeur en tire
    les entrées de l'appel, sa poignée et son compteur."""
    root = str(tmp_path / "ws")
    os.makedirs(root)
    make_project(root, {"Main": ([node("s", "subvi", 200, 20, vi="Somme")], []), "Somme": SOMME})
    with Server(workspace=root) as srv:
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
    inputs = res["vis"]["Somme"]["interface"]["inputs"]
    assert [t["name"] for t in inputs] == ["gain", "valeurs"]
    assert inputs[1]["repeat"] == {"max": 16, "default": 2} and inputs[1]["type"] == "f64[]"
    assert "repeat" not in inputs[0]
    assert res["vis"]["Main"]["pins"]["s.tot"] == "f64"


def test_ce_qui_est_refuse(tmp_path):
    """Deux entrées répétables, une entrée répétable qui n'est pas un tableau, une sortie répétable qui n'en
    est pas un non plus (0.21) ; un appel qui demande trop d'entrées."""
    sub = ([rd("a", "v1", 20, 20), rd("b", "v2", 20, 60), rd("c", "v3", 20, 100), wr("d", "v4", 200, 20)], [],
           [repeated("v1", "a", "f64[]"), repeated("v2", "b", "f64[]"), dict(var("v3", "c", "f64", "in", 0), repeat=True),
            dict(var("v4", "d", "f64", "out", 0), repeat=True)])
    main = ([node("s", "subvi", 200, 20, vi="Sub", repeat=40), node("t", "subvi", 200, 120, vi="Somme", repeat=0)], [])
    code, out = check(tmp_path, {"Main": main, "Sub": sub, "Somme": SOMME})
    assert code == 1
    for message in (
        "Un VI n'a qu'une entrée répétable : « a » et « b » le sont toutes deux.",
        "L'entrée répétable « c » doit être un tableau : le VI y lit les valeurs reçues, une par entrée de l'appel.",
        "La sortie répétable « d » doit être un tableau : chacun de ses éléments sort par sa propre sortie de l'appel.",
        "Le nombre d'entrées « a » du sous-VI « Sub » va de 1 à 16.",
        "Le nombre d'entrées « valeurs » du sous-VI « Somme » va de 1 à 16.",
    ):
        assert message in out, message


def test_vi_principal_et_tableau_de_tableaux(tmp_path):
    """Un VI principal à entrée répétable la reçoit comme un tableau sur la ligne de commande. Une entrée
    répétable de tableaux : chaque entrée de l'appel reçoit un tableau."""
    lignes = ([rd("a", "rows", 20, 20), node("z", "arr.size", 160, 20), wr("b", "nb", 300, 20)],
              [wire(1, ("a", "out"), ("z", "a")), wire(2, ("z", "out"), ("b", "in"))],
              [repeated("rows", "lignes", "f64[][]"), var("nb", "nombre", "i32", "out", 0)])
    main = ([rd("v", "vals", 20, 20), node("s", "arr.sum", 160, 20), show("o", 320, 20),
             node("c", "const.f64_array", 20, 100, value=[1, 2]), node("l", "subvi", 200, 100, vi="Lignes", repeat=3), show("o2", 400, 100)],
            [wire(1, ("v", "out"), ("s", "a")), wire(2, ("s", "out"), ("o", "x")), wire(3, ("c", "out"), ("l", "rows")),
             wire(4, ("c", "out"), ("l", "rows2")), wire(5, ("l", "nb"), ("o2", "x"))],
            [repeated("vals", "valeurs", "f64[]", [1, 2])])
    code, out, d = run_project(tmp_path, {"Main": main, "Lignes": lignes}, args=("--valeurs=1,2,3.5",))
    assert code == 0, out
    assert program_output(out) == ["6.5", "3"]
    assert "vi_Lignes({f64_array_c, f64_array_c, std::vector<double>{}}, Lignes_l_nombre);" in generated(d)
    strict(d)


def test_code_allege(tmp_path):
    """Ce que l'utilisateur trouvait lourd (0.18) : un complexe s'écrit flrt::Complex ; une constante matrice,
    une constante tableau de chaînes, le type une seule fois, sans std::vector ni std::string dedans. La
    matrice est une classe depuis la 0.19 : flrt::Matrix."""
    nodes = [const("re", "f64", 1, 20, 20), const("im", "f64", 1, 20, 60), node("c", "num.complex", 160, 20),
             node("m", "alg.matrix", 20, 120, value=[[1, 0], [0, 1]]), node("t", "const.string_array", 20, 180, value=["a", "b{"]),
             show("o1", 320, 20), show("o2", 320, 120), show("o3", 320, 180)]
    wires = [wire(1, ("re", "out"), ("c", "re")), wire(2, ("im", "out"), ("c", "im")), wire(3, ("c", "out"), ("o1", "x")),
             wire(4, ("m", "out"), ("o2", "x")), wire(5, ("t", "out"), ("o3", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == ["1+1i", "[[1, 0], [0, 1]]", '["a", "b{"]']
    cpp = generated(d)
    assert "    const flrt::Complex complex_c = flrt::Complex(1.0, 1.0);\n" in cpp
    assert "    const flrt::Matrix matrix_m{{1.0, 0.0}, {0.0, 1.0}};\n" in cpp
    assert '    const std::vector<std::string> string_array_t{"a", "b{"};\n' in cpp
    strict(d)
