"""La matrice, une classe (0.19) : flrt::Matrix, ses opérateurs, ses conversions avec les tableaux, et les
nœuds de propriétés et de méthodes des types de valeur (matrice, complexe).

Une matrice n'est plus un tableau de tableaux : « Additionner », « Soustraire », « Multiplier »,
« Diviser » et « Opposé » s'écrivent avec les opérateurs de flrt::Matrix (A + B, A * B le produit
matriciel, k * A, A * v), un tableau à deux dimensions câblé sur une entrée de matrice y est converti,
une matrice câblée sur une entrée de tableau aussi. Un nœud de propriétés lit m.rows(), z.real() ; un
nœud de méthode appelle m.inverse(), m.solve(b).

    python3 -m pytest tests/test_matrices.py
"""
import os

from test_arrays import strict
from test_core import check, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr

A = [[1, 2], [3, 4]]


def mat(nid, value, x=20, y=20):
    return node(nid, "alg.matrix", x, y, value=value)


def prop(nid, cls, items, x=200, y=20):
    return node(nid, "prop", x, y, **{"class": cls, "items": items})


def method(nid, cls, name, x=200, y=20):
    return node(nid, "method", x, y, **{"class": cls, "method": name})


def shown(pairs, x=600):
    """Un « Afficher » par sortie : (nœud, broche) -> afficheurs et fils, dans l'ordre."""
    nodes, wires = [], []
    for k, (n, p) in enumerate(pairs):
        nodes.append(show(f"o{k}", x, 20 + 40 * k))
        wires.append(wire(900 + k, (n, p), (f"o{k}", "x")))
    return nodes, wires


