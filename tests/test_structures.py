"""Tests des structures (boucle While, boucle For, condition) : analyse, génération C++, exécution réelle.

    python3 -m pytest tests/test_structures.py
"""
import os
import subprocess

from test_core import check, cli, make_project, node, program_output, run_project, wire


def struct(nid, typ, x, y, w, h, tunnels=(), frames=(), **props):
    """Nœud de structure. tunnels : (id, nature, y) ou (id, nature, y, "index") pour un tunnel indexé ;
    frames : (nœuds, fils) pour chaque cadre, ou (nœuds, fils, attributs) : valeurs d'un cas
    ({"values": [1, 2]}, {"default": True}), largeur d'un cadre de séquence ({"w": 200})."""
    n = {
        "id": nid, "type": typ, "x": x, "y": y, "w": w, "h": h,
        "tunnels": [dict({"id": t[0], "kind": t[1], "y": t[2]}, **({"mode": t[3]} if len(t) > 3 else {})) for t in tunnels],
        "frames": [dict(f[2] if len(f) > 2 else {}, nodes=f[0], wires=f[1]) for f in frames],
    }
    if props:
        n["props"] = props
    return n


def generated(d, name="vi_Main.cpp"):
    with open(os.path.join(d, "build", "gen", name), encoding="utf-8") as f:
        return f.read()


