"""Tests des tableaux : types, blocs, tunnels indexés des boucles, génération C++, exécution réelle.

    python3 -m pytest tests/test_arrays.py
"""
import glob
import json
import os
import re
import subprocess

import pytest

from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct


def ctl(nid, label, typ, default, x=20, y=60):
    return node(nid, "control", x, y, label=label, dataType=typ, default=default)


def ind(nid, label, x=600, y=60, typ="auto"):
    return node(nid, "indicator", x, y, label=label, dataType=typ)


def run_exe(d, *args):
    r = subprocess.run([os.path.join(d, "build", "bin", "P"), *args], capture_output=True, text=True, timeout=20)
    return r.returncode, r.stdout, r.stderr


# Les macros les plus gênantes de <windows.h> : voir ce fichier.
HOSTILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "winstub", "macros_hostiles.h")


def project_standard(d):
    """La norme du C++ d'un projet (0.28) : celle de son project.json, le C++17 à défaut."""
    try:
        with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
            return json.load(f).get("standard", "c++17")
    except (OSError, ValueError):
        return "c++17"


def strict(d, *defines, only=None):
    """Le code généré et le runtime se compilent sans le moindre avertissement, avec g++ et clang++.
    defines : symboles à définir (-DFL_DEBUG pour le mode Débogage). only : ces sources-là seulement (un programme à
    fenêtre : le transport de sa fenêtre a ses propres bancs, tests/test_ihm_transport.py).

    Troisième passe : les mêmes fichiers, lus après les macros de <windows.h> (min, max, far, near…),
    comme dans un projet dont un bloc C++ l'inclut avant le runtime. Les en-têtes standard sont lus
    d'abord : c'est notre code qui doit résister à ces macros, pas la bibliothèque de g++."""
    gen = os.path.join(d, "build", "gen")
    windows_only = {"<windows.h>", "<winsock2.h>", "<ws2tcpip.h>", "<shellapi.h>", "<winhttp.h>", "<dwrite.h>"}   # sous #if defined(_WIN32) (0.30, 0.36 ; la fenêtre de bureau, après la 0.62)
    macos_only = {"<sys/sysctl.h>", "<mach-o/dyld.h>"}   # sous #if defined(__APPLE__) (la famille Système, 0.48 ; les bibliothèques, 0.49)
    std = "-std=" + project_standard(d)   # la norme du projet (0.28)
    flags = [std, "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror", *defines, "-I", gen, "-c", "-o", os.devnull]
    code = ["-I", os.path.join(d, "code")] if os.path.isdir(os.path.join(d, "code")) else []   # les en-têtes libres du projet
    flags += code
    standard = set()
    for path in glob.glob(os.path.join(gen, "*")):
        if path.endswith((".h", ".hpp", ".cpp")):
            with open(path, encoding="utf-8") as f:
                standard.update(re.findall(r"^[ \t]*#[ \t]*include[ \t]*(<[^>\n]+>)", f.read(), re.M))
    standard -= windows_only | macos_only
    before = os.path.join(d, "build", "avant_windows.h")
    with open(before, "w", encoding="utf-8") as f:
        f.write("".join(f"#include {header}\n" for header in sorted(standard)))
    for source in sorted(glob.glob(os.path.join(gen, "*.cpp"))):
        if only is not None and os.path.basename(source) not in only:
            continue
        for compiler in ("g++", "clang++"):
            r = subprocess.run([compiler, *flags, source], capture_output=True, text=True, timeout=120)
            assert r.returncode == 0, f"{compiler} {os.path.basename(source)} :\n{r.stderr}"
        r = subprocess.run(["g++", std, "-fsyntax-only", *defines, "-I", gen, *code, "-include", before, "-include", HOSTILE, source],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, f"après les macros de <windows.h>, {os.path.basename(source)} :\n{r.stderr}"


def test_la_passe_des_macros_de_windows_voit_ce_qu_elle_doit_voir(tmp_path):
    """Contrôle de strict() lui-même : un std::max écrit sans précaution, une variable nommée « far »
    ne passent pas ; les mêmes, écrits comme dans le runtime, passent."""
    gen = tmp_path / "build" / "gen"
    gen.mkdir(parents=True)
    source = gen / "essai.cpp"
    source.write_text("#include <algorithm>\nint plus_grand(int a, int b) { return (std::max)(a, b); }\n", encoding="utf-8")
    strict(str(tmp_path))
    for text in ("#include <algorithm>\nint plus_grand(int a, int b) { return std::max(a, b); }\n",
                 "int distance() { const int far = 3; return far + 1; }\n",
                 "#include <limits>\nint borne() { return std::numeric_limits<int>::max(); }\n"):
        source.write_text(text, encoding="utf-8")
        with pytest.raises(AssertionError, match="après les macros de <windows.h>"):
            strict(str(tmp_path))


def carres():
    """Carré de chaque mesure : une boucle For qui indexe un tableau en entrée et en réunit un en sortie."""
    loop = struct("n2", "for", 200, 40, 260, 140, tunnels=[("t1", "in", 60, "index"), ("t2", "out", 60, "index"), ("t3", "out", 100)], frames=[([
        node("n3", "num.mul", 80, 40),
    ], [
        wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n2", "t1"), ("n3", "y")),
        wire(12, ("n3", "out"), ("n2", "t2")), wire(13, ("n2", "i"), ("n2", "t3")),
    ])])
    return ([
        ctl("n1", "mesures", "f64[]", [1, 2.5, 4]), loop,
        ind("n4", "carrés", 520, 60), ind("n5", "dernier indice", 520, 140),
    ], [
        wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n4", "in")), wire(3, ("n2", "t3"), ("n5", "in")),
    ])


# --- tunnels indexés ------------------------------------------------------------------------------

def test_boucle_for_indexee(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": carres()})
    assert code == 0, out
    assert program_output(out) == ["carrés = [1, 6.25, 16]", "dernier indice = 2"]

    # N n'est pas câblé : le tableau fixe le nombre d'itérations.
    assert run_exe(d, "--mesures=3,4")[1] == "carrés = [9, 16]\ndernier indice = 1\n"
    assert run_exe(d, "--mesures=-1.5")[1] == "carrés = [2.25]\ndernier indice = 0\n"
    # Tableau vide : aucune itération, tableau vide en sortie, valeur par défaut pour le tunnel ordinaire.
    assert run_exe(d, "--mesures=")[1] == "carrés = []\ndernier indice = 0\n"

    cpp = generated(d)
    assert "void vi_Main(const std::vector<double>& mesures, std::vector<double>& carres, int32_t& dernier_indice)" in cpp
    assert (
        "    // Boucle For [n2]\n"
        "    const int32_t n_n2 = flrt::size(mesures);\n"
        "    std::vector<double> tunnel_n2_t2;   // tunnel de sortie indexé : une valeur par itération\n"
        "    int32_t tunnel_n2_t3{};   // tunnel de sortie\n"
        "    for (int32_t i_n2 = 0; i_n2 < n_n2; ++i_n2) {\n"
        "        const double elem_n2_t1 = flrt::at(mesures, i_n2);\n"
        "\n"
        "        // Multiplier [n3]\n"
        "        const double mul_n3 = elem_n2_t1 * elem_n2_t1;\n"
        "\n"
        "        tunnel_n2_t2.push_back(mul_n3);\n"
        "        tunnel_n2_t3 = i_n2;\n"
        "    }\n"
    ) in cpp
    assert "#include <vector>" in generated(d, "vi_Main.h")
    main = generated(d, "main.cpp")
    assert 'const std::vector<double> mesures = args.get_f64_array("mesures", std::vector<double>{1.0, 2.5, 4.0});' in main
    strict(d)

    code, text, _ = run_exe(d, "--help")
    assert code == 0
    assert "Usage : P [--mesures=<v1,v2,…>]" in text
    assert "--mesures   mesures (tableau de flottants (DBL), défaut : 1,2.5,4)" in text


def test_boucle_for_n_et_plusieurs_tableaux(tmp_path):
    """N et deux tableaux indexés : la boucle s'arrête au plus petit des trois ; la borne N intérieure le donne."""
    loop = struct("n4", "for", 220, 20, 280, 200, tunnels=[
        ("a", "in", 70, "index"), ("b", "in", 110, "index"), ("s", "out", 70, "index"), ("c", "out", 150),
    ], frames=[([
        node("n5", "num.add", 90, 60),
    ], [
        wire(10, ("n4", "a"), ("n5", "x")), wire(11, ("n4", "b"), ("n5", "y")), wire(12, ("n5", "out"), ("n4", "s")),
        wire(13, ("n4", "n"), ("n4", "c")),
    ])])
    vis = {"Main": ([
        ctl("n1", "N", "i32", 10, 20, 40), ctl("n2", "a", "i32[]", [1, 2, 3], 20, 90), ctl("n3", "b", "f64[]", [0.5, 0.5, 0.5, 0.5, 0.5], 20, 130),
        loop, ind("n6", "sommes", 580, 90), ind("n7", "tours", 580, 170),
    ], [
        wire(1, ("n1", "out"), ("n4", "n")), wire(2, ("n2", "out"), ("n4", "a")), wire(3, ("n3", "out"), ("n4", "b")),
        wire(4, ("n4", "s"), ("n6", "in")), wire(5, ("n4", "c"), ("n7", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["sommes = [1.5, 2.5, 3.5]", "tours = 3"]
    assert run_exe(d, "--N=2")[1] == "sommes = [1.5, 2.5]\ntours = 2\n"
    assert run_exe(d, "--a=1,2,3,4,5,6,7", "--N=6")[1] == "sommes = [1.5, 2.5, 3.5, 4.5, 5.5]\ntours = 5\n"
    assert run_exe(d, "--N=-4")[1] == "sommes = []\ntours = 0\n"
    cpp = generated(d)
    assert "    const int32_t n_n4 = flrt::fewest(N, flrt::size(a), flrt::size(b));\n" in cpp
    assert "        const int32_t elem_n4_a = flrt::at(a, i_n4);\n        const double elem_n4_b = flrt::at(b, i_n4);\n" in cpp
    assert "        const double add_n5 = static_cast<double>(elem_n4_a) + elem_n4_b;\n" in cpp
    assert "        tunnel_n4_c = n_n4;\n" in cpp
    strict(d)


def test_tunnel_indexe_non_lu(tmp_path):
    """Un tableau indexé fixe le nombre d'itérations même si la boucle ne lit pas ses éléments."""
    loop = struct("n2", "for", 200, 40, 240, 120, tunnels=[("t1", "in", 50, "index"), ("t2", "shift", 90)], frames=[([
        node("n3", "num.inc", 80, 70),
    ], [wire(10, ("n2", "t2"), ("n3", "x")), wire(11, ("n3", "out"), ("n2", "t2"))])])
    vis = {"Main": ([
        ctl("n1", "noms", "string[]", ["a", "b", "c", "d"]), loop, node("n4", "const.i32", 100, 140, value=0), ind("n5", "compte", 520, 120),
    ], [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n4", "out"), ("n2", "t2")), wire(3, ("n2", "t2"), ("n5", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["compte = 4"]
    assert run_exe(d, "--noms=x,y")[1] == "compte = 2\n"
    cpp = generated(d)
    assert "const int32_t n_n2 = flrt::size(noms);" in cpp and "elem_n2_t1" not in cpp
    strict(d)


def test_boucle_while_indexee(tmp_path):
    """Boucle While : l'indexation ne limite pas les itérations ; passé la fin du tableau, l'élément vaut 0."""
    loop = struct("n3", "while", 200, 30, 300, 180, tunnels=[("t1", "in", 50, "index"), ("t2", "in", 130), ("t3", "out", 50, "index")], frames=[([
        node("n4", "num.inc", 60, 100), node("n5", "cmp.ge", 160, 110),
    ], [
        wire(10, ("n3", "i"), ("n4", "x")), wire(11, ("n4", "out"), ("n5", "x")), wire(12, ("n3", "t2"), ("n5", "y")),
        wire(13, ("n5", "out"), ("n3", "stop")), wire(14, ("n3", "t1"), ("n3", "t3")),
    ])])
    vis = {"Main": ([
        ctl("n1", "valeurs", "i32[]", [7, 8, 9], 20, 70), ctl("n2", "tours", "i32", 5, 20, 150), loop, ind("n6", "lues", 580, 70),
    ], [wire(1, ("n1", "out"), ("n3", "t1")), wire(2, ("n2", "out"), ("n3", "t2")), wire(3, ("n3", "t3"), ("n6", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["lues = [7, 8, 9, 0, 0]"]
    assert run_exe(d, "--tours=2")[1] == "lues = [7, 8]\n"
    assert run_exe(d, "--tours=0")[1] == "lues = [7]\n"   # le corps d'une boucle While s'exécute au moins une fois
    cpp = generated(d)
    assert "    for (int32_t i_n3 = 0;; i_n3 = flrt::next_index(i_n3)) {\n        const int32_t elem_n3_t1 = flrt::at(valeurs, i_n3);\n" in cpp
    assert "        tunnel_n3_t3.push_back(elem_n3_t1);\n        if (ge_n5) break;\n" in cpp
    strict(d)


def table():
    """Table de multiplication : deux boucles For emboîtées, un tableau à deux dimensions en sortie."""
    inner = struct("n4", "for", 60, 30, 220, 120, tunnels=[("t1", "in", 60), ("t2", "out", 60, "index")], frames=[([
        node("n5", "num.mul", 70, 40),
    ], [
        wire(21, ("n4", "t1"), ("n5", "x")), wire(22, ("n4", "i"), ("n5", "y")), wire(23, ("n5", "out"), ("n4", "t2")),
    ])])
    outer = struct("n2", "for", 140, 30, 360, 200, tunnels=[("t1", "in", 60), ("t2", "out", 90, "index")], frames=[([inner], [
        wire(11, ("n2", "t1"), ("n4", "n")), wire(12, ("n2", "i"), ("n4", "t1")), wire(13, ("n4", "t2"), ("n2", "t2")),
    ])])
    return ([
        ctl("n1", "taille", "i32", 3, 20, 50), outer, ind("n6", "table", 580, 110),
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n1", "out"), ("n2", "t1")), wire(3, ("n2", "t2"), ("n6", "in"))])


def test_tableau_a_deux_dimensions(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": table()})
    assert code == 0, out
    assert program_output(out) == ["table = [[0, 0, 0], [0, 1, 2], [0, 2, 4]]"]
    assert run_exe(d, "--taille=0")[1] == "table = []\n"
    cpp = generated(d)
    assert "void vi_Main(int32_t taille, std::vector<std::vector<int32_t>>& table)" in cpp
    assert "    std::vector<std::vector<int32_t>> tunnel_n2_t2;" in cpp
    assert "        std::vector<int32_t> tunnel_n4_t2;" in cpp
    assert "            tunnel_n4_t2.push_back(mul_n5);\n        }\n\n        tunnel_n2_t2.push_back(tunnel_n4_t2);\n    }\n" in cpp
    strict(d)


def test_parcours_d_un_tableau_a_deux_dimensions(tmp_path):
    """Deux tunnels indexés en cascade : la boucle extérieure parcourt les rangées, l'intérieure leurs éléments."""
    inner = struct("n4", "for", 60, 30, 240, 130, tunnels=[("t1", "in", 60, "index"), ("acc", "shift", 100)], frames=[([
        node("n5", "num.add", 90, 60),
    ], [
        wire(21, ("n4", "t1"), ("n5", "x")), wire(22, ("n4", "acc"), ("n5", "y")), wire(23, ("n5", "out"), ("n4", "acc")),
    ])])
    outer = struct("n2", "for", 160, 30, 380, 220, tunnels=[("t1", "in", 90, "index"), ("t2", "out", 130, "index")], frames=[([
        inner, node("n6", "const.f64", 10, 150, value=0),
    ], [
        wire(11, ("n2", "t1"), ("n4", "t1")), wire(12, ("n6", "out"), ("n4", "acc")), wire(13, ("n4", "acc"), ("n2", "t2")),
    ])])
    vis = {"Main": ([
        ctl("n1", "matrice", "f64[][]", [[1, 2, 3], [4.5], []], 20, 110), outer, ind("n7", "sommes des rangées", 620, 150),
        node("n8", "arr.size", 200, 300), ind("n9", "rangées", 400, 320),
        node("n10", "arr.index", 200, 380, ), node("n11", "const.i32", 120, 420, value=1), ind("n12", "rangée 1", 400, 400),
    ], [
        wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n7", "in")),
        wire(3, ("n1", "out"), ("n8", "a")), wire(4, ("n8", "out"), ("n9", "in")),
        wire(5, ("n1", "out"), ("n10", "a")), wire(6, ("n11", "out"), ("n10", "i")), wire(7, ("n10", "out"), ("n12", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["sommes des rangées = [6, 4.5, 0]", "rangées = 3", "rangée 1 = [4.5]"]
    cpp = generated(d)
    assert "        const std::vector<double> elem_n2_t1 = flrt::at(matrice, i_n2);\n" in cpp
    assert "            const double elem_n4_t1 = flrt::at(elem_n2_t1, i_n4);\n" in cpp
    # Un tableau à deux dimensions ne se lit pas sur la ligne de commande : sa valeur par défaut est conservée.
    main = generated(d, "main.cpp")
    # Le type une seule fois, les rangées entre accolades (0.18).
    assert "const std::vector<std::vector<double>> matrice{{1.0, 2.0, 3.0}, {4.5}, {}};" in main
    assert "--matrice" not in main
    strict(d)


class Build:
    """Construit un diagramme bloc après bloc ; les indicateurs sortent dans l'ordre de leur création."""

    def __init__(self):
        self.nodes, self.wires = [], []

    def add(self, typ, **props):
        nid = f"n{len(self.nodes) + 1}"
        self.nodes.append(node(nid, typ, 20 * len(self.nodes), 20 * len(self.nodes), **props))
        return nid

    def link(self, src, dst):
        self.wires.append(wire(len(self.wires) + 1, src, dst))

    def block(self, typ, inputs=None, out="out", **props):
        """Pose un bloc et câble ses entrées ({broche: source}) ; renvoie sa sortie."""
        nid = self.add(typ, **props)
        for pin, src in (inputs or {}).items():
            self.link(src, (nid, pin))
        return (nid, out)

    def const(self, typ, value):
        return (self.add("const." + typ, value=value), "out")

    def control(self, label, typ, default):
        return (self.add("control", label=label, dataType=typ, default=default), "out")

    def show(self, label, src, typ="auto"):
        self.link(src, (self.add("indicator", label=label, dataType=typ), "in"))

    def vi(self):
        return (self.nodes, self.wires)


# --- blocs ----------------------------------------------------------------------------------------

def test_blocs_de_tableau(tmp_path):
    b = Build()
    a = b.const("f64_array", [3, 1.5, 2])
    ints = b.const("i32_array", [4, -2, 9, 4])
    noms = b.const("string_array", ["b", "a"])
    bools = b.const("bool_array", [True, False])
    vide = b.const("f64_array", [])
    b.show("taille", b.block("arr.size", {"a": a}))
    b.show("élément 1", b.block("arr.index", {"a": a, "i": b.const("i32", 1)}))
    b.show("hors limites", b.block("arr.index", {"a": a, "i": b.const("i32", 7)}))
    b.show("indice négatif", b.block("arr.index", {"a": noms, "i": b.const("i32", -1)}))
    b.show("premier", b.block("arr.index", {"a": noms}))
    b.show("remplacé", b.block("arr.replace", {"a": ints, "i": b.const("i32", 1), "x": b.const("i32", 5)}))
    b.show("remplacé hors limites", b.block("arr.replace", {"a": ints, "i": b.const("i32", 4), "x": b.const("i32", 5)}))
    b.show("ajouté", b.block("arr.append", {"a": noms, "x": b.const("string", "c")}))
    b.show("concaténé", b.block("arr.concat", {"a": a, "b": a}))
    b.show("sous-tableau", b.block("arr.subset", {"a": ints, "start": b.const("i32", 1), "count": b.const("i32", 2)}))
    b.show("sous-tableau trop long", b.block("arr.subset", {"a": ints, "start": b.const("i32", 3), "count": b.const("i32", 9)}))
    b.show("sous-tableau ailleurs", b.block("arr.subset", {"a": ints, "start": b.const("i32", -5), "count": b.const("i32", -1)}))
    b.show("initialisé", b.block("arr.init", {"x": b.const("bool", True), "n": b.const("i32", 3)}))
    b.show("rampe", b.block("arr.ramp", {"n": b.const("i32", 4)}))
    b.show("rampe décroissante", b.block("arr.ramp", {"start": b.const("f64", 1), "step": b.const("f64", -0.25), "n": b.const("i32", 3)}))
    b.show("somme", b.block("arr.sum", {"a": ints}))
    b.show("somme flottante", b.block("arr.sum", {"a": a}))
    b.show("moyenne", b.block("arr.mean", {"a": ints}))
    b.show("moyenne du vide", b.block("arr.mean", {"a": vide}))
    mm = b.block("arr.minmax", {"a": a})[0]
    for pin in ("max", "imax", "min", "imin"):
        b.show(pin, (mm, pin))
    b.show("max du vide", (b.block("arr.minmax", {"a": vide})[0], "imax"))
    b.show("trié", b.block("arr.sort", {"a": a}))
    b.show("noms triés", b.block("arr.sort", {"a": noms}))
    b.show("inversé", b.block("arr.reverse", {"a": ints}))
    b.show("trouvé", b.block("arr.search", {"a": ints, "x": b.const("i32", 4)}))
    b.show("introuvable", b.block("arr.search", {"a": noms, "x": b.const("string", "z")}))
    b.show("texte", b.block("arr.to_string", {"a": bools}))
    b.block("console.print", {"x": b.block("arr.init", {"x": a, "n": b.const("i32", 2)})})
    code, out, d = run_project(tmp_path, {"Main": b.vi()})
    assert code == 0, out
    assert program_output(out) == [
        "[[3, 1.5, 2], [3, 1.5, 2]]",
        "taille = 3", "élément 1 = 1.5", "hors limites = 0", "indice négatif = ", "premier = b",
        "remplacé = [4, 5, 9, 4]", "remplacé hors limites = [4, -2, 9, 4]", 'ajouté = ["b", "a", "c"]',
        "concaténé = [3, 1.5, 2, 3, 1.5, 2]", "sous-tableau = [-2, 9]", "sous-tableau trop long = [4]", "sous-tableau ailleurs = []",
        "initialisé = [true, true, true]", "rampe = [0, 1, 2, 3]", "rampe décroissante = [1, 0.75, 0.5]",
        "somme = 15", "somme flottante = 6.5", "moyenne = 3.75", "moyenne du vide = 0",
        "max = 3", "imax = 0", "min = 1.5", "imin = 1", "max du vide = -1",
        "trié = [1.5, 2, 3]", 'noms triés = ["a", "b"]', "inversé = [4, 9, -2, 4]",
        "trouvé = 0", "introuvable = -1", "texte = [true, false]",
    ]
    cpp = generated(d)
    # Une constante tableau : son type une seule fois, ses chaînes sans std::string (0.18).
    assert "    const std::vector<double> f64_array_n1{3.0, 1.5, 2.0};\n" in cpp
    assert "    const std::vector<std::string> string_array_n3{\"b\", \"a\"};\n" in cpp
    assert "    const std::vector<double> f64_array_n5{};\n" in cpp
    assert " = flrt::at(f64_array_n1, 1);\n" in cpp
    assert "const int32_t sum_" in cpp and "const double mean_" in cpp
    assert "const std::vector<std::vector<double>> init_" in cpp
    strict(d)


def test_blocs_sur_tous_les_types_d_elements(tmp_path):
    """Les blocs génériques acceptent booléens, chaînes et tableaux de tableaux."""
    b = Build()
    drapeaux = b.const("bool_array", [True, False, True])
    mots = b.const("string_array", ["poire", "abricot", "pomme"])
    rangee = b.const("i32_array", [3, 1])
    matrice = b.block("arr.append", {"a": b.block("arr.init", {"x": rangee, "n": b.const("i32", 1)}), "x": b.const("i32_array", [2])})
    for label, typ, src in (("drapeaux", "bool", drapeaux), ("mots", "string", mots)):
        b.show(label + " triés", b.block("arr.sort", {"a": src}))
        b.show(label + " inversés", b.block("arr.reverse", {"a": src}))
        b.show(label + " doublés", b.block("arr.concat", {"a": src, "b": src}))
        b.show(label + " milieu", b.block("arr.subset", {"a": src, "start": b.const("i32", 1)}))
        b.show(label + " dernier", b.block("arr.index", {"a": src, "i": b.const("i32", 2)}))
    b.show("drapeau remplacé", b.block("arr.replace", {"a": drapeaux, "i": b.const("i32", 0), "x": b.const("bool", False)}))
    b.show("vrai trouvé", b.block("arr.search", {"a": drapeaux, "x": b.const("bool", True)}))
    b.show("pomme trouvée", b.block("arr.search", {"a": mots, "x": b.const("string", "pomme")}))
    b.show("mots répétés", b.block("arr.init", {"x": b.const("string", "ah"), "n": b.const("i32", 2)}))
    b.show("matrice", matrice)
    b.show("rangées", b.block("arr.size", {"a": matrice}))
    b.show("rangées triées", b.block("arr.sort", {"a": matrice}))
    b.show("rangée trouvée", b.block("arr.search", {"a": matrice, "x": b.const("i32_array", [2])}))
    b.show("matrices égales", b.block("cmp.eq", {"x": matrice, "y": b.block("arr.reverse", {"a": matrice})}))
    b.show("texte de la matrice", b.block("arr.to_string", {"a": matrice}))
    b.show("texte des mots", b.block("arr.to_string", {"a": mots}))
    code, out, d = run_project(tmp_path, {"Main": b.vi()})
    assert code == 0, out
    assert program_output(out) == [
        "drapeaux triés = [false, true, true]", "drapeaux inversés = [true, false, true]",
        "drapeaux doublés = [true, false, true, true, false, true]", "drapeaux milieu = [false]", "drapeaux dernier = true",
        'mots triés = ["abricot", "poire", "pomme"]', 'mots inversés = ["pomme", "abricot", "poire"]',
        'mots doublés = ["poire", "abricot", "pomme", "poire", "abricot", "pomme"]', 'mots milieu = ["abricot"]', "mots dernier = pomme",
        "drapeau remplacé = [false, false, true]", "vrai trouvé = 0", "pomme trouvée = 2", 'mots répétés = ["ah", "ah"]',
        "matrice = [[3, 1], [2]]", "rangées = 2", "rangées triées = [[2], [3, 1]]", "rangée trouvée = 1", "matrices égales = false",
        "texte de la matrice = [[3, 1], [2]]", 'texte des mots = ["poire", "abricot", "pomme"]',
    ]
    strict(d)


def test_conversions_de_tableaux(tmp_path):
    """Entiers et flottants se convertissent élément par élément, comme les valeurs simples."""
    b = Build()
    ints = b.const("i32_array", [4, -2])
    reels = b.const("f64_array", [0.5, 2.5, -1.5])
    b.show("en flottants", ints, "f64[]")
    b.show("en entiers", reels, "i32[]")
    b.show("ajout d'un flottant", b.block("arr.append", {"a": ints, "x": b.const("f64", 2.5)}))
    b.show("ajout d'un entier", b.block("arr.append", {"a": reels, "x": b.const("i32", 7)}))
    b.show("concaténation mixte", b.block("arr.concat", {"a": ints, "b": reels}))
    b.show("égaux", b.block("cmp.eq", {"x": ints, "y": b.const("f64_array", [4, -2])}))
    b.show("différents", b.block("cmp.ne", {"x": ints, "y": reels}))
    b.show("choisi", b.block("cmp.select", {"s": b.const("bool", False), "t": ints, "f": reels}))
    code, out, d = run_project(tmp_path, {"Main": b.vi()})
    assert code == 0, out
    assert program_output(out) == [
        "en flottants = [4, -2]", "en entiers = [0, 2, -2]", "ajout d'un flottant = [4, -2, 2.5]", "ajout d'un entier = [0.5, 2.5, -1.5, 7]",
        "concaténation mixte = [4, -2, 0.5, 2.5, -1.5]", "égaux = true", "différents = true", "choisi = [0.5, 2.5, -1.5]",
    ]
    cpp = generated(d)
    assert "    en_flottants = flrt::converted<std::vector<double>>(i32_array_n1);\n" in cpp
    assert "    en_entiers = flrt::converted<std::vector<int32_t>>(f64_array_n2);\n" in cpp
    assert "flrt::appended(flrt::converted<std::vector<double>>(i32_array_n1), 2.5);" in cpp
    assert "flrt::appended(f64_array_n2, static_cast<double>(7));" in cpp
    strict(d)

    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out


def test_registre_a_decalage_de_tableau(tmp_path):
    """Un registre à décalage peut porter un tableau : ici il grandit d'un élément par itération."""
    loop = struct("n3", "for", 200, 40, 320, 160, tunnels=[("t1", "shift", 60), ("t2", "shift", 120)], frames=[([
        node("n4", "num.mul", 60, 30), node("n5", "arr.append", 160, 40), node("n6", "const.f64", 20, 100, value=0.5),
        node("n7", "arr.append", 160, 110),
    ], [
        wire(10, ("n3", "i"), ("n4", "x")), wire(11, ("n6", "out"), ("n4", "y")),
        wire(12, ("n3", "t1"), ("n5", "a")), wire(13, ("n4", "out"), ("n5", "x")), wire(14, ("n5", "out"), ("n3", "t1")),
        wire(15, ("n3", "t2"), ("n7", "a")), wire(16, ("n3", "i"), ("n7", "x")), wire(17, ("n7", "out"), ("n3", "t2")),
    ])])
    vis = {"Main": ([
        ctl("n1", "N", "i32", 4, 20, 40), node("n2", "const.i32_array", 20, 100, value=[9]), loop,
        ind("n8", "avec départ", 600, 100), ind("n9", "sans départ", 600, 160),
    ], [
        wire(1, ("n1", "out"), ("n3", "n")), wire(2, ("n2", "out"), ("n3", "t1")),
        wire(3, ("n3", "t1"), ("n8", "in")), wire(4, ("n3", "t2"), ("n9", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    # Départ entier, valeurs ajoutées flottantes : le registre devient un tableau de flottants.
    assert program_output(out) == ["avec départ = [9, 0, 0.5, 1, 1.5]", "sans départ = [0, 1, 2, 3]"]
    cpp = generated(d)
    assert "    std::vector<double> reg_n3_t1 = flrt::converted<std::vector<double>>(i32_array_n2);   // registre à décalage\n" in cpp
    assert "    std::vector<int32_t> reg_n3_t2{};   // registre à décalage\n" in cpp
    strict(d)


def test_tableaux_dans_une_condition(tmp_path):
    """Les tunnels d'une condition laissent passer les tableaux ; les deux cas s'accordent sur le type."""
    cond = struct("n3", "case", 200, 30, 240, 140, tunnels=[("t1", "in", 70), ("t2", "out", 70)], frames=[
        ([node("n4", "arr.reverse", 60, 40)], [wire(10, ("n3", "t1"), ("n4", "a")), wire(11, ("n4", "out"), ("n3", "t2"))]),
        ([node("n5", "const.f64_array", 60, 60, value=[0.5])], [wire(12, ("n5", "out"), ("n3", "t2"))]),
    ])
    vis = {"Main": ([
        ctl("n1", "inverser", "bool", True, 20, 40), ctl("n2", "valeurs", "i32[]", [1, 2, 3], 20, 100), cond, ind("n6", "résultat", 520, 100),
    ], [wire(1, ("n1", "out"), ("n3", "sel")), wire(2, ("n2", "out"), ("n3", "t1")), wire(3, ("n3", "t2"), ("n6", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["résultat = [3, 2, 1]"]
    assert run_exe(d, "--inverser=false")[1] == "résultat = [0.5]\n"
    cpp = generated(d)
    assert "    std::vector<double> tunnel_n3_t2{};   // tunnel de sortie\n" in cpp
    assert "        tunnel_n3_t2 = flrt::converted<std::vector<double>>(reverse_n4);\n" in cpp
    strict(d)


def test_sous_vi_avec_tableaux(tmp_path):
    loop = struct("n3", "for", 200, 30, 240, 140, tunnels=[("t1", "in", 50, "index"), ("t2", "in", 100), ("t3", "out", 50, "index")], frames=[([
        node("n4", "num.mul", 80, 50),
    ], [wire(10, ("n3", "t1"), ("n4", "x")), wire(11, ("n3", "t2"), ("n4", "y")), wire(12, ("n4", "out"), ("n3", "t3"))])])
    echelle = ([
        ctl("n1", "valeurs", "f64[]", [1, 2], 20, 70), ctl("n2", "facteur", "f64", 2, 20, 120), loop,
        ind("n5", "résultat", 520, 70), node("n6", "arr.sum", 520, 140), ind("n7", "total", 700, 160),
    ], [
        wire(1, ("n1", "out"), ("n3", "t1")), wire(2, ("n2", "out"), ("n3", "t2")), wire(3, ("n3", "t3"), ("n5", "in")),
        wire(4, ("n3", "t3"), ("n6", "a")), wire(5, ("n6", "out"), ("n7", "in")),
    ])
    main = ([
        node("n1", "const.i32_array", 20, 40, value=[1, 2, 3]), node("n2", "const.f64", 20, 100, value=10),
        node("n3", "subvi", 200, 40, vi="Echelle"), ind("n4", "dix fois", 420, 50), ind("n5", "total", 420, 110),
        node("n6", "subvi", 200, 200, vi="Echelle"), ind("n7", "par défaut", 420, 210),
    ], [
        wire(1, ("n1", "out"), ("n3", "n1")), wire(2, ("n2", "out"), ("n3", "n2")),
        wire(3, ("n3", "n5"), ("n4", "in")), wire(4, ("n3", "n7"), ("n5", "in")), wire(5, ("n6", "n5"), ("n7", "in")),
    ])
    code, out, d = run_project(tmp_path, {"Main": main, "Echelle": echelle})
    assert code == 0, out
    assert program_output(out) == ["dix fois = [10, 20, 30]", "total = 60", "par défaut = [2, 4]"]
    header = generated(d, "vi_Echelle.h")
    assert "#include <vector>" in header
    assert "void vi_Echelle(const std::vector<double>& valeurs, double facteur, std::vector<double>& resultat, double& total);" in header
    cpp = generated(d)
    assert "    std::vector<double> Echelle_n3_resultat{};\n" in cpp
    assert "    vi_Echelle(flrt::converted<std::vector<double>>(i32_array_n1), 10.0, Echelle_n3_resultat, Echelle_n3_total);\n" in cpp
    assert "    vi_Echelle(std::vector<double>{1.0, 2.0}, 2.0, Echelle_n6_resultat, Echelle_n6_total);\n" in cpp
    strict(d)


def test_tableaux_en_ligne_de_commande(tmp_path):
    b = Build()
    for label, typ, default in (("reels", "f64[]", [1.5]), ("entiers", "i32[]", []), ("drapeaux", "bool[]", [True, False]), ("mots", "string[]", ["un", "deux mots"])):
        b.show("→ " + label, b.control(label, typ, default))
    code, out, d = run_project(tmp_path, {"Main": b.vi()})
    assert code == 0, out
    assert program_output(out) == ["→ reels = [1.5]", "→ entiers = []", "→ drapeaux = [true, false]", '→ mots = ["un", "deux mots"]']

    code, text, _ = run_exe(d, "--reels=1e3, -2.5,.5", "--entiers=7,-8", "--drapeaux=vrai,0,true,non", "--mots=a b,,c")
    assert code == 0
    assert text.splitlines() == ["→ reels = [1000, -2.5, 0.5]", "→ entiers = [7, -8]", "→ drapeaux = [true, false, true, false]", '→ mots = ["a b", "", "c"]']
    assert run_exe(d, "--reels=", "--mots=")[1].splitlines()[::3] == ["→ reels = []", "→ mots = []"]

    for bad, why in (("--reels=1,deux", "nombre attendu"), ("--entiers=1.5", "entier 32 bits attendu"), ("--entiers=3000000000", "entier 32 bits attendu"),
                     ("--drapeaux=peut-être", "true ou false attendu"), ("--reels=1,,2", "nombre attendu")):
        code, text, err = run_exe(d, bad)
        assert code == 2 and why in err and text == "", (bad, code, text, err)

    code, text, _ = run_exe(d, "--help")
    assert "[--reels=<v1,v2,…>] [--entiers=<v1,v2,…>] [--drapeaux=<v1,v2,…>] [--mots=<v1,v2,…>]" in text
    assert "(tableau d'entiers (I32), défaut : tableau vide)" in text
    assert "(tableau de booléens, défaut : true,false)" in text
    assert "(tableau de chaînes, défaut : un,deux mots)" in text
    strict(d)


# --- erreurs --------------------------------------------------------------------------------------

def test_types_de_tableaux_incompatibles(tmp_path):
    b = Build()
    a = b.const("f64_array", [1, 2])
    mots = b.const("string_array", ["a"])
    x = b.const("f64", 1)
    drapeaux = b.const("bool_array", [True])
    b.show("r1", b.block("num.add", {"x": mots, "y": x}))   # un tableau de nombres s'additionne élément par élément (0.15)
    b.show("r2", b.block("arr.size", {"a": x}))
    b.show("r3", b.block("arr.sum", {"a": mots}))
    b.show("r4", b.block("arr.concat", {"a": a, "b": mots}))
    b.show("r5", b.block("arr.mean", {"a": drapeaux}))
    b.show("r6", b.block("arr.append", {"a": a, "x": mots}))
    b.show("r7", b.block("arr.index", {"a": a, "i": a}))
    b.show("r8", a, "f64")
    b.show("r9", x, "f64[]")
    b.show("r10", mots, "f64[]")
    b.show("r11", b.block("arr.init", {"n": x}))
    code, out = check(tmp_path, {"Main": b.vi()})
    assert code == 1
    for message in (
        "Types incompatibles sur l'entrée « x » de « Additionner » : attendu numérique, reçu tableau de chaînes.",
        "Types incompatibles sur l'entrée « tableau » de « Taille du tableau » : attendu tableau, reçu flottant (DBL).",
        "Types incompatibles sur l'entrée « tableau » de « Somme des éléments » : attendu tableau de nombres, reçu tableau de chaînes.",
        "Types incompatibles : les entrées de ce bloc doivent être de même nature (tableau de flottants (DBL) et tableau de chaînes reçus).",
        "Types incompatibles sur l'entrée « tableau » de « Moyenne » : attendu tableau de nombres, reçu tableau de booléens.",
        "Types incompatibles sur l'entrée « élément » de « Ajouter un élément » : attendu flottant (DBL), reçu tableau de chaînes.",
        "Types incompatibles sur l'entrée « indice » de « Indexer un tableau » : attendu entier (I32), reçu tableau de flottants (DBL).",
        "Types incompatibles sur la variable « r8 » : attendu flottant (DBL), reçu tableau de flottants (DBL).",
        "Types incompatibles sur la variable « r9 » : attendu tableau de flottants (DBL), reçu flottant (DBL).",
        "Types incompatibles sur la variable « r10 » : attendu tableau de flottants (DBL), reçu tableau de chaînes.",
        "L'entrée « élément » de « Initialiser un tableau » n'est pas câblée.",
    ):
        assert message in out, message
    assert out.count("erreur [") == 11, out


def test_tunnels_indexes_mal_cables(tmp_path):
    # Une valeur simple sur un tunnel d'entrée indexé.
    loop = struct("n2", "for", 200, 40, 240, 120, tunnels=[("t1", "in", 50, "index"), ("t2", "out", 50, "index")], frames=[([
        node("n3", "num.inc", 80, 40)], [wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n3", "out"), ("n2", "t2"))])])
    code, out = check(tmp_path / "a", {"Main": ([ctl("n1", "x", "f64", 1), loop, ind("n4", "y")],
                                                [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n4", "in"))])})
    assert code == 1
    assert ("Un tunnel d'entrée indexé de la boucle For doit recevoir un tableau (reçu flottant (DBL)). "
            "Pour passer la valeur telle quelle, désactivez l'indexation du tunnel.") in out
    assert out.count("erreur [") == 1, out   # l'erreur ne se propage pas au reste du diagramme

    # Sur une condition, l'indexation n'a pas de sens.
    cond = struct("n3", "case", 200, 30, 240, 140, tunnels=[("t1", "in", 70, "index"), ("t2", "out", 70, "index")], frames=[
        ([], [wire(10, ("n3", "t1"), ("n3", "t2"))]), ([], [wire(11, ("n3", "t1"), ("n3", "t2"))])])
    code, out = check(tmp_path / "b", {"Main": ([
        ctl("n1", "c", "bool", True, 20, 40), ctl("n2", "v", "i32[]", [1], 20, 100), cond, ind("n6", "r", 520, 100),
    ], [wire(1, ("n1", "out"), ("n3", "sel")), wire(2, ("n2", "out"), ("n3", "t1")), wire(3, ("n3", "t2"), ("n6", "in"))])})
    assert code == 1 and out.count("erreur [") == 1
    assert "Un tunnel de la condition est indexé : l'indexation n'a de sens que sur une boucle." in out

    # Quatre dimensions au plus ; un tableau ne peut servir ni de N ni de condition d'arrêt.
    loop = struct("n2", "for", 200, 40, 240, 120, tunnels=[("t1", "in", 50), ("t2", "out", 50, "index")], frames=[([], [wire(10, ("n2", "t1"), ("n2", "t2"))])])
    wl = struct("n5", "while", 200, 240, 240, 120, tunnels=[("t1", "in", 50)], frames=[([], [wire(20, ("n5", "t1"), ("n5", "stop"))])])
    code, out = check(tmp_path / "c", {"Main": ([
        ctl("n1", "v", "f64[][][][]", []), ctl("n7", "b", "bool[]", [], 20, 260), loop, wl, ind("n4", "y"),
    ], [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n4", "in")), wire(3, ("n7", "out"), ("n2", "n")), wire(4, ("n7", "out"), ("n5", "t1"))])})
    assert code == 1
    assert "Types incompatibles sur le nombre d'itérations (N) de la boucle For : attendu entier (I32), reçu tableau de booléens." in out
    assert "Un tunnel de sortie indexé de la boucle For produirait un tableau à trop de dimensions." in out
    assert "La condition d'arrêt de la boucle While doit être un booléen (reçu tableau de booléens)." in out

    # Ni N ni tableau indexé câblé : la boucle For ne sait pas combien de fois tourner.
    loop = struct("n2", "for", 200, 40, 240, 120, tunnels=[("t1", "in", 50, "index")], frames=[([], [])])
    code, out = check(tmp_path / "d", {"Main": ([loop], [])})
    assert code == 1 and "Le nombre d'itérations (N) de la boucle For n'est pas câblé." in out

    # Un tunnel de sortie indexé qu'on lit dehors doit être câblé dedans.
    loop = struct("n2", "for", 200, 40, 240, 120, tunnels=[("t2", "out", 50, "index")], frames=[([], [])])
    code, out = check(tmp_path / "e", {"Main": ([node("n1", "const.i32", 20, 60, value=2), loop, ind("n4", "y")],
                                                [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n2", "t2"), ("n4", "in"))])})
    assert code == 1 and "Un tunnel de sortie de la boucle For n'est pas câblé à l'intérieur." in out


def test_formats_de_fichier(tmp_path):
    """Un VI d'une version précédente se lit tel quel ; un fichier d'un format inconnu est refusé."""
    d = make_project(str(tmp_path), {"Main": carres()})
    path = os.path.join(d, "Main.vi.json")
    data = json.load(open(path, encoding="utf-8"))

    def rewrite(fmt):
        data["format"] = fmt
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    for fmt in (1, 2, 3, 4, 5, 6, 7, 8, 9):
        rewrite(fmt)
        code, out = cli("check", d)
        assert code == 0 and "1 VI, aucune erreur" in out, out
    # Format inconnu : le VI est écarté avec un avertissement, et le projet ne s'exécute pas sans lui.
    rewrite(99)
    code, out = cli("check", d)
    assert "Main.vi.json : format de VI plus récent que cette version de l'outil" in out and "0 VI" in out
    code, out = cli("run", d)
    assert code != 0, out

    # Le mode d'un tunnel ne concerne pas un registre à décalage, et un mode inconnu est ignoré.
    loop = struct("n2", "for", 200, 40, 240, 120, tunnels=[("t1", "shift", 50, "index"), ("t2", "out", 90, "autre")], frames=[([], [
        wire(10, ("n2", "t1"), ("n2", "t1")), wire(11, ("n2", "i"), ("n2", "t2"))])])
    code, out, d = run_project(tmp_path / "x", {"Main": ([node("n1", "const.i32", 20, 60, value=3), loop, ind("n4", "y"), ind("n5", "z", 600, 120)], [
        wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n1", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("n4", "in")), wire(4, ("n2", "t2"), ("n5", "in"))])})
    assert code == 0, out
    assert program_output(out) == ["y = 3", "z = 2"]