def test_operateurs_sur_des_matrices(tmp_path):
    """Les blocs de calcul sur des matrices : le code les écrit avec les opérateurs de flrt::Matrix. Un
    entier y devient un flottant ; un vecteur se multiplie à droite d'une matrice ; un nombre ajouté ou
    retranché l'est à chaque élément, comme dans MATLAB."""
    nodes = [
        mat("A", A), mat("B", [[0, 1], [1, 0]], y=80), node("v", "const.f64_array", 20, 140, value=[1, 1]),
        const("k", "f64", 2.5, 20, 200), const("j", "i32", 3, 20, 260),
        node("plus", "num.add", 200, 20), node("moins", "num.sub", 200, 80), node("neg", "num.neg", 200, 140),
        node("prod", "num.mul", 200, 200), node("kA", "num.mul", 200, 260), node("Aj", "num.mul", 200, 320),
        node("div", "num.div", 200, 380), node("Av", "num.mul", 200, 440), node("trois", "num.mul", 200, 500, repeat=2),
        node("somme3", "num.add", 200, 560, repeat=2), node("Ak", "num.add", 200, 620), node("kA2", "num.sub", 200, 680),
    ]
    wires = [
        wire(1, ("A", "out"), ("plus", "x")), wire(2, ("B", "out"), ("plus", "y")),
        wire(3, ("A", "out"), ("moins", "x")), wire(4, ("B", "out"), ("moins", "y")),
        wire(5, ("A", "out"), ("neg", "x")),
        wire(6, ("A", "out"), ("prod", "x")), wire(7, ("B", "out"), ("prod", "y")),
        wire(8, ("k", "out"), ("kA", "x")), wire(9, ("A", "out"), ("kA", "y")),
        wire(10, ("A", "out"), ("Aj", "x")), wire(11, ("j", "out"), ("Aj", "y")),
        wire(12, ("A", "out"), ("div", "x")), wire(13, ("j", "out"), ("div", "y")),
        wire(14, ("A", "out"), ("Av", "x")), wire(15, ("v", "out"), ("Av", "y")),
        wire(16, ("A", "out"), ("trois", "x")), wire(17, ("B", "out"), ("trois", "y")), wire(18, ("k", "out"), ("trois", "y2")),
        wire(19, ("A", "out"), ("somme3", "x")), wire(20, ("B", "out"), ("somme3", "y")), wire(21, ("A", "out"), ("somme3", "y2")),
        wire(22, ("A", "out"), ("Ak", "x")), wire(23, ("k", "out"), ("Ak", "y")),
        wire(24, ("j", "out"), ("kA2", "x")), wire(25, ("A", "out"), ("kA2", "y")),
    ]
    more, links = shown([("plus", "out"), ("moins", "out"), ("neg", "out"), ("prod", "out"), ("kA", "out"), ("Aj", "out"),
                         ("div", "out"), ("Av", "out"), ("trois", "out"), ("somme3", "out"), ("Ak", "out"), ("kA2", "out")])
    code, out, d = run_project(tmp_path, {"Main": (nodes + more, wires + links)})
    assert code == 0, out
    assert program_output(out) == [
        "[[1, 3], [4, 4]]", "[[1, 1], [2, 4]]", "[[-1, -2], [-3, -4]]", "[[2, 1], [4, 3]]", "[[2.5, 5], [7.5, 10]]",
        "[[3, 6], [9, 12]]", "[[0.333333333333333, 0.666666666666667], [1, 1.33333333333333]]", "[3, 7]",
        "[[5, 2.5], [10, 7.5]]", "[[2, 5], [7, 8]]", "[[3.5, 4.5], [5.5, 6.5]]", "[[2, 1], [0, -1]]",
    ]
    cpp = generated(d)
    for line in (
        "    const flrt::Matrix matrix_A{{1.0, 2.0}, {3.0, 4.0}};\n",
        "    const flrt::Matrix add_plus = matrix_A + matrix_B;\n",
        "    const flrt::Matrix sub_moins = matrix_A - matrix_B;\n",
        "    const flrt::Matrix neg_neg = -matrix_A;\n",
        "    const flrt::Matrix mul_prod = matrix_A * matrix_B;\n",
        "    const flrt::Matrix mul_kA = 2.5 * matrix_A;\n",
        "    const flrt::Matrix mul_Aj = matrix_A * static_cast<double>(3);\n",
        "    const flrt::Matrix div_div = matrix_A / static_cast<double>(3);\n",
        "    const std::vector<double> mul_Av = matrix_A * f64_array_v;\n",
        "    const flrt::Matrix mul_trois = matrix_A * matrix_B * 2.5;\n",
        "    const flrt::Matrix add_somme3 = matrix_A + matrix_B + matrix_A;\n",
        "    const flrt::Matrix add_Ak = matrix_A + 2.5;\n",
        "    const flrt::Matrix sub_kA2 = static_cast<double>(3) - matrix_A;\n",
    ):
        assert line in cpp, line
    assert '#include "fl_algebra.h"' in cpp
    strict(d)


def test_des_dimensions_qui_ne_s_accordent_pas(tmp_path):
    """Deux matrices de dimensions différentes : l'erreur −5, que l'opérateur lève sans pouvoir dire de quel
    bloc il vient ; une gestion d'erreur l'attrape. Non attrapée, elle arrête le programme."""
    body = ([mat("A", A), node("I", "alg.identity", 20, 80), node("p", "num.mul", 160, 20), show("s1", 320, 20)],
            [wire(1, ("A", "out"), ("p", "x")), wire(2, ("I", "out"), ("p", "y")), wire(3, ("p", "out"), ("s1", "x"))])
    handler = ([show("s2", 60, 20), show("s3", 60, 80)], [wire(4, ("T", "code"), ("s2", "x")), wire(5, ("T", "message"), ("s3", "x"))])
    t = struct("T", "try", 20, 20, 520, 200, frames=[body, handler, ([], [])])
    code, out, _ = run_project(tmp_path / "a", {"Main": ([t], [])})
    assert code == 0, out
    assert program_output(out) == ["-5", "produit de matrices : 2 × 2 par 3 × 3 (la première doit avoir autant de colonnes que la seconde a de rangées)"]

    nodes = [mat("A", A), node("I", "alg.identity", 20, 80), node("s", "num.add", 160, 20), show("o", 320, 20)]
    wires = [wire(1, ("A", "out"), ("s", "x")), wire(2, ("I", "out"), ("s", "y")), wire(3, ("s", "out"), ("o", "x"))]
    code, out, _ = run_project(tmp_path / "b", {"Main": (nodes, wires)})
    assert code != 0
    assert "Erreur -5 : additionner deux matrices : 2 × 2 et 3 × 3 (il faut les mêmes dimensions)\n" in out


