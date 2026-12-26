"""Structures qui règlent l'exécution : séquence, condition à plusieurs cas, structure de
désactivation, boucle While « continuer si vrai ».

    python3 -m pytest tests/test_execution.py
"""
import json
import os

from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def frame(nodes, wires=(), **attrs):
    """Cadre d'une structure, avec ses attributs éventuels (values, default, w)."""
    return (list(nodes), list(wires), attrs)


# --- séquence -------------------------------------------------------------------------------------

def sequence_et_variable():
    """Trois cadres. Sur la feuille, le troisième est à gauche du premier : sans séquence, la position
    ferait lire x avant qu'il soit écrit."""
    seq = struct("n1", "sequence", 40, 40, 600, 160, frames=[
        frame([const("n2", "i32", 1, 420, 40), wr("n3", "v1", 500, 40)], [wire(10, ("n2", "out"), ("n3", "in"))], w=200),
        frame([rd("n4", "v1", 220, 40), show("n5", 300, 40), const("n6", "i32", 2, 220, 100), wr("n7", "v1", 320, 100)],
              [wire(11, ("n4", "out"), ("n5", "x")), wire(12, ("n6", "out"), ("n7", "in"))], w=200),
        frame([rd("n8", "v1", 20, 40), show("n9", 100, 40)], [wire(13, ("n8", "out"), ("n9", "x"))], w=200),
    ])
    return ([seq], [], [var("v1", "x")])