def somme_des_entiers(init=0):
    """somme = 1 + 2 + … + N, avec une boucle For et un registre à décalage."""
    loop = struct("n2", "for", 150, 40, 260, 140, tunnels=[("t1", "shift", 60)], frames=[([
        node("n3", "num.inc", 60, 90),
        node("n4", "num.add", 150, 40),
    ], [
        wire(10, ("n2", "i"), ("n3", "x")),
        wire(11, ("n2", "t1"), ("n4", "x")),
        wire(12, ("n3", "out"), ("n4", "y")),
        wire(13, ("n4", "out"), ("n2", "t1")),
    ])])
    return ([
        node("n1", "control", 20, 60, label="N", dataType="i32", default=5),
        loop,
        node("n5", "const.i32", 60, 100, value=init),
        node("n6", "indicator", 480, 90, label="somme", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n2", "n")),
        wire(2, ("n5", "out"), ("n2", "t1")),
        wire(3, ("n2", "t1"), ("n6", "in")),
    ])


# --- boucle For -----------------------------------------------------------------------------------

def test_boucle_for_et_registre(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": somme_des_entiers()})
    assert code == 0, out
    assert program_output(out) == ["somme = 15"]

    exe = os.path.join(d, "build", "bin", "P")
    assert subprocess.run([exe, "--N=100"], capture_output=True, text=True).stdout == "somme = 5050\n"
    # Aucune itération : le registre garde sa valeur initiale.
    assert subprocess.run([exe, "--N=0"], capture_output=True, text=True).stdout == "somme = 0\n"
    assert subprocess.run([exe, "--N=-3"], capture_output=True, text=True).stdout == "somme = 0\n"

    cpp = generated(d)
    assert "    // Boucle For [n2]\n    int32_t reg_n2_t1 = 0;   // registre à décalage\n" in cpp
    assert "    for (int32_t i_n2 = 0; i_n2 < N; ++i_n2) {\n        // Incrémenter [n3]\n        const int32_t inc_n3 = i_n2 + 1;\n" in cpp
    assert "        const int32_t add_n4 = reg_n2_t1 + inc_n3;\n\n        reg_n2_t1 = add_n4;\n    }\n" in cpp
    assert "    somme = reg_n2_t1;\n" in cpp


def test_registre_elargi_en_flottant(tmp_path):
    """Valeur initiale entière, valeur renvoyée flottante : le registre devient flottant."""
    loop = struct("n2", "for", 150, 40, 260, 140, tunnels=[("t1", "shift", 60)], frames=[([
        node("n3", "const.f64", 40, 90, value=0.5),
        node("n4", "num.add", 150, 40),
    ], [
        wire(11, ("n2", "t1"), ("n4", "x")), wire(12, ("n3", "out"), ("n4", "y")), wire(13, ("n4", "out"), ("n2", "t1")),
    ])])
    vis = {"Main": ([
        node("n1", "const.i32", 20, 60, value=4), loop, node("n5", "const.i32", 60, 100, value=1),
        node("n6", "indicator", 480, 90, label="total", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n5", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("n6", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["total = 3"]
    assert "double reg_n2_t1 = static_cast<double>(1);   // registre à décalage" in generated(d)


def test_registre_sans_valeur_initiale(tmp_path):
    """Sans valeur initiale, le registre prend le type de ce qu'on lui renvoie et part de la valeur par défaut."""
    loop = struct("n2", "for", 150, 40, 300, 160, tunnels=[("t1", "shift", 60), ("t2", "shift", 120)], frames=[([
        node("n3", "const.string", 40, 30, value="ab"), node("n4", "str.concat", 150, 40),
        node("n5", "const.f64", 40, 130, value=1.5), node("n6", "num.add", 150, 110),
    ], [
        wire(11, ("n2", "t1"), ("n4", "a")), wire(12, ("n3", "out"), ("n4", "b")), wire(13, ("n4", "out"), ("n2", "t1")),
        wire(14, ("n2", "t2"), ("n6", "x")), wire(15, ("n5", "out"), ("n6", "y")), wire(16, ("n6", "out"), ("n2", "t2")),
    ])])
    vis = {"Main": ([
        node("n1", "const.i32", 20, 60, value=3), loop,
        node("n7", "indicator", 520, 90, label="texte", dataType="auto"),
        node("n8", "indicator", 520, 150, label="nombre", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n2", "t1"), ("n7", "in")), wire(3, ("n2", "t2"), ("n8", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["texte = ababab", "nombre = 4.5"]
    cpp = generated(d)
    assert "std::string reg_n2_t1{};   // registre à décalage" in cpp and "double reg_n2_t2{};" in cpp


def test_registres_croises(tmp_path):
    """Deux registres qui s'échangent leurs valeurs (suite de Fibonacci) : calcul avant affectation."""
    loop = struct("n2", "for", 150, 40, 260, 160, tunnels=[("a", "shift", 50), ("b", "shift", 110)], frames=[([
        node("n3", "num.add", 120, 90),
    ], [
        wire(11, ("n2", "a"), ("n3", "x")), wire(12, ("n2", "b"), ("n3", "y")),
        wire(13, ("n2", "b"), ("n2", "a")),            # a reçoit l'ancien b
        wire(14, ("n3", "out"), ("n2", "b")),          # b reçoit a + b
    ])])
    vis = {"Main": ([
        node("n1", "control", 20, 60, label="rang", dataType="i32", default=10), loop,
        node("n4", "const.i32", 60, 90, value=0), node("n5", "const.i32", 60, 150, value=1),
        node("n6", "indicator", 480, 80, label="fibonacci", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n4", "out"), ("n2", "a")), wire(3, ("n5", "out"), ("n2", "b")),
        wire(4, ("n2", "a"), ("n6", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["fibonacci = 55"]
    cpp = generated(d)
    assert "const int32_t reg_n2_a_suivant = reg_n2_b;" in cpp
    assert cpp.index("reg_n2_b_suivant = add_n3;") < cpp.index("reg_n2_a = reg_n2_a_suivant;")


def test_boucle_for_sans_iteration(tmp_path):
    """N = 0 : tunnel de sortie et indicateur intérieur à leur valeur par défaut, rien n'est affiché."""
    loop = struct("n2", "for", 150, 40, 300, 140, tunnels=[("t1", "out", 60)], frames=[([
        node("n3", "const.f64", 40, 50, value=42),
        node("n4", "console.print", 150, 90),
        node("n5", "indicator", 200, 30, label="dedans", dataType="auto"),
    ], [
        wire(11, ("n3", "out"), ("n2", "t1")), wire(12, ("n2", "i"), ("n4", "x")), wire(13, ("n3", "out"), ("n5", "in")),
    ])])
    vis = {"Main": ([
        node("n1", "control", 20, 60, label="N", dataType="i32", default=0), loop,
        node("n6", "indicator", 520, 90, label="dehors", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n2", "t1"), ("n6", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["dedans = 0", "dehors = 0"]
    exe = os.path.join(d, "build", "bin", "P")
    assert subprocess.run([exe, "--N=2"], capture_output=True, text=True).stdout.splitlines() == ["0", "1", "dedans = 42", "dehors = 42"]
    assert "    // Valeur initiale des sorties\n    dedans = 0.0;\n" in generated(d)


# --- boucle While ---------------------------------------------------------------------------------

def test_boucle_while(tmp_path):
    """Plus petit i tel que i² >= seuil ; la boucle s'exécute au moins une fois."""
    loop = struct("n2", "while", 150, 40, 300, 160, tunnels=[("t1", "in", 40), ("t2", "out", 60)], frames=[([
        node("n3", "num.mul", 80, 80),
        node("n4", "cmp.ge", 170, 60),
    ], [
        wire(11, ("n2", "i"), ("n3", "x")), wire(12, ("n2", "i"), ("n3", "y")),
        wire(13, ("n3", "out"), ("n4", "x")), wire(14, ("n2", "t1"), ("n4", "y")),
        wire(15, ("n4", "out"), ("n2", "stop")), wire(16, ("n2", "i"), ("n2", "t2")),
    ])])
    vis = {"Main": ([
        node("n1", "control", 20, 70, label="seuil", dataType="i32", default=50), loop,
        node("n5", "indicator", 520, 90, label="racine entière", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n5", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["racine entière = 8"]
    exe = os.path.join(d, "build", "bin", "P")
    assert subprocess.run([exe, "--seuil=-5"], capture_output=True, text=True).stdout == "racine entière = 0\n"

    cpp = generated(d)
    assert "for (int32_t i_n2 = 0;; i_n2 = flrt::next_index(i_n2)) {" in cpp
    assert "const bool ge_n4 = mul_n3 >= seuil;" in cpp            # tunnel d'entrée : lecture directe de la valeur extérieure
    assert "        tunnel_n2_t2 = i_n2;\n        if (ge_n4) break;\n    }\n" in cpp


def test_while_sans_compteur_et_arret_sur_registre(tmp_path):
    """Compteur i non câblé : pas de variable. Arrêt lu sur un registre : capturé avant le report."""
    loop = struct("n2", "while", 100, 40, 280, 160, tunnels=[("fini", "shift", 50), ("cpt", "shift", 110)], frames=[([
        node("n3", "num.inc", 80, 100), node("n4", "const.i32", 80, 140, value=3), node("n5", "cmp.ge", 170, 110),
    ], [
        wire(11, ("n2", "cpt"), ("n3", "x")), wire(12, ("n3", "out"), ("n2", "cpt")),
        wire(13, ("n3", "out"), ("n5", "x")), wire(14, ("n4", "out"), ("n5", "y")),
        wire(15, ("n5", "out"), ("n2", "fini")),        # le registre « fini » vaudra vrai à l'itération suivante
        wire(16, ("n2", "fini"), ("n2", "stop")),       # arrêt sur la valeur de l'itération précédente
    ])])
    vis = {"Main": ([
        loop, node("n6", "indicator", 450, 150, label="tours", dataType="auto"),
    ], [wire(1, ("n2", "cpt"), ("n6", "in"))])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["tours = 4"]         # fini devient vrai au 3e tour, lu au 4e
    cpp = generated(d)
    assert "    for (;;) {\n" in cpp
    assert "const bool stop_n2 = reg_n2_fini;" in cpp and "if (stop_n2) break;" in cpp
    # Sans valeur initiale, « Incrémenter » travaille en flottant : le registre aussi.
    assert "bool reg_n2_fini{};" in cpp and "double reg_n2_cpt{};" in cpp


# --- condition ------------------------------------------------------------------------------------

def test_condition(tmp_path):
    case = struct("n3", "case", 180, 30, 260, 150, tunnels=[("t1", "in", 60), ("t2", "out", 60)], frames=[
        ([node("n4", "const.string", 30, 90, value="positif ou nul"), node("n5", "console.print", 150, 100),
          node("n6", "num.sqrt", 120, 40)],
         [wire(11, ("n4", "out"), ("n5", "x")), wire(12, ("n3", "t1"), ("n6", "x")), wire(13, ("n6", "out"), ("n3", "t2"))]),
        ([node("n7", "const.string", 30, 90, value="négatif"), node("n8", "console.print", 150, 100),
          node("n9", "const.i32", 150, 40, value=-1)],
         [wire(14, ("n7", "out"), ("n8", "x")), wire(15, ("n9", "out"), ("n3", "t2"))]),
    ])
    vis = {"Main": ([
        node("n1", "control", 20, 80, label="x", dataType="f64", default=16),
        node("n2", "cmp.ge", 100, 20), node("n10", "const.f64", 40, 40, value=0), case,
        node("n11", "indicator", 500, 80, label="résultat", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n10", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n3", "sel")),
        wire(4, ("n1", "out"), ("n3", "t1")), wire(5, ("n3", "t2"), ("n11", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["positif ou nul", "résultat = 4"]
    exe = os.path.join(d, "build", "bin", "P")
    assert subprocess.run([exe, "--x=-9"], capture_output=True, text=True).stdout.splitlines() == ["négatif", "résultat = -1"]

    cpp = generated(d)
    # Flottant dans un cas, entier dans l'autre : le tunnel est flottant, l'entier est converti.
    assert "    double tunnel_n3_t2{};   // tunnel de sortie\n    if (ge_n2) {\n" in cpp
    assert "        tunnel_n3_t2 = sqrt_n6;\n    } else {\n" in cpp
    assert "        tunnel_n3_t2 = static_cast<double>(-1);\n    }\n" in cpp


def test_structures_imbriquees(tmp_path):
    """Boucle For dans une boucle For, condition dans la boucle intérieure : compte les couples (i, j) avec i > j."""
    case = struct("n6", "case", 130, 30, 160, 110, tunnels=[("t1", "in", 40), ("t2", "out", 40)], frames=[
        ([node("n7", "num.inc", 50, 30)], [wire(31, ("n6", "t1"), ("n7", "x")), wire(32, ("n7", "out"), ("n6", "t2"))]),
        ([], [wire(33, ("n6", "t1"), ("n6", "t2"))]),          # cas Faux : la valeur traverse sans changer
    ])
    inner = struct("n4", "for", 60, 20, 340, 180, tunnels=[("t1", "in", 30), ("t2", "in", 60), ("acc", "shift", 100)], frames=[([
        node("n5", "cmp.gt", 50, 20), case,
    ], [
        wire(21, ("n4", "t2"), ("n5", "x")), wire(22, ("n4", "i"), ("n5", "y")), wire(23, ("n5", "out"), ("n6", "sel")),
        wire(24, ("n4", "acc"), ("n6", "t1")), wire(25, ("n6", "t2"), ("n4", "acc")),
    ])])
    outer = struct("n2", "for", 120, 20, 460, 240, tunnels=[("t1", "in", 40), ("total", "shift", 120)], frames=[([inner], [
        wire(11, ("n2", "t1"), ("n4", "n")), wire(12, ("n2", "t1"), ("n4", "t1")), wire(13, ("n2", "i"), ("n4", "t2")),
        wire(14, ("n2", "total"), ("n4", "acc")), wire(15, ("n4", "acc"), ("n2", "total")),
    ])])
    vis = {"Main": ([
        node("n1", "control", 20, 50, label="N", dataType="i32", default=5), outer,
        node("n9", "const.i32", 40, 130, value=0),
        node("n10", "indicator", 640, 130, label="couples", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n1", "out"), ("n2", "t1")), wire(3, ("n9", "out"), ("n2", "total")),
        wire(4, ("n2", "total"), ("n10", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["couples = 10"]            # 5 × 4 / 2
    cpp = generated(d)
    assert "        for (int32_t i_n4 = 0; i_n4 < N; ++i_n4) {\n" in cpp
    assert "            if (gt_n5) {\n" in cpp
    assert "                tunnel_n6_t2 = reg_n4_acc;\n" in cpp      # cas Faux : fil direct du tunnel d'entrée au tunnel de sortie


def test_terminaux_et_sous_vi_dans_une_structure(tmp_path):
    """Commandes, indicateurs et sous-VI à l'intérieur d'une boucle ; l'interface suit la position sur la feuille."""
    carre = ([
        node("n1", "control", 0, 0, label="x", dataType="i32", default=0), node("n2", "num.mul", 100, 0),
        node("n3", "indicator", 200, 0, label="x²", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n1", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n3", "in"))])
    loop = struct("n2", "for", 150, 100, 400, 200, frames=[([
        node("n3", "control", 30, 40, label="décalage", dataType="i32", default=1),      # y absolu : 140
        node("n4", "num.add", 130, 40),
        node("n5", "subvi", 200, 30, vi="Carré"),
        node("n6", "indicator", 320, 60, label="dernier carré", dataType="auto"),        # y absolu : 160
        node("n7", "console.print", 320, 120),
    ], [
        wire(11, ("n2", "i"), ("n4", "x")), wire(12, ("n3", "out"), ("n4", "y")), wire(13, ("n4", "out"), ("n5", "n1")),
        wire(14, ("n5", "n3"), ("n6", "in")), wire(15, ("n5", "n3"), ("n7", "x")),
    ])])
    main = ([
        node("n1", "control", 20, 150, label="N", dataType="i32", default=3),            # sous « décalage » sur la feuille
        loop,
        node("n8", "indicator", 600, 120, label="avant", dataType="i32"),                # au-dessus de « dernier carré »
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n1", "out"), ("n8", "in"))])
    code, out, d = run_project(tmp_path, {"Carré": carre, "Main": main})
    assert code == 0, out
    assert program_output(out) == ["1", "4", "9", "avant = 3", "dernier carré = 9"]
    h = generated(d, "vi_Main.h")
    assert "void vi_Main(int32_t decalage, int32_t N, int32_t& avant, int32_t& dernier_carre);" in h
    cpp = generated(d)
    assert "    // Valeur initiale des sorties\n    dernier_carre = 0;\n" in cpp and "avant = 0;" not in cpp
    assert "        int32_t Carre_n5_x_out{};\n        vi_Carre(add_n4, Carre_n5_x_out);\n" in cpp


# --- diagnostics ----------------------------------------------------------------------------------

def test_broches_obligatoires(tmp_path):
    code, out = check(tmp_path, {"Main": ([
        struct("n1", "while", 0, 0, 200, 120, frames=[([], [])]),
        struct("n2", "for", 300, 0, 200, 120, frames=[([], [])]),
        struct("n3", "case", 600, 0, 200, 120, frames=[([], []), ([], [])]),
    ], [])})
    assert code == 1
    assert "La condition d'arrêt de la boucle While n'est pas câblée." in out
    assert "Le nombre d'itérations (N) de la boucle For n'est pas câblé." in out
    assert "Le sélecteur de la condition n'est pas câblé." in out


def test_types_des_broches_de_structure(tmp_path):
    code, out = check(tmp_path, {"Main": ([
        node("n1", "const.string", 0, 0, value="trois"), node("n2", "const.f64", 0, 60, value=1),
        struct("n3", "for", 100, 0, 200, 120, frames=[([], [])]),
        struct("n4", "case", 100, 200, 200, 120, frames=[([], []), ([], [])]),
        struct("n5", "while", 100, 400, 200, 120, frames=[([], [wire(11, ("n5", "i"), ("n5", "stop"))])]),
    ], [wire(1, ("n1", "out"), ("n3", "n")), wire(2, ("n2", "out"), ("n4", "sel"))])})
    assert code == 1
    assert "Types incompatibles sur le nombre d'itérations (N) de la boucle For : attendu entier (I32), reçu chaîne." in out
    assert "Types incompatibles sur le sélecteur de la condition : attendu booléen, reçu flottant (DBL)." in out
    assert "La condition d'arrêt de la boucle While doit être un booléen (reçu entier (I32))." in out


def test_tunnels_mal_cables(tmp_path):
    case = struct("n2", "case", 100, 0, 240, 140, tunnels=[("t1", "out", 40), ("t2", "out", 80), ("t3", "in", 40)], frames=[
        ([node("n3", "const.f64", 20, 30, value=1), node("n4", "const.string", 20, 70, value="a"), node("n10", "num.neg", 120, 100)],
         [wire(11, ("n3", "out"), ("n2", "t1")), wire(12, ("n4", "out"), ("n2", "t2")), wire(15, ("n2", "t3"), ("n10", "x"))]),
        ([node("n5", "const.bool", 20, 70, value=True)], [wire(13, ("n5", "out"), ("n2", "t2"))]),
    ])
    loop = struct("n6", "while", 100, 300, 240, 140, tunnels=[("t1", "out", 40)], frames=[([
        node("n7", "const.bool", 150, 100, value=True),
    ], [wire(14, ("n7", "out"), ("n6", "stop"))])])
    code, out = check(tmp_path, {"Main": ([
        node("n1", "const.bool", 0, 20, value=True), case, loop,
        node("n8", "indicator", 400, 40, label="a", dataType="auto"),
        node("n9", "indicator", 400, 340, label="b", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "sel")), wire(2, ("n2", "t1"), ("n8", "in")), wire(3, ("n6", "t1"), ("n9", "in"))])})
    assert code == 1
    assert "Un tunnel de sortie de la condition doit être câblé dans les deux cas, Vrai et Faux." in out
    assert "Types incompatibles sur un tunnel de sortie de la condition : chaîne dans le cas Vrai, booléen dans le cas Faux." in out
    assert "Un tunnel d'entrée de la condition n'est pas câblé à l'extérieur." in out
    assert "Un tunnel de sortie de la boucle While n'est pas câblé à l'intérieur." in out


def test_registres_mal_cables(tmp_path):
    loop = struct("n2", "for", 100, 0, 260, 200, tunnels=[("a", "shift", 40), ("b", "shift", 80), ("c", "shift", 120)], frames=[([
        node("n3", "const.bool", 100, 70, value=True),
    ], [
        wire(11, ("n3", "out"), ("n2", "b")),            # valeur initiale chaîne, valeur renvoyée booléenne
        wire(12, ("n2", "c"), ("n2", "c")),              # relié à lui-même, sans valeur initiale : type indéterminé
    ])])
    case = struct("n5", "case", 100, 300, 200, 120, tunnels=[("r", "shift", 40)], frames=[([], []), ([], [])])
    code, out = check(tmp_path, {"Main": ([
        node("n1", "const.i32", 0, 20, value=2), node("n4", "const.string", 0, 80, value="x"), loop, case,
        node("n6", "const.bool", 0, 330, value=True),
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n4", "out"), ("n2", "b")), wire(3, ("n6", "out"), ("n5", "sel"))])})
    assert code == 1
    assert "Un registre à décalage de la boucle For n'est pas câblé à droite" in out
    assert "Types incompatibles sur un registre à décalage de la boucle For : valeur initiale chaîne, valeur renvoyée booléen." in out
    assert "Le type d'un registre à décalage de la boucle For est indéterminé" in out
    assert "Un registre à décalage n'a de sens que sur une boucle." in out


def test_fils_qui_traversent_un_bord(tmp_path):
    loop = struct("n2", "for", 100, 0, 260, 140, frames=[([
        node("n3", "num.inc", 60, 40), node("n4", "num.inc", 150, 40),
    ], [
        wire(11, ("n1", "out"), ("n3", "x")),            # source hors du cadre, sans tunnel
        wire(12, ("n2", "zzz"), ("n4", "x")),            # broche intérieure inexistante
    ])])
    code, out = check(tmp_path, {"Main": ([
        node("n1", "const.i32", 0, 20, value=2), loop, node("n5", "console.print", 450, 40),
    ], [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n4", "out"), ("n5", "x"))])})
    assert code == 1
    assert out.count("Fil relié à un bloc situé dans un autre cadre") == 2
    assert "Fil relié à une sortie qui n'existe pas" in out
    assert "L'entrée « x » de « Incrémenter » n'est pas câblée." in out


def test_valeur_qui_traverse_une_boucle(tmp_path):
    """Un fil tiré tout droit d'un tunnel d'entrée à un tunnel de sortie : la valeur se prend à l'entrée de
    la boucle, une fois. Elle en sort donc aussi quand une boucle For ne fait aucun tour."""
    def through(kind, inner=(), inner_wires=(), tunnels=(("t1", "in", 60), ("t2", "out", 60))):
        return struct("n2", kind, 150, 40, 260, 140, tunnels=list(tunnels),
                      frames=[(list(inner), [wire(10, ("n2", "t1"), ("n2", "t2"))] + list(inner_wires))])

    # Boucle For : aucun tour, puis trois.
    for turns in (0, 3):
        nodes = [node("n1", "const.f64", 40, 100, value=2.5), node("n8", "const.i32", 40, 40, value=turns), through("for"),
                 node("n9", "console.print", 520, 100)]
        wires = [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n9", "x")), wire(3, ("n8", "out"), ("n2", "n"))]
        code, out, d = run_project(tmp_path / f"for{turns}", {"Main": (nodes, wires)})
        assert code == 0 and program_output(out) == ["2.5"], out
        cpp = generated(d)
        assert "const double tunnel_n2_t2 = 2.5;   // traverse la boucle" in cpp
        assert "tunnel_n2_t2 = " not in cpp.replace("const double tunnel_n2_t2 = ", "")    # rien n'est réaffecté à chaque tour

    # Boucle While. La variable lue dehors est réécrite dedans : c'est sa valeur d'entrée qui traverse.
    variables = [{"id": "v1", "name": "x", "type": "f64", "scope": "local", "default": 1.5}]
    loop = through("while", inner=[node("n3", "const.f64", 40, 90, value=8), node("n4", "var", 150, 90, var="v1", access="write"),
                                   node("n5", "const.bool", 150, 110, value=True)],
                   inner_wires=[wire(11, ("n3", "out"), ("n4", "in")), wire(12, ("n5", "out"), ("n2", "stop"))])
    nodes = [node("n1", "var", 20, 100, var="v1", access="read"), loop, node("n9", "console.print", 520, 100),
             node("n6", "var", 520, 160, var="v1", access="read"), node("n7", "console.print", 640, 160)]
    wires = [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n9", "x")), wire(3, ("n6", "out"), ("n7", "x"))]
    code, out, d = run_project(tmp_path / "while", {"Main": (nodes, wires, variables)})
    assert code == 0 and program_output(out) == ["1.5", "8"], out

    # Un tunnel d'entrée indexé ne « traverse » pas : il donne un élément par tour, et la sortie garde
    # le dernier ; sans aucun tour, la valeur par défaut du type.
    for values, expected in (([4.0, 5.0, 6.0], "6"), ([], "0")):
        loop = through("for", tunnels=(("t1", "in", 60, "index"), ("t2", "out", 60)))
        nodes = [node("n1", "const.f64_array", 20, 100, value=values), loop, node("n9", "console.print", 520, 100)]
        wires = [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n9", "x"))]
        code, out, d = run_project(tmp_path / f"index{len(values)}", {"Main": (nodes, wires)})
        assert code == 0 and program_output(out) == [expected], out
        assert "traverse la boucle" not in generated(d)

    # Un tableau traverse sans être recopié à chaque tour ; une sortie indexée, elle, le réunit N fois.
    loop = through("for", tunnels=(("t1", "in", 60), ("t2", "out", 60), ("t3", "out", 100, "index")),
                   inner_wires=[wire(13, ("n2", "t1"), ("n2", "t3"))])
    nodes = [node("n1", "const.i32_array", 20, 100, value=[1, 2]), node("n8", "const.i32", 40, 40, value=2), loop,
             node("n9", "console.print", 520, 100), node("n7", "console.print", 520, 160)]
    wires = [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n9", "x")), wire(3, ("n8", "out"), ("n2", "n")),
             wire(4, ("n2", "t3"), ("n7", "x"))]
    code, out, d = run_project(tmp_path / "tableau", {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["[1, 2]", "[[1, 2], [1, 2]]"], out
    assert "const std::vector<int32_t> tunnel_n2_t2 = i32_array_n1;   // traverse la boucle" in generated(d)


def test_boucle_de_cablage_a_travers_une_structure(tmp_path):
    """La sortie d'une boucle ne peut pas alimenter sa propre entrée ; un registre à décalage, si."""
    loop = struct("n1", "for", 100, 0, 240, 140, tunnels=[("t1", "in", 40), ("t2", "out", 40)], frames=[([
        node("n2", "num.inc", 80, 30),
    ], [wire(11, ("n1", "t1"), ("n2", "x")), wire(12, ("n2", "out"), ("n1", "t2"))])])
    code, out = check(tmp_path, {"Main": ([
        loop, node("n3", "num.inc", 400, 30), node("n4", "const.i32", 0, 20, value=2),
    ], [wire(1, ("n1", "t2"), ("n3", "x")), wire(2, ("n3", "out"), ("n1", "t1")), wire(3, ("n4", "out"), ("n1", "n"))])})
    assert code == 1
    assert out.count("Boucle de câblage") == 2


def test_identifiants_en_double_et_format(tmp_path):
    loop = struct("n2", "for", 100, 0, 240, 140, frames=[([node("n1", "num.inc", 60, 40)], [])])
    d = make_project(str(tmp_path), {"Main": ([node("n1", "const.i32", 0, 20, value=2), loop], [])})
    code, out = cli("check", d)
    assert "Main.vi.json : identifiant de nœud en double : n1" in out

    for bad, message in (
        (struct("n2", "for", 0, 0, 200, 120, tunnels=[("i", "in", 40)], frames=[([], [])]), "identifiant de tunnel réservé : i"),
        (struct("n2", "for", 0, 0, 200, 120, tunnels=[("t1", "in", 40), ("t1", "out", 40)], frames=[([], [])]), "identifiant de tunnel en double"),
        (struct("n2", "for", 0, 0, 200, 120, tunnels=[("t1", "inout", 40)], frames=[([], [])]), "tunnel mal formé"),
        (struct("n2", "while", 0, 0, 200, 120, frames=[([], []), ([], [])]), "a trop de cadres"),
    ):
        d = make_project(str(tmp_path), {"Main": ([bad], [])})
        code, out = cli("check", d)
        assert message in out, out