def test_conversions_entre_tableaux_et_matrices(tmp_path):
    """Un tableau à deux dimensions câblé sur une entrée de matrice y est converti (d'entiers aussi) ; une
    matrice câblée sur une entrée de tableau générique aussi, et « Indexer un tableau » en rend une ligne.
    « Tableau en matrice » et « Matrice en tableau » font de même, explicitement."""
    nodes = [
        rd("t", "tab", 20, 20), node("d", "alg.det", 200, 20),
        rd("e", "ent", 20, 80), node("inv", "alg.inverse", 200, 80),
        mat("A", A, y=140), const("i1", "i32", 1, 20, 200), node("ix", "arr.index", 200, 140), node("sz", "arr.size", 200, 200),
        node("ta", "alg.to_array", 200, 260), node("fa", "alg.from_array", 200, 320), node("tr", "alg.transpose", 340, 320),
        wr("w", "tab2", 200, 380), node("p", "prop", 200, 440, **{"class": "mat", "items": ["rows"]}),
    ]
    wires = [
        wire(1, ("t", "out"), ("d", "a")), wire(2, ("e", "out"), ("inv", "a")),
        wire(3, ("A", "out"), ("ix", "a")), wire(4, ("i1", "out"), ("ix", "i")), wire(5, ("A", "out"), ("sz", "a")),
        wire(6, ("A", "out"), ("ta", "m")), wire(7, ("t", "out"), ("fa", "a")), wire(8, ("fa", "out"), ("tr", "a")),
        wire(9, ("A", "out"), ("w", "in")), wire(10, ("t", "out"), ("p", "o")),
    ]
    more, links = shown([("d", "out"), ("inv", "out"), ("ix", "out"), ("sz", "out"), ("ta", "out"), ("tr", "out"), ("p", "rows")])
    variables = [var("tab", "tableau", "f64[][]", "local", [[2, 0], [0, 4]]), var("ent", "entiers", "i32[][]", "local", [[1, 2], [3, 4]]),
                 var("tab2", "copie", "f64[][]", "local", [])]
    code, out, d = run_project(tmp_path, {"Main": (nodes + more, wires + links, variables)})
    assert code == 0, out
    assert program_output(out) == ["8", "[[-2, 1], [1.5, -0.5]]", "[3, 4]", "2", "[[1, 2], [3, 4]]", "[[2, 0], [0, 4]]", "2"]
    cpp = generated(d)
    for text in ("tableau).det(", "flrt::Matrix(tableau)", "flrt::Matrix(flrt::converted<std::vector<std::vector<double>>>(entiers))",
                 "flrt::at(matrix_A.to_array(), 1)", "const std::vector<std::vector<double>> to_array_ta = matrix_A.to_array();",
                 'const flrt::Matrix from_array_fa = flrt::Matrix(tableau, "VI « Main », bloc fa");', "copie = matrix_A.to_array();"):
        assert text in cpp, text
    strict(d)


def test_une_fonction_sur_chaque_element(tmp_path):
    """« Racine carrée » ou « Sinus » d'une matrice : son tableau, converti, élément par élément ; le
    résultat est un tableau, qui redevient une matrice sur une entrée de matrice. « Égal élément par
    élément ? » de même ; « Égal ? » compare deux matrices en entier."""
    nodes = [mat("A", [[4, 9], [16, 25]]), node("r", "num.sqrt", 200, 20), node("d", "alg.det", 360, 20),
             const("k", "f64", 9, 20, 80), node("e", "cmp.eq_each", 200, 80), node("q", "cmp.eq", 200, 140)]
    wires = [wire(1, ("A", "out"), ("r", "x")), wire(2, ("r", "out"), ("d", "a")), wire(3, ("A", "out"), ("e", "x")),
             wire(4, ("k", "out"), ("e", "y")), wire(5, ("A", "out"), ("q", "x")), wire(6, ("A", "out"), ("q", "y"))]
    more, links = shown([("r", "out"), ("d", "out"), ("e", "out"), ("q", "out")])
    code, out, d = run_project(tmp_path, {"Main": (nodes + more, wires + links)})
    assert code == 0, out
    assert program_output(out) == ["[[2, 3], [4, 5]]", "-2", "[[false, true], [false, false]]", "true"]
    cpp = generated(d)
    assert "flrt::map_n([](double e0) -> double { return std::sqrt(e0); }, matrix_A.to_array());" in cpp
    assert "flrt::Matrix(sqrt_r).det(" in cpp
    strict(d)