def test_la_sequence_fixe_l_ordre(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": sequence_et_variable()})
    assert code == 0, out
    assert program_output(out) == ["1", "2"]
    cpp = generated(d)
    assert cpp.split("// Séquence [n1]\n")[1] == (
        "    {   // cadre 1\n"
        "        // Écriture de « x » [n3]\n"
        "        x = 1;\n"
        "    }\n"
        "    {   // cadre 2\n"
        "        // Afficher [n5]\n"
        "        flrt::print(x);\n"
        "\n"
        "        // Écriture de « x » [n7]\n"
        "        x = 2;\n"
        "    }\n"
        "    {   // cadre 3\n"
        "        // Afficher [n9]\n"
        "        flrt::print(x);\n"
        "    }\n"
        "}\n")
    strict(d)


def test_tunnels_d_une_sequence(tmp_path):
    """Un tunnel d'entrée se lit de tous les cadres ; un tunnel de sortie reçoit sa valeur d'un seul."""
    seq = struct("n2", "sequence", 160, 20, 420, 140, tunnels=[("t1", "in", 40), ("t2", "out", 40), ("t3", "out", 90)], frames=[
        frame([node("n3", "num.inc", 40, 30)], [wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n3", "out"), ("n2", "t3"))], w=140),
        frame([]),
        frame([node("n4", "num.mul", 300, 30)], [wire(12, ("n2", "t1"), ("n4", "x")), wire(13, ("n2", "t1"), ("n4", "y")), wire(14, ("n4", "out"), ("n2", "t2"))], w=140),
    ])
    main = ([rd("n1", "v1", 20, 50), seq, wr("n5", "v2", 640, 50), wr("n6", "v3", 640, 100)],
            [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n5", "in")), wire(3, ("n2", "t3"), ("n6", "in"))],
            [var("v1", "a", "f64", "in", 3), var("v2", "carré", scope="out"), var("v3", "suivant", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["carré = 9", "suivant = 4"]
    cpp = generated(d)
    # Le cadre vide ne laisse aucune trace ; une sortie écrite après une séquence l'est à coup sûr.
    assert "cadre 2" not in cpp and "Valeur initiale des sorties" not in cpp
    assert "    double tunnel_n2_t2{};   // tunnel de sortie\n" in cpp and "        tunnel_n2_t3 = inc_n3;\n" in cpp
    strict(d)

    # Écrire une sortie dans un cadre de séquence n'a rien de conditionnel.
    seq = struct("n1", "sequence", 40, 40, 300, 120, frames=[
        frame([const("n2", "f64", 2.5, 20, 40), wr("n3", "v1", 120, 40)], [wire(10, ("n2", "out"), ("n3", "in"))]), frame([])])
    code, out, d = run_project(tmp_path, {"Main": ([seq], [], [var("v1", "gain", scope="out")])}, name="Sure")
    assert code == 0 and program_output(out) == ["gain = 2.5"]
    assert "Valeur initiale des sorties" not in generated(d)

    # Une séquence dont aucun cadre ne fait rien n'apparaît pas dans le code.
    vide = struct("n1", "sequence", 40, 40, 300, 120, frames=[frame([]), frame([node("n9", "comment", 10, 10, text="plus tard")])])
    code, out, d = run_project(tmp_path, {"Main": ([vide, const("n2", "i32", 7, 400, 40), show("n3", 480, 40)], [wire(1, ("n2", "out"), ("n3", "x"))])}, name="Vide")
    assert code == 0 and program_output(out) == ["7"]
    assert "Séquence" not in generated(d)


def test_sequence_dans_une_boucle_et_boucle_dans_une_sequence(tmp_path):
    """total = total + i, puis total = total * 2, à chaque tour ; puis une boucle dans le second cadre d'une séquence."""
    inner = struct("n2", "sequence", 40, 30, 420, 130, tunnels=[("t1", "in", 40)], frames=[
        frame([rd("n3", "v1", 20, 50), node("n4", "num.add", 110, 40), wr("n5", "v1", 190, 50)],
              [wire(10, ("n3", "out"), ("n4", "x")), wire(11, ("n2", "t1"), ("n4", "y")), wire(12, ("n4", "out"), ("n5", "in"))], w=260),
        frame([rd("n6", "v1", 280, 50), const("n7", "i32", 2, 280, 90), node("n8", "num.mul", 340, 50), wr("n9", "v1", 400, 60)],
              [wire(13, ("n6", "out"), ("n8", "x")), wire(14, ("n7", "out"), ("n8", "y")), wire(15, ("n8", "out"), ("n9", "in"))], w=160),
    ])
    loop = struct("n1", "for", 120, 20, 520, 200, frames=[([inner], [wire(20, ("n1", "i"), ("n2", "t1"))])])
    tail = struct("n20", "sequence", 700, 20, 400, 200, frames=[
        frame([rd("n21", "v1", 20, 40), show("n22", 100, 40)], [wire(30, ("n21", "out"), ("n22", "x"))], w=180),
        frame([struct("n23", "for", 200, 30, 180, 120, frames=[([rd("n24", "v1", 20, 40), node("n25", "num.inc", 80, 40), wr("n26", "v1", 130, 40)],
                                                                 [wire(31, ("n24", "out"), ("n25", "x")), wire(32, ("n25", "out"), ("n26", "in"))])]),
               const("n27", "i32", 3, 200, 160)], [wire(33, ("n27", "out"), ("n23", "n"))], w=220),
    ])
    main = ([const("n10", "i32", 3, 40, 50), loop, tail, rd("n30", "v1", 1140, 40), wr("n31", "v2", 1220, 40)],
            [wire(1, ("n10", "out"), ("n1", "n")), wire(2, ("n30", "out"), ("n31", "in"))],
            [var("v1", "total", "i32"), var("v2", "résultat", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    # ((0 + 0) * 2 + 1) * 2 + 2) * 2 = 8 ; affiché, puis incrémenté trois fois.
    assert program_output(out) == ["8", "résultat = 11"]
    strict(d)


def test_erreurs_d_une_sequence(tmp_path):
    seq = struct("n1", "sequence", 40, 40, 400, 140, tunnels=[("t1", "out", 40), ("t2", "shift", 80), ("t3", "in", 100, "index"), ("t4", "out", 110)], frames=[
        frame([const("n2", "i32", 1, 20, 30), node("n3", "num.inc", 100, 30)], [wire(10, ("n2", "out"), ("n1", "t1")), wire(11, ("n2", "out"), ("n3", "x"))]),
        frame([const("n4", "i32", 2, 220, 30), node("n5", "num.inc", 300, 90)], [wire(12, ("n4", "out"), ("n1", "t1")), wire(13, ("n3", "out"), ("n5", "x"))]),
    ])
    code, out = check(tmp_path, {"Main": ([seq, show("n6", 500, 60), show("n7", 500, 120)], [wire(1, ("n1", "t1"), ("n6", "x")), wire(2, ("n1", "t4"), ("n7", "x"))])})
    assert code == 1
    assert "Un tunnel de sortie de la séquence est câblé dans plusieurs cadres : un seul lui donne sa valeur." in out
    assert "Un tunnel de sortie de la séquence n'est pas câblé à l'intérieur." in out
    assert "Un registre à décalage n'a de sens que sur une boucle." in out
    assert "Un tunnel de la séquence est indexé : l'indexation n'a de sens que sur une boucle." in out
    # Un fil ne relie pas directement deux blocs de deux cadres : il lui faut un passage (ou une variable).
    assert "Fil relié à un bloc situé dans un autre cadre" in out


def passage():
    """Trois cadres : le premier calcule a + 1 et le confie à un passage, le deuxième l'affiche, le
    troisième le lit dans une boucle. Sur la feuille, les cadres sont dans le désordre : seul leur
    rang compte."""
    loop = struct("n8", "for", 20, 30, 160, 100, tunnels=[("t1", "in", 40)], frames=[
        ([node("n9", "num.mul", 40, 30), show("n10", 100, 30)],
         [wire(30, ("n8", "t1"), ("n9", "x")), wire(31, ("n8", "i"), ("n9", "y")), wire(32, ("n9", "out"), ("n10", "x"))])])
    seq = struct("n1", "sequence", 160, 20, 600, 160, tunnels=[("t1", "in", 40), ("t2", "pass", 60), ("t3", "out", 100)], frames=[
        frame([node("n3", "num.inc", 440, 30)], [wire(10, ("n1", "t1"), ("n3", "x")), wire(11, ("n3", "out"), ("n1", "t2"))], w=200),
        frame([show("n4", 240, 30), node("n5", "num.add", 240, 90)],
              [wire(12, ("n1", "t2"), ("n4", "x")), wire(13, ("n1", "t2"), ("n5", "x")), wire(14, ("n1", "t1"), ("n5", "y")), wire(15, ("n5", "out"), ("n1", "t3"))], w=200),
        frame([loop, const("n7", "i32", 3, 20, 140)], [wire(16, ("n1", "t2"), ("n8", "t1")), wire(17, ("n7", "out"), ("n8", "n"))], w=200),
    ])
    return ([rd("n2", "v1", 20, 60), seq, wr("n11", "v2", 800, 120)],
            [wire(1, ("n2", "out"), ("n1", "t1")), wire(2, ("n1", "t3"), ("n11", "in"))],
            [var("v1", "a", "i32", "in", 4), var("v2", "somme", scope="out")])


def test_fil_d_un_cadre_a_un_cadre_suivant(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": passage()})
    assert code == 0, out
    assert program_output(out) == ["5", "0", "5", "10", "somme = 9"]
    assert run_exe(d, "--a=1")[1].splitlines() == ["2", "0", "2", "4", "somme = 3"]
    cpp = generated(d)
    # Le passage est une variable déclarée avant le premier cadre : elle survit au bloc qui l'écrit.
    # (Le format du fichier, 6, est contrôlé par test_formats_5_et_6.)
    assert cpp.split("// Séquence [n1]\n")[1].split("    {   // cadre 3\n")[0] == (
        "    int32_t tunnel_n1_t3{};   // tunnel de sortie\n"
        "    int32_t passage_n1_t2{};   // passage vers les cadres suivants\n"
        "    {   // cadre 1\n"
        "        // Incrémenter [n3]\n"
        "        const int32_t inc_n3 = a + 1;\n"
        "\n"
        "        passage_n1_t2 = inc_n3;\n"
        "    }\n"
        "    {   // cadre 2\n"
        "        // Afficher [n4]\n"
        "        flrt::print(passage_n1_t2);\n"
        "\n"
        "        // Additionner [n5]\n"
        "        const int32_t add_n5 = passage_n1_t2 + a;\n"
        "\n"
        "        tunnel_n1_t3 = add_n5;\n"
        "    }\n")
    assert "            const int32_t mul_n9 = passage_n1_t2 * i_n8;\n" in cpp
    strict(d)

    # Une variable lue dans un cadre et confiée à un passage : c'est sa valeur de ce moment-là qui passe,
    # quoi qu'on y écrive ensuite. Dans une boucle, le passage reprend une valeur à chaque tour.
    seq = struct("n2", "sequence", 40, 30, 400, 120, tunnels=[("t1", "pass", 40)], frames=[
        frame([rd("n3", "v1", 20, 30), const("n4", "i32", 10, 20, 80), node("n12", "num.mul", 80, 70), wr("n5", "v1", 140, 80)],
              [wire(10, ("n3", "out"), ("n2", "t1")), wire(11, ("n3", "out"), ("n12", "x")), wire(12, ("n4", "out"), ("n12", "y")), wire(13, ("n12", "out"), ("n5", "in"))], w=200),
        frame([show("n6", 240, 30), rd("n7", "v1", 240, 80), show("n8", 320, 80)], [wire(14, ("n2", "t1"), ("n6", "x")), wire(15, ("n7", "out"), ("n8", "x"))], w=200),
    ])
    loop = struct("n1", "for", 100, 20, 480, 180, frames=[([seq], [])])
    main = ([const("n10", "i32", 2, 20, 40), loop], [wire(1, ("n10", "out"), ("n1", "n"))], [var("v1", "x", "i32", default=3)])
    code, out, d = run_project(tmp_path / "copie", {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["3", "30", "30", "300"]
    # La lecture prend copie de x, écrit avant la fin du cadre : c'est cette copie que le passage reçoit.
    assert "            const int32_t x_n3 = x;\n" in generated(d) and "            passage_n2_t1 = x_n3;\n" in generated(d)
    strict(d)

    # Un passage que rien ne lit n'est pas généré.
    seq = struct("n1", "sequence", 40, 40, 400, 120, tunnels=[("t1", "pass", 40)], frames=[
        frame([const("n2", "i32", 1, 20, 30), show("n3", 100, 30)], [wire(10, ("n2", "out"), ("n1", "t1")), wire(11, ("n2", "out"), ("n3", "x"))], w=200), frame([], w=200)])
    code, out, d = run_project(tmp_path / "seul", {"Main": ([seq], [])})
    assert code == 0 and program_output(out) == ["1"], out
    assert "passage" not in generated(d)
    strict(d)


def test_valeur_que_rien_ne_lit(tmp_path):
    """Une valeur câblée seulement vers un tunnel ou un passage que rien ne lit est calculée, puis ne
    sert à rien : le code généré le dit au compilateur, qui ne signale rien."""
    # Tunnel de sortie que rien ne lit dehors.
    seq = struct("n1", "sequence", 40, 40, 300, 120, tunnels=[("t1", "out", 40)], frames=[
        frame([rd("n2", "v1", 20, 30), node("n3", "num.inc", 100, 30)], [wire(10, ("n2", "out"), ("n3", "x")), wire(11, ("n3", "out"), ("n1", "t1"))]), frame([])])
    code, out, d = run_project(tmp_path / "tunnel", {"Main": ([seq], [], [var("v1", "x", "i32", "in", 1)])})
    assert code == 0, out
    assert "        [[maybe_unused]] const int32_t inc_n3 = x + 1;\n" in generated(d)
    strict(d)

    # Passage écrit, que personne ne lit encore : il n'est pas généré, et sa valeur ne sert à rien.
    seq = struct("n1", "sequence", 40, 40, 400, 120, tunnels=[("t1", "pass", 40)], frames=[
        frame([rd("n2", "v1", 20, 30), node("n3", "num.inc", 100, 30)], [wire(10, ("n2", "out"), ("n3", "x")), wire(11, ("n3", "out"), ("n1", "t1"))], w=200),
        frame([], w=200)])
    code, out, d = run_project(tmp_path / "passage", {"Main": ([seq], [], [var("v1", "x", "i32", "in", 1)])})
    assert code == 0, out
    cpp = generated(d)
    assert "        [[maybe_unused]] const int32_t inc_n3 = x + 1;\n" in cpp and "passage" not in cpp
    strict(d)

    # Passage lu seulement par un tunnel de sortie que rien ne lit : il reçoit sa valeur, pour rien.
    # De même la valeur entrée dans une boucle qui ne la mène qu'à un tunnel que rien ne lit.
    loop = struct("n5", "for", 240, 20, 140, 90, tunnels=[("t1", "in", 30), ("t2", "out", 30)], frames=[([], [wire(30, ("n5", "t1"), ("n5", "t2"))])])
    seq = struct("n1", "sequence", 40, 40, 500, 140, tunnels=[("t1", "pass", 40), ("t2", "out", 40), ("t3", "pass", 90)], frames=[
        frame([rd("n2", "v1", 20, 30), node("n3", "num.inc", 100, 30), node("n4", "num.mul", 100, 80)],
              [wire(10, ("n2", "out"), ("n3", "x")), wire(11, ("n3", "out"), ("n1", "t1")),
               wire(12, ("n2", "out"), ("n4", "x")), wire(13, ("n2", "out"), ("n4", "y")), wire(14, ("n4", "out"), ("n1", "t3"))], w=200),
        frame([loop, const("n6", "i32", 2, 220, 120)], [wire(20, ("n1", "t1"), ("n1", "t2")), wire(21, ("n1", "t3"), ("n5", "t1")), wire(22, ("n6", "out"), ("n5", "n"))], w=300)])
    code, out, d = run_project(tmp_path / "chaine", {"Main": ([seq], [], [var("v1", "x", "i32", "in", 1)])})
    assert code == 0, out
    cpp = generated(d)
    assert "    [[maybe_unused]] int32_t passage_n1_t1{};   // passage vers les cadres suivants\n" in cpp
    assert "        passage_n1_t1 = inc_n3;\n" in cpp
    assert "    [[maybe_unused]] int32_t passage_n1_t3{};   // passage vers les cadres suivants\n" in cpp
    strict(d)

    # Ce qui se lit n'est pas marqué.
    code, out, d = run_project(tmp_path / "lu", {"Main": passage()})
    assert code == 0 and "maybe_unused" not in generated(d), out


def test_passages_mal_cables(tmp_path):
    def errors(frames, tunnels=(("t1", "pass", 40),), typ="sequence", k=[0]):
        k[0] += 1
        box = struct("n1", typ, 40, 40, 600, 140, tunnels=list(tunnels), frames=frames)
        code, out = check(tmp_path / str(k[0]), {"Main": ([box], [])})
        assert code == 1, out
        return out

    give = lambda nid, x: frame([const(nid, "i32", 1, x, 30)], [wire(int(nid[1:]) + 10, (nid, "out"), ("n1", "t1"))], w=200)
    take = lambda nid, x: frame([show(nid, x, 30)], [wire(int(nid[1:]) + 10, ("n1", "t1"), (nid, "x"))], w=200)
    out = errors([give("n2", 20), take("n3", 220), give("n4", 420)])
    assert "Un passage de la séquence est câblé dans plusieurs cadres : un seul lui donne sa valeur." in out
    out = errors([take("n2", 20), give("n3", 220), take("n4", 420)])
    assert "Un passage de la séquence est lu dans le cadre 1, avant le cadre 2 qui lui donne sa valeur : un fil ne remonte pas vers un cadre précédent." in out
    out = errors([take("n2", 20), frame([], w=200), take("n4", 420)])
    assert "Un passage de la séquence est lu sans qu'aucun cadre lui donne sa valeur." in out
    both = frame([const("n2", "i32", 1, 20, 30), show("n3", 100, 80)], [wire(10, ("n2", "out"), ("n1", "t1")), wire(11, ("n1", "t1"), ("n3", "x"))], w=200)
    out = errors([both, frame([], w=200)])
    assert "Un passage de la séquence est lu dans le cadre 1, celui-là même qui lui donne sa valeur : il ne se lit que dans les cadres suivants." in out
    # Un passage n'a pas de face extérieure, et n'existe que sur une séquence.
    box = struct("n1", "sequence", 40, 40, 400, 140, tunnels=[("t1", "pass", 40)], frames=[give("n2", 20), frame([], w=200)])
    code, out = check(tmp_path / "dehors", {"Main": ([box, show("n9", 600, 40)], [wire(1, ("n1", "t1"), ("n9", "x"))])})
    assert code == 1 and "Fil relié à une sortie qui n'existe pas (ou plus) sur ce bloc." in out
    out = errors([([const("n2", "i32", 1, 20, 30), const("n3", "bool", True, 20, 80)], [wire(10, ("n2", "out"), ("n1", "t1")), wire(11, ("n3", "out"), ("n1", "stop"))])], typ="while")
    assert "Un passage d'un cadre à l'autre n'a de sens que sur une séquence." in out
    out = errors([([], []), ([], [])], typ="case")
    assert "Un passage d'un cadre à l'autre n'a de sens que sur une séquence." in out
    # Le type est celui de ce que le passage reçoit : il se propage aux cadres suivants.
    seq = [frame([const("n2", "string", "abc", 20, 30)], [wire(10, ("n2", "out"), ("n1", "t1"))], w=200),
           frame([node("n3", "num.inc", 220, 30)], [wire(11, ("n1", "t1"), ("n3", "x"))], w=200)]
    out = errors(seq)
    assert "Types incompatibles" in out and "reçu chaîne" in out


# --- condition à plusieurs cas --------------------------------------------------------------------

def aiguillage(selector, cases, kind="string"):
    """Condition dont chaque cas affiche et renvoie un libellé. cases : [(attributs du cadre, libellé)]."""
    frames = []
    for k, (attrs, label) in enumerate(cases):
        c, p = f"n{10 + 2 * k}", f"n{11 + 2 * k}"
        frames.append(frame([const(c, "string", label, 30, 30), show(p, 130, 30)],
                            [wire(20 + 2 * k, (c, "out"), (p, "x")), wire(21 + 2 * k, (c, "out"), ("n2", "t1"))], **attrs))
    case = struct("n2", "case", 160, 20, 300, 120, tunnels=[("t1", "out", 60)], frames=frames)
    return ([selector, case, wr("n3", "v2", 520, 70)], [wire(1, (selector["id"], "out"), ("n2", "sel")), wire(2, ("n2", "t1"), ("n3", "in"))])


def test_condition_sur_un_entier(tmp_path):
    cases = [({"values": [0]}, "zéro"), ({"values": [1, 2, -3]}, "petit"), ({"values": [-2147483648], "default": True}, "autre")]
    nodes, wires = aiguillage(rd("n1", "v1", 20, 40), cases)
    main = (nodes, wires, [var("v1", "code", "i32", "in", 2), var("v2", "libellé", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["petit", "libellé = petit"]
    for arg, wanted in (("0", "zéro"), ("1", "petit"), ("-3", "petit"), ("7", "autre"), ("-2147483648", "autre")):
        assert run_exe(d, "--code=" + arg)[1].splitlines()[0] == wanted
    cpp = generated(d)
    assert cpp.split("// Condition [n2]\n")[1] == (
        "    std::string tunnel_n2_t1{};   // tunnel de sortie\n"
        "    switch (code) {\n"
        "        case 0: {\n"
        "            // Afficher [n11]\n"
        "            flrt::print(std::string(\"zéro\"));\n"
        "\n"
        "            tunnel_n2_t1 = std::string(\"zéro\");\n"
        "            break;\n"
        "        }\n"
        "        case 1:\n"
        "        case 2:\n"
        "        case -3: {\n"
        "            // Afficher [n13]\n"
        "            flrt::print(std::string(\"petit\"));\n"
        "\n"
        "            tunnel_n2_t1 = std::string(\"petit\");\n"
        "            break;\n"
        "        }\n"
        "        case -2147483647 - 1:\n"
        "        default: {\n"
        "            // Afficher [n15]\n"
        "            flrt::print(std::string(\"autre\"));\n"
        "\n"
        "            tunnel_n2_t1 = std::string(\"autre\");\n"
        "            break;\n"
        "        }\n"
        "    }\n"
        "\n"
        "    // Écriture de « libellé » [n3]\n"
        "    libelle = tunnel_n2_t1;\n"
        "}\n")
    strict(d)


def test_selecteur_flottant_arrondi(tmp_path):
    cases = [({"values": [2]}, "deux"), ({"default": True}, "autre")]
    nodes, wires = aiguillage(rd("n1", "v1", 20, 40), cases)
    main = (nodes, wires, [var("v1", "mesure", "f64", "in", 1.6), var("v2", "libellé", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out)[0] == "deux"
    assert "    switch (flrt::to_i32(mesure)) {\n" in generated(d)
    assert run_exe(d, "--mesure=2.6")[1].splitlines()[0] == "autre"
    strict(d)


def test_condition_sur_une_chaine(tmp_path):
    cases = [({"values": ["marche", "reprise"]}, "on tourne"), ({"default": True}, "ordre inconnu"), ({"values": ["arrêt \"net\""]}, "on s'arrête")]
    nodes, wires = aiguillage(rd("n1", "v1", 20, 40), cases)
    main = (nodes, wires, [var("v1", "ordre", "string", "in", "reprise"), var("v2", "libellé", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["on tourne", "libellé = on tourne"]
    assert run_exe(d, "--ordre=marche")[1].splitlines()[0] == "on tourne"
    assert run_exe(d, '--ordre=arrêt "net"')[1].splitlines()[0] == "on s'arrête"
    assert run_exe(d, "--ordre=Marche")[1].splitlines()[0] == "ordre inconnu"       # la casse compte
    cpp = generated(d)
    # Le cas par défaut vient en dernier, où qu'il soit sur le diagramme.
    assert "    if (ordre == \"marche\" || ordre == \"reprise\") {\n" in cpp
    assert "    } else if (ordre == \"arrêt \\\"net\\\"\") {\n" in cpp
    assert cpp.index("} else if (") < cpp.index("    } else {\n")
    strict(d)

    # Un cas par défaut qui ne fait rien ne s'écrit pas ; un sélecteur qui n'est pas un simple nom est calculé une fois.
    case = struct("n2", "case", 200, 20, 300, 120, frames=[
        frame([const("n10", "i32", 1, 30, 30), show("n11", 130, 30)], [wire(20, ("n10", "out"), ("n11", "x"))], values=["a b"]),
        frame([], default=True)])
    main = ([const("n1", "string", "a", 20, 20), const("n3", "string", " b", 20, 60), node("n4", "str.concat", 100, 30), case],
            [wire(1, ("n1", "out"), ("n4", "a")), wire(2, ("n3", "out"), ("n4", "b")), wire(3, ("n4", "out"), ("n2", "sel"))])
    code, out, d = run_project(tmp_path, {"Main": main}, name="Simple")
    assert code == 0 and program_output(out) == ["1"], out
    assert "else" not in generated(d) and "    if (concat_n4 == \"a b\") {\n" in generated(d)
    strict(d)


def test_cas_mal_definis(tmp_path):
    def errors(cases, selector=None, **kw):
        nodes, wires = aiguillage(selector or rd("n1", "v1", 20, 40), cases)
        variables = [var("v1", "code", kw.pop("type", "i32"), "in"), var("v2", "libellé", scope="out")]
        code, out = check(tmp_path, {"Main": (nodes, wires, variables)}, **kw)
        assert code == 1, out
        return out

    out = errors([({"values": [1]}, "a"), ({"values": [2]}, "b")])
    assert "La condition n'a pas de cas par défaut : il en faut un quand le sélecteur est un entier ou une chaîne." in out
    out = errors([({"default": True}, "a"), ({"values": [2], "default": True}, "b")])
    assert "La condition a plusieurs cas par défaut : un seul peut l'être." in out
    out = errors([({"values": [1, 2]}, "a"), ({"values": [2]}, "b"), ({"default": True}, "c")])
    assert "La valeur 2 mène à deux cas de la condition." in out
    out = errors([({"values": []}, "a"), ({"default": True}, "b")])
    assert "Le cas n° 1 de la condition n'a aucune valeur." in out
    out = errors([({"values": [1.5]}, "a"), ({"values": [3000000000]}, "b"), ({"default": True}, "c")])
    assert "La valeur 1.5 d'un cas de la condition n'est pas un entier (32 bits)." in out and "La valeur 3000000000 d'un cas" in out
    out = errors([({"values": [1, "un"]}, "a"), ({"default": True}, "b")], type="string")
    assert "Les cas de la condition mêlent des entiers et des chaînes : le sélecteur est l'un ou l'autre." in out
    out = errors([({"values": ["a"]}, "a"), ({"values": ["a"]}, "b"), ({"default": True}, "c")], type="string")
    assert "La valeur « a » mène à deux cas de la condition." in out
    # Trois cas sans valeur : ce n'est plus une condition sur un booléen.
    out = errors([({}, "a"), ({}, "b"), ({}, "c")], type="bool")
    assert "Une condition sur un booléen a deux cas, Vrai et Faux." in out

    # Le sélecteur et les cas doivent être de même nature.
    hint = " Les cas de cette condition sont faits pour un autre type de sélecteur : changez-le dans ses propriétés."
    out = errors([({"values": [1]}, "a"), ({"default": True}, "b")], type="string")
    assert "Types incompatibles sur le sélecteur de la condition : attendu entier (I32), reçu chaîne." + hint in out
    out = errors([({"values": ["x"]}, "a"), ({"default": True}, "b")], type="bool")
    assert "Types incompatibles sur le sélecteur de la condition : attendu chaîne, reçu booléen." + hint in out
    out = errors([({}, "a"), ({}, "b")], type="i32")
    assert "Types incompatibles sur le sélecteur de la condition : attendu booléen, reçu entier (I32)." + hint in out
    out = errors([({"values": [1]}, "a"), ({"default": True}, "b")], type="f64[]")
    assert "reçu tableau de flottants (DBL)." in out and hint not in out

    # Tunnel de sortie : câblé dans tous les cas, et du même type partout.
    nodes, wires = aiguillage(rd("n1", "v1", 20, 40), [({"values": [1]}, "a"), ({"values": [2]}, "b"), ({"default": True}, "c")])
    nodes[1]["frames"][1]["wires"] = nodes[1]["frames"][1]["wires"][:1]
    code, out = check(tmp_path, {"Main": (nodes, wires, [var("v1", "code", "i32", "in"), var("v2", "libellé", scope="out")])})
    assert code == 1 and "Un tunnel de sortie de la condition doit être câblé dans tous ses cas." in out
    nodes, wires = aiguillage(rd("n1", "v1", 20, 40), [({"values": [1]}, "a"), ({"values": [2]}, "b"), ({"default": True}, "c")])
    nodes[1]["frames"][2]["nodes"][0] = const("n14", "f64", 1.5, 30, 30)
    nodes[1]["frames"][2]["wires"] = [wire(25, ("n14", "out"), ("n2", "t1"))]
    code, out = check(tmp_path, {"Main": (nodes, wires, [var("v1", "code", "i32", "in"), var("v2", "libellé", scope="out")])})
    assert code == 1 and "Types incompatibles sur un tunnel de sortie de la condition : ses cas y câblent chaîne et flottant (DBL)." in out


def test_nature_du_selecteur_ecrite(tmp_path):
    """props.selector dit sur quoi la condition aiguille, quelles que soient les valeurs de ses cas :
    l'éditeur l'écrit toujours, et une condition dont on vide les cas ne change pas de nature."""
    def project(selector, cases, type_):
        nodes, wires = aiguillage(rd("n1", "v1", 20, 40), cases)
        nodes[1]["props"] = {"selector": selector}
        return {"Main": (nodes, wires, [var("v1", "ordre", type_, "in"), var("v2", "libellé", scope="out")])}

    # Aucune valeur de chaîne nulle part : c'est pourtant une condition sur une chaîne.
    code, out = check(tmp_path / "vide", project("string", [({"values": []}, "a"), ({"default": True}, "b")], "string"))
    assert code == 1 and "Le cas n° 1 de la condition n'a aucune valeur." in out and "Types incompatibles" not in out
    # Des valeurs qui s'écrivent comme des nombres restent des textes.
    code, out, d = run_project(tmp_path / "texte", project("string", [({"values": ["12", ""]}, "douze ou rien"), ({"default": True}, "autre")], "string"))
    assert code == 0 and program_output(out)[0] == "douze ou rien", out       # « ordre » vaut "" par défaut
    assert run_exe(d, "--ordre=12")[1].splitlines()[0] == "douze ou rien"
    assert run_exe(d, "--ordre=12.0")[1].splitlines()[0] == "autre"
    assert "    if (ordre == \"12\" || ordre == \"\") {\n" in generated(d)
    # Sans valeur du tout, deux cas et un sélecteur entier : la nature écrite suffit à le dire.
    code, out, d = run_project(tmp_path / "entier", project("int", [({"values": [3]}, "trois"), ({"values": [], "default": True}, "autre")], "i32"))
    assert code == 0 and program_output(out)[0] == "autre", out
    # Ce qui contredit la nature écrite est une erreur.
    code, out = check(tmp_path / "mele", project("int", [({"values": ["un"]}, "a"), ({"default": True}, "b")], "i32"))
    assert code == 1 and "Les cas de la condition mêlent des entiers et des chaînes : le sélecteur est l'un ou l'autre." in out
    code, out = check(tmp_path / "bool", project("bool", [({"values": [1]}, "a"), ({"default": True}, "b")], "bool"))
    assert code == 1 and "Une condition sur un booléen a deux cas, Vrai et Faux." in out
    code, out = check(tmp_path / "inconnu", project("float", [({"values": [1]}, "a"), ({"default": True}, "b")], "i32"))
    assert code == 1 and "Le sélecteur de la condition (« selector ») est « bool », « int », « string » ou « enum »." in out


# --- structure de désactivation -------------------------------------------------------------------

def desactivable(state, inactive=True):
    """Affiche « trace » dans le cadre Actif et, s'il existe, « sans trace » dans le cadre Inactif ;
    un tunnel de sortie rend 1 ou 2."""
    off = frame([const("n6", "string", "sans trace", 30, 30), show("n7", 130, 30), const("n8", "i32", 2, 30, 80)],
                [wire(13, ("n6", "out"), ("n7", "x")), wire(14, ("n8", "out"), ("n2", "t2"))]) if inactive else frame([])
    box = struct("n2", "disable", 160, 20, 300, 130, tunnels=[("t1", "in", 40)] + ([("t2", "out", 90)] if inactive else []), frames=[
        frame([show("n3", 130, 30), const("n4", "i32", 1, 30, 80), rd("n9", "v3", 30, 100), show("n10", 130, 100)],
              [wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n4", "out"), ("n2", "t2"))] + [wire(15, ("n9", "out"), ("n10", "x"))], ),
        off,
    ], state=state)
    if not inactive:
        box["frames"][0]["wires"] = [w for w in box["frames"][0]["wires"] if w["to"] != ["n2", "t2"]]
    nodes = [const("n1", "string", "trace", 20, 30), node("n20", "str.concat", 60, 80), box]
    wires = [wire(1, ("n1", "out"), ("n20", "a")), wire(3, ("n1", "out"), ("n20", "b")), wire(4, ("n20", "out"), ("n2", "t1"))]
    variables = [var("v3", "repère", "i32", default=7)]
    if inactive:
        nodes.append(wr("n5", "v2", 520, 100))
        wires.append(wire(2, ("n2", "t2"), ("n5", "in")))
        variables.append(var("v2", "cadre", scope="out"))
    return (nodes, wires, variables)


def test_desactivation_activee_ou_non(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": desactivable("on")}, name="On")
    assert code == 0, out
    assert program_output(out) == ["tracetrace", "7", "cadre = 1"]
    assert "    // Structure de désactivation [n2] : cadre Actif\n" in generated(d) and "sans trace" not in generated(d)
    strict(d)

    code, out, d = run_project(tmp_path, {"Main": desactivable("off")}, name="Off")
    assert code == 0, out
    assert program_output(out) == ["sans trace", "cadre = 2"]
    cpp = generated(d)
    assert "    // Structure de désactivation [n2] : cadre Inactif\n" in cpp
    # Ce que seul le cadre écarté utilisait n'est plus généré : ni la variable locale, ni l'affichage.
    assert "repere" not in cpp and "flrt::print(concat_n20)" not in cpp
    strict(d)

    # Sans cadre Inactif : du code mis de côté, et le C++ le dit.
    code, out, d = run_project(tmp_path, {"Main": desactivable("off", inactive=False)}, name="Commente")
    assert code == 0, out
    assert program_output(out) == []
    assert "    // Structure de désactivation [n2] : code désactivé\n" in generated(d)
    strict(d)
    # Un état absent ou inconnu vaut « désactivée ».
    vi = desactivable("n'importe quoi")
    code, out, _ = run_project(tmp_path, {"Main": vi}, name="Defaut")
    assert code == 0 and program_output(out) == ["sans trace", "cadre = 2"]


def test_desactivation_selon_le_mode_debogage(tmp_path):
    d = make_project(str(tmp_path), {"Main": desactivable("debug")})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["sans trace", "cadre = 2"]
    cpp = generated(d)
    assert cpp.split("// Structure de désactivation [n2] : ")[1].split("#endif")[0] + "#endif" == (
        "cadre Actif en mode Débogage (FL_DEBUG), cadre Inactif sinon\n"
        "    int32_t tunnel_n2_t2{};   // tunnel de sortie\n"
        "    (void)concat_n20; (void)repere;   // utilisés selon le mode : jamais signalés comme inutilisés\n"
        "#if defined(FL_DEBUG)\n"
        "    {   // actif\n"
        "        // Afficher [n3]\n"
        "        flrt::print(concat_n20);\n"
        "\n"
        "        // Afficher [n10]\n"
        "        flrt::print(repere);\n"
        "\n"
        "        tunnel_n2_t2 = 1;\n"
        "    }\n"
        "#else\n"
        "    {   // inactif\n"
        "        // Afficher [n7]\n"
        "        flrt::print(std::string(\"sans trace\"));\n"
        "\n"
        "        tunnel_n2_t2 = 2;\n"
        "    }\n"
        "#endif")
    assert "target_compile_definitions(P PRIVATE $<$<CONFIG:Debug>:FL_DEBUG>)" in generated(d, "CMakeLists.txt")
    # Le même code généré, compilé dans les deux modes, sans avertissement dans aucun.
    strict(d)
    strict(d, "-DFL_DEBUG")
    code, out = cli("run", d, "--debug")
    assert code == 0, out
    assert "-DFL_DEBUG" in out
    assert program_output(out) == ["tracetrace", "7", "cadre = 1"]

    # Un seul cadre garni : pas de « #else ».
    d = make_project(str(tmp_path), {"Main": desactivable("debug", inactive=False)}, name="Seul")
    assert cli("run", d)[0] == 0
    assert "#if defined(FL_DEBUG)\n" in generated(d) and "#else" not in generated(d)
    strict(d)
    strict(d, "-DFL_DEBUG")


def test_code_desactive_en_chantier(tmp_path):
    """Le cadre écarté est analysé, mais ses erreurs ne bloquent rien : c'est du code mis de côté."""
    casse = ([node("n1", "num.add", 20, 20), wr("n2", "v1", 120, 30)], [wire(1, ("n1", "out"), ("n2", "in"))], [var("v1", "s", scope="out")])
    box = struct("n1", "disable", 40, 40, 320, 160, frames=[
        frame([node("n2", "subvi", 30, 30, vi="Cassé"), node("n3", "num.sqrt", 30, 90), const("n4", "string", "x", 150, 30), wr("n5", "v1", 230, 30),
               node("n6", "nope.rien", 150, 100)],
              [wire(10, ("n4", "out"), ("n5", "in"))]),
        frame([]),
    ], state="off")
    main = ([box, const("n7", "i32", 5, 420, 40), wr("n8", "v1", 500, 40), rd("n9", "v1", 600, 100), show("n10", 680, 100)],
            [wire(1, ("n7", "out"), ("n8", "in")), wire(2, ("n9", "out"), ("n10", "x"))], [var("v1", "note")])
    d = make_project(str(tmp_path), {"Main": main, "Cassé": casse})
    code, out = cli("check", d)
    assert "avertissement [Main / n3] : Code désactivé : L'entrée « x » de « Racine carrée » n'est pas câblée." in out
    assert "avertissement [Main / n2] : Code désactivé : Le sous-VI « Cassé » contient des erreurs." in out
    assert "avertissement [Main / n6] : Code désactivé : Bloc inconnu : « nope.rien »." in out
    # « Cassé », lui, garde ses erreurs ; mais plus rien ne l'appelle : le programme se construit sans lui.
    assert "erreur [Cassé / n1]" in out and "erreur [Main" not in out
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["5"]
    assert not os.path.exists(os.path.join(d, "build", "gen", "vi_Casse.cpp"))
    strict(d)

    # Réactivé, le même cadre bloque de nouveau.
    box["props"]["state"] = "on"
    d = make_project(str(tmp_path), {"Main": main, "Cassé": casse}, name="Actif")
    code, out = cli("check", d)
    assert code == 1 and "erreur [Main / n3] : L'entrée « x » de « Racine carrée » n'est pas câblée." in out

    # Tunnel de sortie : le cadre qui s'exécute doit le câbler ; les deux, quand le mode de build en décide.
    box = struct("n1", "disable", 40, 40, 300, 120, tunnels=[("t1", "out", 40)], frames=[
        frame([const("n2", "i32", 1, 30, 30)], [wire(10, ("n2", "out"), ("n1", "t1"))]), frame([])], state="off")
    vi = {"Main": ([box, show("n3", 420, 60)], [wire(1, ("n1", "t1"), ("n3", "x"))])}
    code, out = check(tmp_path, vi, name="T1")
    assert code == 1 and "Un tunnel de sortie de la structure de désactivation n'est pas câblé dans le cadre Inactif, celui qui s'exécute." in out
    box["props"]["state"] = "debug"
    code, out = check(tmp_path, vi, name="T2")
    assert code == 1 and "Un tunnel de sortie de la structure de désactivation doit être câblé dans ses deux cadres, Actif et Inactif." in out
    box["props"]["state"] = "on"
    code, out = check(tmp_path, vi, name="T3")
    assert code == 0, out


# --- boucle While « continuer si vrai » -----------------------------------------------------------

def test_while_continuer_si_vrai(tmp_path):
    def compte(condition):
        loop = struct("n1", "while", 40, 40, 300, 140, tunnels=[("t1", "out", 40)], frames=[([
            const("n2", "i32", 3, 40, 60), node("n3", "cmp.lt", 120, 50),
        ], [wire(10, ("n1", "i"), ("n3", "x")), wire(11, ("n2", "out"), ("n3", "y")), wire(12, ("n3", "out"), ("n1", "stop")), wire(13, ("n1", "i"), ("n1", "t1"))])],
            **({"condition": condition} if condition else {}))
        return ([loop, wr("n4", "v1", 400, 60)], [wire(1, ("n1", "t1"), ("n4", "in"))], [var("v1", "dernier tour", scope="out")])

    # « Continuer si vrai » : la boucle tourne tant que i < 3, donc jusqu'au tour où i vaut 3.
    code, out, d = run_project(tmp_path, {"Main": compte("continue")}, name="Continue")
    assert code == 0, out
    assert program_output(out) == ["dernier tour = 3"]
    assert "        if (!lt_n3) break;\n" in generated(d)
    strict(d)
    # « Arrêter si vrai », la lecture d'origine : i < 3 est vrai dès le premier tour.
    code, out, d = run_project(tmp_path, {"Main": compte(None)}, name="Stop")
    assert code == 0 and program_output(out) == ["dernier tour = 0"]
    assert "        if (lt_n3) break;\n" in generated(d)

    vi = compte("continue")
    vi[0][0]["frames"][0]["wires"] = [w for w in vi[0][0]["frames"][0]["wires"] if w["to"] != ["n1", "stop"]]
    code, out = check(tmp_path, {"Main": vi}, name="Libre")
    assert code == 1 and "La condition de la boucle While n'est pas câblée : la boucle continue tant qu'elle est vraie." in out


# --- format des fichiers --------------------------------------------------------------------------

def test_formats_5_et_6(tmp_path):
    """Un VI n'est au format 5 que s'il emploie une de ces structures, au format 6 que s'il fait passer
    un fil d'un cadre à l'autre : sinon les versions d'avant le lisent encore."""
    from harness import Server
    booleenne = struct("n2", "case", 160, 20, 300, 120, frames=[frame([]), frame([])])
    vis = {
        "Seq": ([struct("n1", "sequence", 40, 40, 300, 120, frames=[frame([], w=150), frame([], w=150)], layout="flat")], []),
        "Cas": ([const("n1", "i32", 1, 20, 40), struct("n2", "case", 160, 20, 300, 120, frames=[frame([], values=[1, 2]), frame([], default=True)])],
                [wire(1, ("n1", "out"), ("n2", "sel"))]),
        "Bool": ([const("n1", "bool", True, 20, 40), booleenne], [wire(1, ("n1", "out"), ("n2", "sel"))]),
        # La nature du sélecteur est écrite : c'est du format 5, même sans une seule valeur.
        "Texte": ([const("n1", "string", "x", 20, 40), struct("n2", "case", 160, 20, 300, 120, frames=[frame([], values=["x"]), frame([], default=True)], selector="string")],
                  [wire(1, ("n1", "out"), ("n2", "sel"))]),
        "Off": ([struct("n1", "disable", 40, 40, 300, 120, frames=[frame([]), frame([])], state="debug")], []),
        "Tant": ([struct("n1", "while", 40, 40, 300, 120, frames=[([const("n2", "bool", False, 40, 40)], [wire(10, ("n2", "out"), ("n1", "stop"))])], condition="continue")], []),
        # Un fil d'un cadre d'une séquence au suivant : format 6, que la 0.5.0 ne lit pas.
        "Fil": passage(),
    }
    make_project(str(tmp_path), vis, main="Seq")
    with Server(workspace=str(tmp_path)) as srv:
        formats = {}
        for name in vis:
            code, data = srv.get(f"/api/vi?project=P&vi={name}")
            assert code == 200, data
            assert srv.post("/api/vi/save", {"project": "P", "vi": name, "data": data})[0] == 200
            with open(os.path.join(str(tmp_path), "P", name + ".vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            formats[name] = saved["format"]
            if name == "Seq":
                assert [fr.get("w") for fr in saved["diagram"]["nodes"][0]["frames"]] == [150, 150]
                assert saved["diagram"]["nodes"][0]["props"] == {"layout": "flat"}
            if name == "Cas":
                assert [(fr.get("values"), fr.get("default")) for fr in saved["diagram"]["nodes"][1]["frames"]] == [([1, 2], None), (None, True)]
        assert formats == {"Seq": 5, "Cas": 5, "Bool": 2, "Texte": 5, "Off": 5, "Tant": 5, "Fil": 6}
        assert srv.post("/api/check", {"project": "P", "overrides": {}})[1]["diagnostics"] == []
        # Un format à venir est refusé, et dit pourquoi.
        code, data = srv.post("/api/vi/save", {"project": "P", "vi": "Seq", "data": {"format": 99, "diagram": {"nodes": [], "wires": []}}})
        assert code == 400 and "plus récent" in data["error"]
