"""Tests des variables : lecture et écriture, ordre d'exécution, portées (locale, entrée, sortie,
globale), types automatiques, conversion des anciens VI, génération C++, exécution réelle.

    python3 -m pytest tests/test_variables.py
"""
import json
import os

from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct


def var(vid, name, typ="auto", scope="local", default=None):
    v = {"id": vid, "name": name, "type": typ, "scope": scope}
    if default is not None:
        v["default"] = default
    return v


def rd(nid, vid, x, y):
    """Accès en lecture : fournit la valeur de la variable."""
    return node(nid, "var", x, y, var=vid, access="read")


def wr(nid, vid, x, y):
    """Accès en écriture : change la valeur de la variable."""
    return node(nid, "var", x, y, var=vid, access="write")


def const(nid, typ, value, x, y):
    return node(nid, "const." + typ, x, y, value=value)


def show(nid, x, y):
    return node(nid, "console.print", x, y)


# --- lecture, écriture et ordre d'exécution -------------------------------------------------------

def test_ecrire_puis_lire_sans_fil(tmp_path):
    """Une variable relie deux endroits du diagramme sans fil : à gauche on écrit, à droite on lit."""
    vis = {"Main": ([
        const("n1", "f64", 2.5, 20, 40), wr("n2", "v1", 140, 40),
        rd("n3", "v1", 300, 40), show("n4", 420, 40),
    ], [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n4", "x")),
    ], [var("v1", "seuil")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["2.5"]
    cpp = generated(d)
    # Le type de la variable est celui de ce qu'on y écrit.
    assert (
        "void vi_Main()\n"
        "{\n"
        "    // Variables locales\n"
        "    double seuil = 0.0;\n"
        "\n"
        "    // Écriture de « seuil » [n2]\n"
        "    seuil = 2.5;\n"
        "\n"
        "    // Afficher [n4]\n"
        "    flrt::print(seuil);\n"
        "}\n"
    ) in cpp
    strict(d)


def test_lire_avant_d_ecrire(tmp_path):
    """Sans fil entre eux, les accès s'exécutent de gauche à droite : la lecture placée à gauche voit la valeur initiale."""
    vis = {"Main": ([
        rd("n3", "v1", 20, 40), show("n4", 140, 40),
        const("n1", "i32", 7, 300, 40), wr("n2", "v1", 420, 40),
        rd("n5", "v1", 560, 40), show("n6", 680, 40),
    ], [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n4", "x")), wire(3, ("n5", "out"), ("n6", "x")),
    ], [var("v1", "compte", default=3)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["3", "7"]
    assert "    int32_t compte = 3;\n" in generated(d)


def test_la_lecture_garde_la_valeur_de_l_instant(tmp_path):
    """Le fil qui part d'une lecture porte la valeur lue, même si la variable change avant qu'on s'en serve."""
    vis = {"Main": ([
        rd("n1", "v1", 20, 40),                                   # lit 1
        const("n2", "i32", 10, 120, 120), wr("n3", "v1", 240, 120),   # puis la variable passe à 10
        rd("n4", "v1", 360, 120),                                 # lit 10
        node("n5", "num.add", 500, 60), show("n6", 620, 60),
    ], [
        wire(1, ("n2", "out"), ("n3", "in")),
        wire(2, ("n1", "out"), ("n5", "x")), wire(3, ("n4", "out"), ("n5", "y")), wire(4, ("n5", "out"), ("n6", "x")),
    ], [var("v1", "a", "i32", default=1)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["11"]
    cpp = generated(d)
    # La première lecture sert après une écriture : elle garde une copie. La seconde sert aussitôt.
    assert "    // Lecture de « a » [n1]\n    const int32_t a_n1 = a;\n" in cpp and "a_n4" not in cpp
    assert "    const int32_t add_n5 = a_n1 + a;\n" in cpp
    strict(d)


def test_les_fils_passent_avant_la_position(tmp_path):
    """Un accès attend ce dont il dépend : une écriture placée à gauche mais alimentée par un bloc
    placé à droite s'exécute après lui, donc après la lecture qui se trouve entre les deux."""
    vis = {"Main": ([
        wr("n1", "v1", 20, 40),
        rd("n2", "v1", 150, 140), show("n3", 270, 140),
        const("n4", "i32", 5, 300, 40),
    ], [
        wire(1, ("n4", "out"), ("n1", "in")), wire(2, ("n2", "out"), ("n3", "x")),
    ], [var("v1", "a", "i32", default=1)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["1"]


# --- boucles et conditions ------------------------------------------------------------------------

def compteur_dans_une_boucle(kind="for"):
    """total = 1 + 2 + … + N, sans registre à décalage : la boucle relit et réécrit la variable à chaque tour."""
    loop = struct("n2", kind, 160, 20, 360, 160, frames=[([
        rd("n3", "v2", 30, 40), node("n4", "num.inc", 30, 100),
        node("n5", "num.add", 150, 60), wr("n6", "v2", 260, 60),
    ] + ([node("n7", "cmp.ge", 150, 120)] if kind == "while" else []), [
        wire(10, ("n2", "i"), ("n4", "x")), wire(11, ("n3", "out"), ("n5", "x")), wire(12, ("n4", "out"), ("n5", "y")),
        wire(13, ("n5", "out"), ("n6", "in")),
    ] + ([wire(14, ("n4", "out"), ("n7", "x")), wire(15, ("n2", "t1"), ("n7", "y")), wire(16, ("n7", "out"), ("n2", "stop"))] if kind == "while" else []))],
        tunnels=[("t1", "in", 130)] if kind == "while" else [])
    return ([
        rd("n1", "v1", 20, 60), loop,
        rd("n8", "v2", 560, 60), wr("n9", "v3", 680, 60),
    ], [
        wire(1, ("n1", "out"), ("n2", "n" if kind == "for" else "t1")), wire(2, ("n8", "out"), ("n9", "in")),
    ], [var("v1", "N", "i32", "in", 5), var("v2", "total"), var("v3", "somme", scope="out")])


def test_variable_relue_a_chaque_tour(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": compteur_dans_une_boucle()})
    assert code == 0, out
    assert program_output(out) == ["somme = 15"]
    assert run_exe(d, "--N=100")[1] == "somme = 5050\n"
    assert run_exe(d, "--N=0")[1] == "somme = 0\n"      # aucun tour : la variable garde sa valeur initiale
    cpp = generated(d)
    # « total » n'est écrit qu'à partir de lui-même et d'un entier : il est entier.
    assert (
        "void vi_Main(int32_t N, int32_t& somme)\n"
        "{\n"
        "    // Variables locales\n"
        "    int32_t total = 0;\n"
        "\n"
        "    // Boucle For [n2]\n"
        "    for (int32_t i_n2 = 0; i_n2 < N; ++i_n2) {\n"
        "        // Incrémenter [n4]\n"
        "        const int32_t inc_n4 = i_n2 + 1;\n"
        "\n"
        "        // Additionner [n5]\n"
        "        const int32_t add_n5 = total + inc_n4;\n"
        "\n"
        "        // Écriture de « total » [n6]\n"
        "        total = add_n5;\n"
        "    }\n"
        "\n"
        "    // Écriture de « somme » [n9]\n"
        "    somme = total;\n"
        "}\n"
    ) in cpp
    strict(d)


def test_variable_dans_une_boucle_while(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": compteur_dans_une_boucle("while")})
    assert code == 0, out
    assert program_output(out) == ["somme = 15"]
    assert run_exe(d, "--N=1")[1] == "somme = 1\n"
    strict(d)


def test_lecture_hors_de_la_boucle(tmp_path):
    """Une lecture placée hors de la boucle n'est faite qu'une fois : le tunnel porte la même valeur à chaque tour,
    même si la boucle écrit dans la variable."""
    loop = struct("n2", "for", 160, 20, 300, 140, tunnels=[("t1", "in", 60), ("t2", "out", 60, "index")], frames=[([
        node("n3", "num.inc", 40, 40), wr("n4", "v1", 160, 40),
    ], [
        wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n3", "out"), ("n4", "in")), wire(12, ("n2", "t1"), ("n2", "t2")),
    ])])
    vis = {"Main": ([
        rd("n1", "v1", 20, 60), const("n5", "i32", 3, 20, 20), loop,
        wr("n6", "v2", 520, 60), rd("n7", "v1", 520, 120), wr("n8", "v3", 640, 120),
    ], [
        wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n5", "out"), ("n2", "n")),
        wire(3, ("n2", "t2"), ("n6", "in")), wire(4, ("n7", "out"), ("n8", "in")),
    ], [var("v1", "a", "i32", default=10), var("v2", "vus", scope="out"), var("v3", "a final", scope="out")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["vus = [10, 10, 10]", "a final = 11"]
    strict(d)


def test_tableau_lu_dans_une_boucle_sans_copie(tmp_path):
    """Une boucle qui lit un tableau sans y écrire ne le recopie pas à chaque tour."""
    loop = struct("n3", "for", 300, 20, 360, 160, tunnels=[("t1", "out", 60)], frames=[([
        rd("n4", "v1", 30, 40), node("n5", "arr.index", 150, 40), rd("n6", "v2", 30, 110),
        node("n7", "num.add", 250, 70), wr("n8", "v2", 250, 120),
    ], [
        wire(10, ("n4", "out"), ("n5", "a")), wire(11, ("n3", "i"), ("n5", "i")),
        wire(12, ("n5", "out"), ("n7", "x")), wire(13, ("n6", "out"), ("n7", "y")), wire(14, ("n7", "out"), ("n8", "in")),
        wire(15, ("n7", "out"), ("n3", "t1")),
    ])])
    vis = {"Main": ([
        const("n1", "f64_array", [1, 2, 3.5], 20, 40), wr("n2", "v1", 160, 40),
        const("n9", "i32", 3, 160, 100), loop, wr("n10", "v3", 720, 80),
    ], [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n9", "out"), ("n3", "n")), wire(3, ("n3", "t1"), ("n10", "in")),
    ], [var("v1", "mesures"), var("v2", "cumul"), var("v3", "total", scope="out")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["total = 6.5"]
    cpp = generated(d)
    assert "    // Variables locales\n    std::vector<double> mesures;\n    double cumul = 0.0;\n" in cpp
    # Les lectures désignent la variable elle-même : rien n'y écrit avant qu'on se soit servi de la valeur.
    assert "flrt::at(mesures, i_n3)" in cpp and "mesures_n4" not in cpp and "cumul_n6" not in cpp
    strict(d)


def test_variable_dans_une_condition(tmp_path):
    """Chaque cas écrit dans la même variable ; une sortie écrite seulement dans un cas part de sa valeur initiale."""
    case = struct("n3", "case", 200, 20, 260, 140, frames=[([
        const("n4", "string", "grand", 30, 40), wr("n5", "v2", 140, 40), const("n8", "i32", 1, 30, 90), wr("n9", "v3", 140, 90),
    ], [wire(10, ("n4", "out"), ("n5", "in")), wire(13, ("n8", "out"), ("n9", "in"))]), ([
        const("n6", "string", "petit", 30, 40), wr("n7", "v2", 140, 40),
    ], [wire(11, ("n6", "out"), ("n7", "in"))])])
    vis = {"Main": ([
        rd("n1", "v1", 20, 40), node("n2", "cmp.gt", 100, 60), const("n10", "f64", 10, 20, 100), case,
        rd("n11", "v2", 520, 60), wr("n12", "v4", 640, 60),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n10", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n3", "sel")),
        wire(4, ("n11", "out"), ("n12", "in")),
    ], [var("v1", "x", "f64", "in", 12), var("v2", "verdict"), var("v3", "alerte", scope="out", default=-1), var("v4", "verdict", "string", "out")])}
    code, out = check(tmp_path, vis)
    assert code == 1 and "Deux variables portent le nom « verdict »." in out   # un nom, une variable

    vis["Main"][2][3]["name"] = "résultat"
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    # Les sorties se présentent de haut en bas : « résultat » est écrite plus haut sur la feuille que « alerte ».
    assert program_output(out) == ["résultat = grand", "alerte = 1"]
    assert run_exe(d, "--x=3")[1] == "résultat = petit\nalerte = -1\n"
    cpp = generated(d)
    assert "    // Variables locales\n    std::string verdict;\n\n    // Valeur initiale des sorties\n    alerte = -1;\n" in cpp   # écrite dans un seul cas
    assert "resultat = " not in cpp.split("// Condition")[0]                  # écrite à coup sûr : rien à initialiser
    strict(d)


# --- entrées et sorties du VI ---------------------------------------------------------------------

def test_entree_modifiee_et_sortie_relue(tmp_path):
    """Écrire dans une entrée ne change que la copie du VI ; une sortie se relit comme une autre variable."""
    sub = ([
        rd("n1", "v1", 20, 40), node("n2", "num.mul", 140, 40), wr("n3", "v1", 260, 40),      # x = x * x
        rd("n4", "v1", 400, 40), wr("n5", "v2", 520, 40),                                     # carré = x
        rd("n6", "v2", 660, 40), node("n7", "num.inc", 780, 40), wr("n8", "v3", 900, 40),     # suivant = carré + 1
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n1", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n3", "in")),
        wire(4, ("n4", "out"), ("n5", "in")), wire(5, ("n6", "out"), ("n7", "x")), wire(6, ("n7", "out"), ("n8", "in")),
    ], [var("v1", "x", "f64", "in", 3), var("v2", "carré", scope="out"), var("v3", "suivant", scope="out")])
    main = ([
        rd("n1", "v1", 20, 40), node("n2", "subvi", 160, 40, vi="Carre"),
        wr("n3", "v2", 320, 30), wr("n4", "v3", 320, 90), rd("n5", "v1", 320, 160), wr("n6", "v4", 460, 160),
    ], [
        wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n2", "v2"), ("n3", "in")), wire(3, ("n2", "v3"), ("n4", "in")),
        wire(4, ("n5", "out"), ("n6", "in")),
    ], [var("v1", "a", "f64", "in", 4), var("v2", "a²", scope="out"), var("v3", "a² + 1", scope="out"), var("v4", "a inchangé", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main, "Carre": sub})
    assert code == 0, out
    assert program_output(out) == ["a² = 16", "a² + 1 = 17", "a inchangé = 4"]
    assert run_exe(d, "--a=1.5")[1] == "a² = 2.25\na² + 1 = 3.25\na inchangé = 1.5\n"
    cpp = generated(d, "vi_Carre.cpp")
    assert "void vi_Carre(double x, double& carre, double& suivant)\n" in cpp
    # « carré » est relue : elle part de sa valeur initiale ; « suivant » est écrite à coup sûr sans être lue.
    assert "    // Valeur initiale des sorties\n    carre = 0.0;\n\n" in cpp and "suivant = 0.0" not in cpp
    assert "    const double mul_n2 = x * x;\n\n    // Écriture de « x » [n3]\n    x = mul_n2;\n" in cpp
    strict(d)


def test_entree_tableau_par_reference_ou_par_copie(tmp_path):
    """Une entrée coûteuse à copier passe par référence, sauf si le VI y écrit."""
    lu = ([rd("n1", "v1", 20, 40), node("n2", "arr.sum", 140, 40), wr("n3", "v2", 260, 40)],
          [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "out"), ("n3", "in"))],
          [var("v1", "t", "f64[]", "in", [1, 2]), var("v2", "somme", scope="out")])
    ecrit = ([rd("n1", "v1", 20, 40), node("n2", "arr.reverse", 140, 40), wr("n3", "v1", 260, 40),
              rd("n4", "v1", 400, 40), wr("n5", "v2", 520, 40), rd("n6", "v3", 20, 120)],
             [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "out"), ("n3", "in")), wire(3, ("n4", "out"), ("n5", "in"))],
             [var("v1", "t", "f64[]", "in", [1, 2]), var("v2", "inverse", scope="out"), var("v3", "inutile", "string", "in", "x")])
    main = ([
        const("n1", "f64_array", [1, 2, 4], 20, 40), node("n2", "subvi", 200, 20, vi="Lu"), node("n3", "subvi", 200, 100, vi="Ecrit"),
        wr("n4", "v1", 360, 20), wr("n5", "v2", 360, 100),
    ], [
        wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n1", "out"), ("n3", "v1")),
        wire(3, ("n2", "v2"), ("n4", "in")), wire(4, ("n3", "v2"), ("n5", "in")),
    ], [var("v1", "somme", scope="out"), var("v2", "inverse", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main, "Lu": lu, "Ecrit": ecrit})
    assert code == 0, out
    assert program_output(out) == ["somme = 7", "inverse = [4, 2, 1]"]
    assert "void vi_Lu(const std::vector<double>& t, double& somme)\n" in generated(d, "vi_Lu.cpp")
    # Entrée que le VI ne lit pas : marquée, pour ne pas déclencher d'avertissement à la compilation.
    assert "void vi_Ecrit(std::vector<double> t, [[maybe_unused]] const std::string& inutile, std::vector<double>& inverse)\n" in generated(d, "vi_Ecrit.cpp")
    assert "void vi_Ecrit(std::vector<double> t, const std::string& inutile, std::vector<double>& inverse);\n" in generated(d, "vi_Ecrit.h")
    strict(d)


def test_interface_rangee_de_haut_en_bas(tmp_path):
    """Les entrées et les sorties se rangent selon l'accès le plus haut de chaque variable, où qu'il soit."""
    loop = struct("n4", "for", 200, 10, 200, 100, frames=[([rd("n5", "v3", 30, 20), show("n6", 110, 20)], [wire(10, ("n5", "out"), ("n6", "x"))])])
    vis = {"Main": ([
        rd("n1", "v1", 20, 200), rd("n2", "v2", 20, 120), rd("n3", "v1", 20, 300), loop,
        show("n7", 140, 200), show("n8", 140, 120), const("n9", "i32", 1, 100, 20),
    ], [
        wire(1, ("n1", "out"), ("n7", "x")), wire(2, ("n2", "out"), ("n8", "x")), wire(3, ("n9", "out"), ("n4", "n")),
    ], [var("v1", "bas", "i32", "in", 1), var("v2", "milieu", "i32", "in", 2), var("v3", "haut", "i32", "in", 3)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert "void vi_Main(int32_t haut, int32_t milieu, int32_t bas)\n" in generated(d)
    assert program_output(out) == ["2", "1", "3"]     # l'exécution, elle, va de gauche à droite


def test_sortie_jamais_ecrite_et_ecriture_non_cablee(tmp_path):
    vis = {"Main": ([wr("n1", "v1", 20, 40), wr("n2", "v2", 20, 100), rd("n3", "v3", 20, 160)], [], [
        var("v1", "état", "string", "out", "repos"), var("v2", "niveau", "i32", "out"), var("v3", "inutile", "f64")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert out.count("avertissement") == 2
    assert "Rien n'est câblé sur cette écriture de « état » : elle ne change pas la variable." in out
    assert program_output(out) == ["état = repos", "niveau = 0"]
    cpp = generated(d)
    assert '    etat = std::string("repos");\n    niveau = 0;\n' in cpp
    assert "inutile" not in cpp     # une variable locale qu'on ne lit ni n'écrit vraiment ne produit rien
    strict(d)


# --- types ----------------------------------------------------------------------------------------

def test_type_automatique_elargi(tmp_path):
    """Une variable écrite ici par un entier, là par un flottant, est flottante ; ce qui la lit suit."""
    vis = {"Main": ([
        const("n1", "i32", 2, 20, 40), wr("n2", "v1", 140, 40),
        rd("n3", "v1", 280, 40), const("n4", "f64", 0.5, 280, 100), node("n5", "num.add", 400, 60), wr("n6", "v1", 520, 60),
        rd("n7", "v1", 660, 60), wr("n8", "v2", 780, 60),
    ], [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n5", "x")), wire(3, ("n4", "out"), ("n5", "y")),
        wire(4, ("n5", "out"), ("n6", "in")), wire(5, ("n7", "out"), ("n8", "in")),
    ], [var("v1", "a"), var("v2", "résultat", scope="out")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["résultat = 2.5"]
    cpp = generated(d)
    assert "void vi_Main(double& resultat)\n" in cpp
    assert "    double a = 0.0;\n" in cpp and "    a = static_cast<double>(2);\n" in cpp      # l'entier écrit est converti
    strict(d)


def test_type_declare(tmp_path):
    """Un type déclaré s'impose : ce qu'on écrit est converti, ou refusé s'il n'est pas convertible."""
    vis = {"Main": ([
        const("n1", "f64", 2.75, 20, 40), wr("n2", "v1", 140, 40), rd("n3", "v1", 280, 40), wr("n4", "v2", 400, 40),
    ], [wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n4", "in"))],
        [var("v1", "n", "i32"), var("v2", "résultat", scope="out")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["résultat = 3"]
    assert "    n = flrt::to_i32(2.75);\n" in generated(d)

    vis["Main"][2][0]["type"] = "string"
    code, out = check(tmp_path, vis)
    assert code == 1
    assert "Types incompatibles sur la variable « n » : attendu chaîne, reçu flottant (DBL)." in out
    assert out.count("erreur [") == 1, out


def test_types_indetermines_et_incompatibles(tmp_path):
    vis = {"Main": ([
        rd("n1", "v1", 20, 20), show("n2", 140, 20),                                         # jamais écrite
        rd("n3", "v2", 20, 80), node("n4", "arr.reverse", 140, 80), wr("n5", "v2", 260, 80), # écrite à partir d'elle-même
        const("n6", "string", "a", 20, 140), wr("n7", "v3", 140, 140),
        const("n8", "f64", 1, 20, 200), wr("n9", "v3", 140, 200),                            # chaîne ici, flottant là
        wr("n10", "v4", 20, 260),                                                            # écriture non câblée
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "a")), wire(3, ("n4", "out"), ("n5", "in")),
        wire(4, ("n6", "out"), ("n7", "in")), wire(5, ("n8", "out"), ("n9", "in")),
    ], [var("v1", "a"), var("v2", "b"), var("v3", "c"), var("v4", "d")])}
    code, out = check(tmp_path, vis)
    assert code == 1
    assert "erreur [Main / n1] : Le type de la variable « a » est indéterminé : câblez une écriture, ou précisez son type dans ses propriétés." in out
    assert "erreur [Main / n9] : Types incompatibles sur la variable « c » : elle reçoit ailleurs chaîne, ici flottant (DBL)." in out
    assert "erreur [Main / n10] : Le type de la variable « d » est indéterminé" in out
    assert "avertissement [Main / n10] : Rien n'est câblé sur cette écriture de « d »" in out
    # « b » : une autre erreur du VI peut en être la cause, on n'en rajoute pas.
    assert out.count("erreur [") == 3, out

    # Seule, elle est signalée.
    seule = {"Main": (vis["Main"][0][2:5], vis["Main"][1][1:3], [var("v2", "b")])}
    code, out = check(tmp_path, seule)
    assert code == 1
    assert "erreur [Main / n3] : Le type de la variable « b » ne se déduit pas de ce qu'on y écrit, qui dépend d'elle-même : précisez-le dans ses propriétés." in out
    assert out.count("erreur [") == 1, out


def test_noms_et_variables_introuvables(tmp_path):
    vis = {"Main": ([rd("n1", "v1", 20, 20), rd("n2", "v2", 20, 80), rd("n3", "v3", 20, 140), rd("n4", "v9", 20, 200), rd("n5", "v4", 20, 260)],
                    [], [var("v1", "x", "f64"), var("v2", "x", "f64"), var("v3", "  ", "f64"), var("v4", "vitesse", "f64")])}
    code, out = check(tmp_path, vis, globals=[{"id": "g1", "name": "vitesse", "type": "f64"}])
    assert code == 1
    assert "erreur [Main / n2] : Deux variables portent le nom « x »." in out
    assert "erreur [Main / n3] : Cette variable n'a pas de nom." in out
    assert "erreur [Main / n4] : Cette variable n'existe plus : choisissez-en une autre." in out
    assert "erreur [Main / n5] : La variable « vitesse » porte le nom d'une variable globale du projet." in out
    assert out.count("erreur [") == 4, out


def test_identifiants_cpp(tmp_path):
    """Des noms qui donnent le même identifiant C++, ou un mot réservé, restent distincts dans le code."""
    vis = {"Main": ([
        rd("n1", "v1", 20, 20), rd("n2", "v2", 20, 80), node("n3", "num.add", 140, 40), wr("n4", "v3", 260, 40),
        rd("n5", "v4", 20, 160), rd("n6", "v5", 20, 220), node("n7", "num.add", 140, 180), wr("n8", "v6", 260, 180),
    ], [
        wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "in")),
        wire(4, ("n5", "out"), ("n7", "x")), wire(5, ("n6", "out"), ("n7", "y")), wire(6, ("n7", "out"), ("n8", "in")),
    ], [var("v1", "été", "i32", "in", 1), var("v2", "ete", "i32", "in", 2), var("v3", "Été", scope="out"),
        var("v4", "double", "i32", default=10), var("v5", "flg", "i32", default=20), var("v6", "vi_Main", scope="out")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["Été = 3", "vi_Main = 30"]
    cpp = generated(d)
    assert "void vi_Main(int32_t ete, int32_t ete_2, int32_t& Ete, int32_t& p_vi_Main)\n" in cpp
    assert "    int32_t double_ = 10;\n    int32_t flg_ = 20;\n" in cpp
    strict(d)


def test_entree_confiee_a_un_tunnel_dont_rien_ne_se_sert(tmp_path):
    """Une entrée lue, mais seulement pour être câblée au bord d'une boucle où personne ne la lit : le
    corps de la fonction ne la nomme pas, et le compilateur ne doit pas la signaler. Une entrée dont le
    nom n'apparaît que dans un commentaire ou dans une chaîne est dans le même cas."""
    loop = struct("n2", "while", 200, 20, 200, 120, tunnels=[("t1", "in", 40), ("t2", "in", 80)],
                  frames=[([const("n3", "bool", True, 40, 40)], [wire(3, ("n3", "out"), ("n2", "stop"))])])
    vis = {"Main": ([rd("n1", "v1", 20, 40), rd("n4", "v2", 20, 100), loop, const("n5", "string", "x et tension", 20, 200), show("n6", 200, 200),
                     rd("n7", "v3", 20, 260), show("n8", 200, 260)],
                    [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n4", "out"), ("n2", "t2")), wire(4, ("n5", "out"), ("n6", "x")), wire(5, ("n7", "out"), ("n8", "x"))],
                    [var("v1", "x", "i32", "in", 3), var("v2", "tension", "f64", "in", 4.5), var("v3", "lue", "i32", "in", 7)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["x et tension", "7"]
    cpp = generated(d)
    assert "void vi_Main([[maybe_unused]] int32_t x, [[maybe_unused]] double tension, int32_t lue)\n" in cpp
    strict(d)


def test_noms_qui_sont_des_macros(tmp_path):
    """Des noms ordinaires qui sont des macros en C ou sous Windows : « far », « max » et « small » pour
    <windows.h>, NAN et M_PI pour <cmath>. Ils ne passent pas tels quels dans le code généré, qui
    compile donc aussi après les macros de <windows.h> (troisième passe de strict)."""
    names = ["far", "max", "small", "ERROR", "NAN", "M_PI", "INFINITY", "DELETE"]
    nodes, wires, variables = [], [], []
    for k, name in enumerate(names):
        variables.append(var(f"v{k + 1}", name, "f64", default=k + 0.5))
        nodes += [rd(f"n{10 * k + 1}", f"v{k + 1}", 20, 40 + 60 * k), show(f"n{10 * k + 2}", 160, 40 + 60 * k)]
        wires.append(wire(k + 1, (f"n{10 * k + 1}", "out"), (f"n{10 * k + 2}", "x")))
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, variables)})
    assert code == 0, out
    assert program_output(out) == ["0.5", "1.5", "2.5", "3.5", "4.5", "5.5", "6.5", "7.5"]
    cpp = generated(d)
    for name in names:
        assert f"    double {name}_ = " in cpp, name
    strict(d)


def test_nombre_par_defaut(tmp_path):
    """Un compteur qui ne reçoit que lui-même plus un : c'est un nombre, flottant faute d'autre indication."""
    vis = {"Main": ([rd("n1", "v1", 20, 40), node("n2", "num.inc", 140, 40), wr("n3", "v1", 260, 40), rd("n4", "v1", 400, 40), show("n5", 520, 40)],
                    [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "in")), wire(3, ("n4", "out"), ("n5", "x"))],
                    [var("v1", "compteur", default=41)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["42"]
    assert "    double compteur = 41.0;\n" in generated(d)


# --- variables globales ---------------------------------------------------------------------------

GLOBALS = [
    {"id": "g1", "name": "compteur", "type": "i32", "default": 10},
    {"id": "g2", "name": "journal", "type": "string[]"},
    {"id": "g3", "name": "gain", "type": "f64", "default": 2.5},
]


def projet_avec_globales():
    """« Noter » ajoute un message au journal et compte les appels ; « Main » l'appelle trois fois."""
    noter = ([
        rd("n1", "g2", 20, 40), rd("n2", "v1", 20, 100), node("n3", "arr.append", 150, 60), wr("n4", "g2", 280, 60),
        rd("n5", "g1", 20, 180), node("n6", "num.inc", 150, 180), wr("n7", "g1", 280, 180),
    ], [
        wire(1, ("n1", "out"), ("n3", "a")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n3", "out"), ("n4", "in")),
        wire(4, ("n5", "out"), ("n6", "x")), wire(5, ("n6", "out"), ("n7", "in")),
    ], [var("v1", "message", "string", "in", "?")])
    loop = struct("n2", "for", 160, 20, 300, 140, tunnels=[("t1", "in", 60, "index")], frames=[([
        node("n3", "subvi", 100, 40, vi="Noter"),
    ], [wire(10, ("n2", "t1"), ("n3", "v1"))])])
    main = ([
        rd("n9", "g1", 20, 120), const("n1", "string_array", ["marche", "mesure", "arrêt"], 20, 60), loop,
        rd("n4", "g1", 520, 40), wr("n5", "v1", 640, 40), rd("n6", "g2", 520, 100), wr("n7", "v2", 640, 100),
        node("n8", "num.sub", 760, 160), wr("n10", "v3", 880, 160), rd("n11", "g3", 520, 220), wr("n12", "v4", 640, 220),
    ], [
        wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n4", "out"), ("n5", "in")), wire(3, ("n6", "out"), ("n7", "in")),
        wire(4, ("n4", "out"), ("n8", "x")), wire(5, ("n9", "out"), ("n8", "y")), wire(6, ("n8", "out"), ("n10", "in")),
        wire(7, ("n11", "out"), ("n12", "in")),
    ], [var("v1", "appels", scope="out"), var("v2", "messages", scope="out"), var("v3", "ajoutés", scope="out"), var("v4", "gain lu", scope="out")])
    return {"Main": main, "Noter": noter}


def test_variables_globales(tmp_path):
    code, out, d = run_project(tmp_path, projet_avec_globales(), globals=GLOBALS)
    assert code == 0, out
    assert program_output(out) == ["appels = 13", "messages = [\"marche\", \"mesure\", \"arrêt\"]", "ajoutés = 3", "gain lu = 2.5"]

    assert generated(d, "fl_globals.h").split("namespace flg {")[1] == (
        "\n\n"
        "// Communes à tous les VI du projet ; chacune part de sa valeur initiale au lancement du programme.\n"
        "extern int32_t compteur;   // « compteur »\n"
        "extern std::vector<std::string> journal;   // « journal »\n"
        "extern double gain;   // « gain »\n"
        "\n}  // namespace flg\n")
    assert "#include <vector>\n" in generated(d, "fl_globals.h")
    assert generated(d, "fl_globals.cpp").split("namespace flg {")[1] == (
        "\n\nint32_t compteur = 10;\nstd::vector<std::string> journal;\ndouble gain = 2.5;\n\n}  // namespace flg\n")
    assert "add_executable(P main.cpp fl_globals.cpp vi_Main.cpp vi_Noter.cpp)" in generated(d, "CMakeLists.txt") or "fl_globals.cpp" in generated(d, "CMakeLists.txt")

    noter = generated(d, "vi_Noter.cpp")
    assert '#include "fl_globals.h"\n' in noter
    assert "    const std::vector<std::string> append_n3 = flrt::appended(flg::journal, message);\n" in noter
    assert "    flg::journal = append_n3;\n" in noter and "    flg::compteur = inc_n6;\n" in noter

    main = generated(d)
    # Lue avant la boucle qui appelle « Noter », utilisée après : la lecture garde la valeur d'avant les appels.
    assert "    // Lecture de « compteur » [n9]\n    const int32_t compteur_n9 = flg::compteur;\n" in main
    assert "    const int32_t sub_n8 = flg::compteur - compteur_n9;\n" in main
    # « gain » n'est écrite nulle part dans le projet : aucune copie, même autour d'un appel.
    assert "    gain_lu = flg::gain;\n" in main
    strict(d)

    # main.cpp ne connaît que les entrées et les sorties du VI principal.
    assert "flg::" not in generated(d, "main.cpp")


def test_constantes_du_projet(tmp_path):
    """Une globale constante se lit partout et ne s'écrit nulle part ; elle tient dans l'en-tête généré."""
    constantes = [
        {"id": "g1", "name": "seuil (V)", "type": "f64", "default": 4.5, "const": True, "description": "en dessous, on\nrejette"},
        {"id": "g2", "name": "essais", "type": "i32", "default": 3, "const": True},
        {"id": "g3", "name": "unité", "type": "string", "default": "V", "const": True},
        {"id": "g4", "name": "paliers", "type": "f64[]", "default": [1, 2.5], "const": True},
        {"id": "g5", "name": "vide", "type": "string", "const": True},
        {"id": "g6", "name": "relevés", "type": "i32", "default": 0},
    ]
    sub = ([rd("n1", "g6", 20, 20), rd("n2", "g2", 20, 80), node("n3", "num.add", 140, 40), wr("n4", "g6", 260, 40)],
           [wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "in"))])
    main = ([
        rd("n1", "g1", 20, 20), node("n2", "subvi", 20, 80, vi="Compter"), node("n3", "console.print", 300, 20),
        rd("n4", "g3", 20, 140), node("n5", "console.print", 300, 140), rd("n6", "g4", 20, 200), node("n7", "arr.sum", 160, 200),
        wr("n8", "v1", 300, 200), rd("n9", "g6", 160, 260), wr("n10", "v2", 300, 260), rd("n11", "g5", 20, 320), node("n12", "console.print", 300, 320),
    ], [
        wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n4", "out"), ("n5", "x")), wire(3, ("n6", "out"), ("n7", "a")),
        wire(4, ("n7", "out"), ("n8", "in")), wire(5, ("n9", "out"), ("n10", "in")), wire(6, ("n11", "out"), ("n12", "x")),
    ], [var("v1", "somme", scope="out"), var("v2", "relevés lus", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main, "Compter": sub}, globals=constantes)
    assert code == 0, out
    assert program_output(out) == ["4.5", "V", "", "somme = 3.5", "relevés lus = 3"]

    assert generated(d, "fl_globals.h").split("namespace flg {")[1] == (
        "\n\n"
        "// Constantes du projet.\n"
        "inline constexpr double seuil_V = 4.5;   // « seuil (V) » : en dessous, on rejette\n"
        "inline constexpr int32_t essais = 3;   // « essais »\n"
        "inline const std::string unite = \"V\";   // « unité »\n"
        "inline const std::vector<double> paliers{1.0, 2.5};   // « paliers »\n"
        "inline const std::string vide;   // « vide »\n"
        "\n"
        "// Communes à tous les VI du projet ; chacune part de sa valeur initiale au lancement du programme.\n"
        "extern int32_t releves;   // « relevés »\n"
        "\n}  // namespace flg\n")
    assert generated(d, "fl_globals.cpp").split("namespace flg {")[1] == "\n\nint32_t releves = 0;\n\n}  // namespace flg\n"
    # Lue avant un appel de sous-VI et utilisée après : une constante ne change pas, aucune copie.
    assert "    flrt::print(flg::seuil_V);\n" in generated(d)
    strict(d)

    # Que des constantes : le source existe toujours, il n'a rien à définir.
    seules = {"Main": ([rd("n1", "g1", 20, 20), node("n2", "console.print", 200, 20)], [wire(1, ("n1", "out"), ("n2", "x"))])}
    code, out, d = run_project(tmp_path, seules, name="Seules", globals=constantes[:2])
    assert code == 0, out
    assert program_output(out) == ["4.5"]
    assert "// Ce projet n'a que des constantes" in generated(d, "fl_globals.cpp")
    strict(d)

    # Écrire dans une constante : refusé, câblé ou non.
    ecrit = {"Main": ([const("n1", "f64", 1, 20, 20), wr("n2", "g1", 160, 20), wr("n3", "g2", 160, 80)], [wire(1, ("n1", "out"), ("n2", "in"))])}
    code, out = check(tmp_path, ecrit, name="Ecrit", globals=constantes)
    assert code == 1
    assert "erreur [Main / n2] : « seuil (V) » est une constante du projet : elle se lit, elle ne s'écrit pas." in out
    assert "erreur [Main / n3] : « essais » est une constante du projet : elle se lit, elle ne s'écrit pas." in out
    assert out.count("erreur [") == 2 and "avertissement" not in out, out


def test_globales_d_un_projet_d_avant_la_0_5(tmp_path):
    """La 0.4 rangeait les globales dans project.json : elles y sont encore lues, tant que globals.json n'existe pas."""
    code, out, d = run_project(tmp_path, projet_avec_globales(), legacy_globals=GLOBALS)
    assert code == 0, out
    assert program_output(out)[0] == "appels = 13"
    assert not os.path.exists(os.path.join(d, "globals.json"))

    # Les deux à la fois : le fichier dédié fait foi, et on le dit.
    autres = [dict(g, default=100) if g["id"] == "g1" else g for g in GLOBALS]
    code, out, d = run_project(tmp_path, projet_avec_globales(), name="Deux", globals=autres, legacy_globals=GLOBALS)
    assert code == 0, out
    assert program_output(out)[0] == "appels = 103"
    assert "project.json : sa liste « globals » est ignorée, les variables globales sont dans globals.json" in out

    # Fichier illisible ou d'un format à venir : signalé, et le projet n'a alors aucune globale.
    d = make_project(str(tmp_path), projet_avec_globales(), name="Casse", globals=GLOBALS)
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        f.write("{ pas du JSON")
    code, out = cli("check", d)
    assert code == 1 and "globals.json : " in out and "Cette variable n'existe plus" in out
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 99, "variables": GLOBALS}, f)
    code, out = cli("check", d)
    assert code == 1 and "globals.json : format plus récent que cette version de l'outil" in out


def test_globale_inconnue_ou_masquee(tmp_path):
    """Un accès désigne d'abord une variable du VI, puis une globale du projet ; sinon, c'est une erreur."""
    vis = {"Main": ([rd("n1", "g1", 20, 20), show("n2", 140, 20), rd("n3", "g7", 20, 80), show("n4", 140, 80)],
                    [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x"))], [var("g1", "locale", "string", default="du VI")])}
    code, out = check(tmp_path, vis, globals=GLOBALS)
    assert code == 1
    assert "erreur [Main / n3] : Cette variable n'existe plus : choisissez-en une autre." in out and out.count("erreur") == 1

    vis["Main"] = (vis["Main"][0][:2], vis["Main"][1][:1], vis["Main"][2])
    code, out, d = run_project(tmp_path, vis, globals=GLOBALS)
    assert code == 0, out
    assert program_output(out) == ["du VI"]
    # Le projet déclare des globales : leurs fichiers sont produits même si ce VI ne s'en sert pas.
    assert os.path.exists(os.path.join(d, "build", "gen", "fl_globals.cpp")) and "fl_globals.h" not in generated(d)


def test_globales_mal_definies(tmp_path):
    vis = {"Main": ([rd("n1", "g1", 20, 20), show("n2", 140, 20)], [wire(1, ("n1", "out"), ("n2", "x"))])}
    code, out = check(tmp_path, vis, globals=[
        {"id": "g1", "name": "a", "type": "f64"}, {"id": "g2", "name": "a", "type": "i32"}, {"id": "g3", "name": "", "type": "bool"},
        {"id": "g1", "name": "double", "type": "f64"}, {"name": "sans identifiant", "type": "f64"}, {"id": "g4", "name": "auto ?", "type": "auto"},
    ])
    assert code == 1
    assert "Deux variables globales du projet portent le nom « a »." in out
    assert "Une variable globale du projet n'a pas de nom." in out
    assert out.count("variable globale sans identifiant, ou identifiant en double") == 2


def test_condition_dont_un_seul_cas_agit(tmp_path):
    """Un cas vide ne s'écrit pas dans le C++ : ni « else » vide, ni « if » vide."""
    def program(frames):
        case = struct("n2", "case", 160, 20, 240, 120, frames=frames)
        return {"Main": ([rd("n1", "v1", 20, 40), case], [wire(1, ("n1", "out"), ("n2", "sel"))], [var("v1", "actif", "bool", "in", True)])}

    dire = lambda nid, texte: ([const(nid + "a", "string", texte, 20, 40), show(nid + "b", 130, 30)], [wire(nid, (nid + "a", "out"), (nid + "b", "x"))])
    code, out, d = run_project(tmp_path / "a", program([dire("10", "oui"), ([], [])]))
    assert code == 0 and program_output(out) == ["oui"]
    assert '    if (actif) {\n        // Afficher [10b]\n        flrt::print(std::string("oui"));\n    }\n}\n' in generated(d)
    code, out, d = run_project(tmp_path / "b", program([([], []), dire("10", "non")]))
    assert code == 0 and program_output(out) == []
    assert '    if (!actif) {\n        // Afficher [10b]\n        flrt::print(std::string("non"));\n    }\n}\n' in generated(d)
    assert run_exe(d, "--actif=false")[1] == "non\n"
    code, out, d = run_project(tmp_path / "c", program([dire("10", "oui"), dire("11", "non")]))
    assert code == 0 and "    } else {\n" in generated(d)
    strict(d)


# --- anciens VI -----------------------------------------------------------------------------------

def test_commandes_et_indicateurs_convertis(tmp_path):
    """Un VI d'avant la version 0.4 : chaque commande devient une entrée lue, chaque indicateur une sortie écrite.
    La variable prend l'identifiant du nœud : les appels existants du VI restent câblés."""
    carre = ([
        node("n1", "control", 0, 0, label="x", dataType="i32", default=3), node("n2", "num.mul", 100, 0),
        node("n3", "indicator", 200, 0, label="x²", dataType="auto"), node("n4", "indicator", 200, 60, label="x", dataType="f64"),
        node("n5", "indicator", 200, 120, label="sans fil", dataType="string"),
    ], [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n1", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n3", "in")), wire(4, ("n1", "out"), ("n4", "in"))])
    main = ([
        node("n1", "const.i32", 0, 0, value=7), node("n2", "subvi", 100, 0, vi="Carre"),
        node("n3", "console.print", 300, 0), node("n4", "console.print", 300, 60), node("n5", "console.print", 300, 120),
    ], [wire(1, ("n1", "out"), ("n2", "n1")), wire(2, ("n2", "n3"), ("n3", "x")), wire(3, ("n2", "n4"), ("n4", "x")), wire(4, ("n2", "n5"), ("n5", "x"))])
    code, out, d = run_project(tmp_path, {"Main": main, "Carre": carre})
    assert code == 0, out
    assert program_output(out) == ["49", "7", ""]
    assert "avertissement [Carre / n5] : Rien n'est câblé sur cette écriture de « sans fil »" in out
    # L'indicateur « x », homonyme de la commande, a pris un nom à lui : un nom, une variable.
    assert "void vi_Carre(int32_t x, int32_t& x_out, double& x_sortie, std::string& sans_fil);" in generated(d, "vi_Carre.h")
    assert "//   Sorties : x² (int32_t), x (sortie) (double), sans fil (std::string)\n" in generated(d, "vi_Carre.h")
    cpp = generated(d, "vi_Carre.cpp")
    assert "    // Valeur initiale des sorties\n    sans_fil = std::string(\"\");\n" in cpp
    assert "    // Écriture de « x (sortie) » [n4]\n    x_sortie = static_cast<double>(x);\n" in cpp
    strict(d)


def test_formats_et_variables(tmp_path):
    """Le fichier d'un VI dit ce qu'il contient : le format 4 n'apparaît qu'avec des variables ; un format inconnu est écarté."""
    vis = {"Main": ([rd("n1", "v1", 20, 20), show("n2", 140, 20)], [wire(1, ("n1", "out"), ("n2", "x"))], [var("v1", "x", "f64", "in", 1.5)])}
    d = make_project(str(tmp_path), vis)
    path = os.path.join(d, "Main.vi.json")
    data = json.load(open(path, encoding="utf-8"))
    assert data["format"] == 4
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["1.5"], out
    # Une table de variables mal formée est refusée, plutôt que lue à moitié.
    for bad, message in (
        ([{"name": "x", "type": "f64"}], "variable sans identifiant"),
        ([{"id": "v1", "name": "x"}, {"id": "v1", "name": "y"}], "identifiant de variable en double : v1"),
    ):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(data, variables=bad), f)
        code, out = cli("check", d)
        assert message in out and "0 VI" in out, out
    # Portée ou type inconnus : ramenés à une variable locale de type automatique.
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(data, variables=[{"id": "v1", "name": "x", "type": "complexe", "scope": "ailleurs"}]), f)
    code, out = cli("check", d)
    assert code == 1 and "Le type de la variable « x » est indéterminé" in out
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(data, format=99), f)
    code, out = cli("check", d)
    assert "format de VI plus récent que cette version de l'outil" in out and "0 VI" in out


def test_sortie_sans_acces(tmp_path):
    """Une sortie reste dans la signature du VI même si plus rien n'y accède (fichier modifié à la main) :
    il lui faut un type. Déclaré, elle rend sa valeur initiale ; automatique, c'est une erreur."""
    vis = {"Main": ([const("n1", "i32", 1, 20, 20), show("n2", 140, 20)], [wire(1, ("n1", "out"), ("n2", "x"))],
                    [var("v1", "oubliée", "auto", "out"), var("v2", "locale oubliée")])}
    code, out = check(tmp_path, vis)
    assert code == 1 and out.count("erreur") == 1
    assert "erreur [Main] : Le type de la variable « oubliée » est indéterminé" in out
    vis["Main"][2][0]["type"] = "string"
    vis["Main"][2][0]["default"] = "rien"
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["1", "oubliée = rien"]
    assert "locale_oubliee" not in generated(d)
    strict(d)


def test_bloc_dont_rien_n_utilise_la_sortie(tmp_path):
    """Un calcul laissé en plan pendant qu'on construit le diagramme : le C++ reste sans avertissement."""
    vis = {"Main": ([rd("n1", "v1", 20, 20), node("n2", "num.inc", 140, 10), rd("n3", "v1", 20, 80), node("n4", "cmp.gt", 140, 70), const("n5", "f64", 1, 20, 120)],
                    [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x")), wire(3, ("n5", "out"), ("n4", "y"))],
                    [var("v1", "x", "f64", "in", 1.5)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    cpp = generated(d)
    assert "    [[maybe_unused]] const double inc_n2 = x + 1;\n" in cpp and "    [[maybe_unused]] const bool gt_n4 = x > 1.0;\n" in cpp
    strict(d)


def test_variable_reecrite_telle_quelle(tmp_path):
    """Une lecture câblée droit sur l'écriture de la même variable ne fait rien : aucun « x = x; » dans
    le C++, que clang signalerait. Trouvé par les programmes tirés au hasard de test_execution_random.py."""
    vis = {"Main": ([rd("n1", "v1", 20, 20), wr("n2", "v1", 160, 20), rd("n3", "g1", 20, 80), wr("n4", "g1", 160, 80),
                     rd("n5", "v2", 20, 140), wr("n6", "v2", 160, 140),
                     rd("n7", "v1", 300, 20), show("n8", 420, 20), rd("n9", "g1", 300, 80), show("n10", 420, 80)],
                    [wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n4", "in")), wire(3, ("n5", "out"), ("n6", "in")),
                     wire(4, ("n7", "out"), ("n8", "x")), wire(5, ("n9", "out"), ("n10", "x"))],
                    [var("v1", "x", "i32", "local", 3), var("v2", "résultat", "f64", "out", 2.5)])}
    code, out, d = run_project(tmp_path, vis, globals=[{"id": "g1", "name": "compteur", "type": "i32", "default": 8}])
    assert code == 0, out
    assert program_output(out) == ["3", "8", "résultat = 2.5"]
    cpp = generated(d)
    assert " = x;" not in cpp and "flg::compteur = " not in cpp and "resultat = resultat" not in cpp
    assert "    resultat = 2.5;\n" in cpp                  # la sortie garde sa valeur initiale
    strict(d)