def test_un_tableau_qui_n_est_pas_une_matrice(tmp_path):
    """Un tableau aux rangées de longueurs différentes ne devient pas une matrice : l'erreur −5, qui dit d'où
    elle vient quand « Tableau en matrice » la lève."""
    nodes = [rd("t", "tab", 20, 20), node("fa", "alg.from_array", 200, 20), show("o", 400, 20)]
    wires = [wire(1, ("t", "out"), ("fa", "a")), wire(2, ("fa", "out"), ("o", "x"))]
    code, out, _ = run_project(tmp_path, {"Main": (nodes, wires, [var("tab", "tableau", "f64[][]", "local", [[1, 2], [3]])])})
    assert code != 0
    assert ("Erreur -5 : tableau en matrice : les rangées de la matrice n'ont pas toutes la même longueur "
            "(la rangée 1 a 1 élément, la rangée 0 en a 2) (VI « Main », bloc fa)\n") in out


def test_ce_qui_est_refuse(tmp_path):
    """Une matrice et un tableau additionnés, un complexe, un bloc qui ne calcule pas élément par élément,
    un tableau de matrices, une division par une matrice, un vecteur à gauche, une boucle qui indexerait
    une matrice : une erreur chacun, avant de compiler, qui dit quoi faire."""
    loop = struct("L", "for", 200, 600, 200, 120, tunnels=[("t1", "in", 40, "index"), ("t2", "out", 40, "index")],
                  frames=[([], [wire(50, ("L", "t1"), ("L", "t2"))])])
    nodes = [
        mat("A", A), const("k", "f64", 2, 20, 80), node("z", "const.c64", 20, 140, value=[1, 1]), node("v", "const.f64_array", 20, 200, value=[1, 1]),
        node("plus", "num.add", 200, 20), node("cz", "num.mul", 200, 80), node("qr", "num.quotrem", 200, 140), node("b", "arr.build", 200, 200, repeat=2),
        node("div", "num.div", 200, 260), node("vA", "num.mul", 200, 320), loop,
    ]
    wires = [
        wire(1, ("A", "out"), ("plus", "x")), wire(2, ("v", "out"), ("plus", "y")),
        wire(3, ("A", "out"), ("cz", "x")), wire(4, ("z", "out"), ("cz", "y")),
        wire(5, ("A", "out"), ("qr", "x")), wire(13, ("k", "out"), ("qr", "y")),
        wire(6, ("A", "out"), ("b", "e")), wire(7, ("A", "out"), ("b", "e2")),
        wire(8, ("k", "out"), ("div", "x")), wire(9, ("A", "out"), ("div", "y")),
        wire(10, ("v", "out"), ("vA", "x")), wire(11, ("A", "out"), ("vA", "y")),
        wire(12, ("A", "out"), ("L", "t1")),
    ]
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1
    for message in (
        "« Additionner » une matrice et un tableau : il faut deux matrices de mêmes dimensions, ou une matrice et un nombre. "
        "Pour un calcul élément par élément, convertissez la matrice en tableau (« Matrice en tableau »).",
        "« Multiplier » calcule ici sur des matrices : l'entrée « y » de « Multiplier » reçoit complexe (CDB), et il n'y a pas de matrice de complexes.",
        "« Quotient et reste » ne s'applique pas à une matrice. Pour un calcul sur chacun de ses éléments, convertissez-la en tableau (« Matrice en tableau »).",
        "Une matrice ne forme pas de tableau : « Construire un tableau » en ferait un tableau de matrices.",
        "« Diviser » ne divise une matrice que par un nombre : x doit être la matrice.",
        "« Multiplier » : un vecteur se multiplie à droite d'une matrice (A × v), pas à gauche.",
        "Un tunnel d'entrée indexé de la boucle For reçoit une matrice : convertissez-la en tableau (« Matrice en tableau ») pour en "
        "parcourir les lignes, ou désactivez l'indexation du tunnel.",
    ):
        assert message in out, message


def test_noeuds_de_proprietes(tmp_path):
    """Les propriétés d'une matrice et d'un complexe, une sortie chacune, écrites comme à la main ; un
    tableau à deux dimensions câblé sur le nœud d'une matrice y est converti."""
    nodes = [
        mat("A", [[4, 7], [2, 6]]), node("z", "const.c64", 20, 80, value=[3, -4]),
        prop("p", "mat", ["rows", "cols", "square", "trace", "det"]), prop("q", "c64", ["re", "im", "modulus", "arg"], y=200),
        rd("t", "tab", 20, 300), prop("r", "mat", ["cols"], y=300),
    ]
    wires = [wire(1, ("A", "out"), ("p", "o")), wire(2, ("z", "out"), ("q", "o")), wire(3, ("t", "out"), ("r", "o"))]
    more, links = shown([("p", "rows"), ("p", "cols"), ("p", "square"), ("p", "trace"), ("p", "det"),
                         ("q", "re"), ("q", "im"), ("q", "modulus"), ("q", "arg"), ("r", "cols")])
    variables = [var("tab", "tableau", "f64[][]", "local", [[1, 2, 3]])]
    code, out, d = run_project(tmp_path, {"Main": (nodes + more, wires + links, variables)})
    assert code == 0, out
    assert program_output(out) == ["2", "2", "true", "10", "10", "3", "-4", "5", "-0.927295218001612", "3"]
    cpp = generated(d)
    for line in (
        "    // Propriétés d'une matrice [p]\n"
        "    const int32_t rows_p = matrix_A.rows();\n"
        "    const int32_t cols_p = matrix_A.cols();\n"
        "    const bool square_p = matrix_A.is_square();\n"
        '    const double trace_p = matrix_A.trace("VI « Main », bloc p");\n'
        '    const double det_p = matrix_A.det("VI « Main », bloc p");\n',
        "    // Propriétés d'un complexe [q]\n"
        "    const double re_q = flrt::Complex(3.0, -4.0).real();\n"
        "    const double im_q = flrt::Complex(3.0, -4.0).imag();\n"
        "    const double modulus_q = std::abs(flrt::Complex(3.0, -4.0));\n"
        "    const double arg_q = std::arg(flrt::Complex(3.0, -4.0));\n",
        "    const int32_t cols_r = flrt::Matrix(tableau).cols();\n",
    ):
        assert line in cpp, line
    strict(d)


def test_noeuds_de_methodes(tmp_path):
    """Les méthodes d'une matrice et d'un complexe : leurs entrées après la valeur, leur sortie."""
    nodes = [
        mat("A", [[4, 7], [2, 6]]), node("b", "const.f64_array", 20, 80, value=[1, 2]), const("i", "i32", 1, 20, 140),
        const("j", "i32", 0, 20, 200), node("z", "const.c64", 20, 260, value=[3, -4]), const("n", "f64", 2, 20, 320),
        method("tp", "mat", "transpose"), method("iv", "mat", "inverse", y=60), method("so", "mat", "solve", y=100),
        method("el", "mat", "element", y=140), method("rw", "mat", "row", y=180), method("cl", "mat", "col", y=220),
        method("ar", "mat", "to_array", y=260), method("cj", "c64", "conj", y=300), method("pw", "c64", "pow", y=340),
    ]
    wires = [wire(k + 1, ("A", "out"), (m, "o")) for k, m in enumerate(["tp", "iv", "so", "el", "rw", "cl", "ar"])]
    wires += [wire(20, ("b", "out"), ("so", "b")), wire(21, ("i", "out"), ("el", "i")), wire(22, ("j", "out"), ("el", "j")),
              wire(23, ("i", "out"), ("rw", "i")), wire(24, ("j", "out"), ("cl", "j")), wire(25, ("z", "out"), ("cj", "o")),
              wire(26, ("z", "out"), ("pw", "o")), wire(27, ("n", "out"), ("pw", "n"))]
    more, links = shown([(m, "out") for m in ["tp", "iv", "so", "el", "rw", "cl", "ar", "cj", "pw"]])
    code, out, d = run_project(tmp_path, {"Main": (nodes + more, wires + links)})
    assert code == 0, out
    assert program_output(out) == ["[[4, 2], [7, 6]]", "[[0.6, -0.7], [-0.2, 0.4]]", "[-0.8, 0.6]", "2", "[2, 6]", "[4, 2]",
                                   "[[4, 7], [2, 6]]", "3+4i", "-7-24i"]
    cpp = generated(d)
    for line in (
        "    const flrt::Matrix transpose_tp = matrix_A.transposed();\n",
        '    const flrt::Matrix inverse_iv = matrix_A.inverse("VI « Main », bloc iv");\n',
        '    const std::vector<double> solve_so = matrix_A.solve(f64_array_b, "VI « Main », bloc so");\n',
        "    const double element_el = matrix_A(1, 0);\n",
        "    const std::vector<double> row_rw = matrix_A.row(1);\n",
        "    const flrt::Complex conj_cj = std::conj(flrt::Complex(3.0, -4.0));\n",
        "    const flrt::Complex pow_pw = std::pow(flrt::Complex(3.0, -4.0), 2.0);\n",
    ):
        assert line in cpp, line
    strict(d)


def test_ce_que_les_noeuds_refusent(tmp_path):
    """Une propriété ou une méthode qui n'existe pas, deux fois la même propriété, un nœud sans propriété,
    un type de valeur inconnu, un complexe sur le nœud d'une matrice."""
    nodes = [
        mat("A", A), node("z", "const.c64", 20, 80, value=[1, 1]),
        prop("p1", "mat", ["rows", "taille"]), prop("p2", "mat", ["rows", "rows"], y=60), prop("p3", "mat", [], y=100),
        prop("p4", "string", ["rows"], y=140), method("m1", "mat", "racine", y=180), method("m2", "mat", "", y=220),
        prop("p5", "mat", ["rows"], y=260),
    ]
    wires = [wire(1, ("A", "out"), ("p1", "o")), wire(2, ("A", "out"), ("p2", "o")), wire(3, ("A", "out"), ("p3", "o")),
             wire(4, ("A", "out"), ("m1", "o")), wire(5, ("A", "out"), ("m2", "o")), wire(6, ("z", "out"), ("p5", "o"))]
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1
    for message in (
        "erreur [Main / p1] : « taille » n'est pas une propriété d'une matrice.",
        "erreur [Main / p2] : La propriété « Lignes » figure deux fois sur ce nœud.",
        "erreur [Main / p3] : Ce nœud de propriétés n'en montre aucune : choisissez-en une.",
        "erreur [Main / p4] : Ce nœud de propriétés ne désigne aucun type de valeur qui en ait (« string ») : une matrice ou un complexe.",
        "erreur [Main / m1] : « racine » n'est pas une méthode d'une matrice.",
        "erreur [Main / m2] : Ce nœud de méthode n'en désigne aucune : choisissez-en une.",
        "erreur [Main / p5] : Types incompatibles sur l'entrée « matrice » de « Propriétés d'une matrice » : attendu matrice (DBL), reçu complexe (CDB).",
    ):
        assert message in out, message


def test_sous_vi_globales_et_vi_principal(tmp_path):
    """Une matrice passe à un sous-VI par référence constante et en revient par sa sortie ; l'en-tête du VI
    la déclare seulement. Une globale constante et une globale variable ; le VI principal en reçoit une,
    qu'il prend de sa valeur initiale, et en rend une, affichée. Avec des complexes dans le même projet."""
    sub = ([rd("a", "m", 20, 20), method("t", "mat", "transpose", 160, 20), wr("b", "mt", 320, 20)],
           [wire(1, ("a", "out"), ("t", "o")), wire(2, ("t", "out"), ("b", "in"))],
           [var("m", "matrice", "mat", "in", [[1, 0], [0, 1]]), var("mt", "transposée", "mat", "out", [])])
    main = ([rd("e", "ent", 20, 20), node("s", "subvi", 160, 20, vi="Transposer"), rd("g", "G1", 20, 100), node("p", "num.mul", 300, 60),
             wr("r", "res", 460, 60), rd("h", "G2", 20, 160), show("o", 300, 160), node("z", "const.c64", 20, 220, value=[0, 1]), show("o2", 300, 220)],
            [wire(1, ("e", "out"), ("s", "m")), wire(2, ("s", "mt"), ("p", "x")), wire(3, ("g", "out"), ("p", "y")), wire(4, ("p", "out"), ("r", "in")),
             wire(5, ("h", "out"), ("o", "x")), wire(6, ("z", "out"), ("o2", "x"))],
            [var("ent", "entrée", "mat", "in", [[1, 2], [3, 4]]), var("res", "résultat", "mat", "out", [])])
    globals_ = [{"id": "G1", "name": "gain", "type": "mat", "default": [[2, 0], [0, 2]], "const": True},
                {"id": "G2", "name": "réglage", "type": "mat", "default": [[5]]}]
    code, out, d = run_project(tmp_path, {"Main": main, "Transposer": sub}, globals=globals_)
    assert code == 0, out
    assert program_output(out) == ["[[5]]", "0+1i", "résultat = [[2, 6], [4, 8]]"]
    gen = os.path.join(d, "build", "gen")
    read = lambda name: open(os.path.join(gen, name), encoding="utf-8").read()   # noqa: E731
    header = read("vi_Transposer.h")
    assert "namespace flrt { class Matrix; }" in header and "fl_algebra.h" not in header
    assert "void vi_Transposer(const flrt::Matrix& matrice, flrt::Matrix& transposee);" in header
    globals_h = read("fl_globals.h")
    assert '#include "fl_algebra.h"' in globals_h
    assert "inline const flrt::Matrix gain{{2.0, 0.0}, {0.0, 2.0}};" in globals_h
    assert "extern flrt::Matrix reglage;" in globals_h
    assert "flrt::Matrix reglage{{5.0}};" in read("fl_globals.cpp")
    main_cpp = read("main.cpp")
    assert '#include "fl_runtime.h"\n#include "fl_algebra.h"\n' in main_cpp
    assert "    const flrt::Matrix entree{{1.0, 2.0}, {3.0, 4.0}};\n" in main_cpp
    assert "    flrt::Matrix resultat{};\n" in main_cpp
    for name in ("vi_Main.cpp", "vi_Transposer.cpp", "main.cpp"):
        text = read(name)
        assert text.index("#define FLRT_COMPLEX") < text.index('#include "fl_runtime.h"') < text.index('#include "fl_algebra.h"'), name
    strict(d)


def test_valeurs_de_matrice_refusees(tmp_path):
    """Une variable ou une globale de type matrice dont la valeur initiale a des lignes de longueurs
    différentes : une erreur avant de compiler."""
    nodes = [rd("a", "m", 20, 20), show("o", 200, 20), rd("g", "G1", 20, 80), show("o2", 200, 80)]
    wires = [wire(1, ("a", "out"), ("o", "x")), wire(2, ("g", "out"), ("o2", "x"))]
    code, out = check(tmp_path, {"Main": (nodes, wires, [var("m", "mesures", "mat", "local", [[1, 2], [3]])])},
                      globals=[{"id": "G1", "name": "gain", "type": "mat", "default": [[1], [2, 3]]}])
    assert code == 1
    assert "La valeur initiale de la variable « mesures » n'est pas une matrice : ses lignes doivent avoir la même longueur." in out
    assert "La valeur initiale de la variable globale « gain » n'est pas une matrice : ses lignes doivent avoir la même longueur." in out
