"""Tests des variables « entrée et sortie » d'un VI : le VI les reçoit de l'appelant, les modifie et
les lui rend. L'appel a une broche de chaque côté, de même identifiant ; la fonction générée reçoit
la variable par référence.

    python3 -m pytest tests/test_entrees_sorties.py
"""
import json
import os

from harness import Server
from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def ajout():
    """Sous-VI « Ajout » : ajoute x à la fin du tableau Xtab, qu'il reçoit et rend."""
    return ([
        rd("n1", "v1", 40, 40), rd("n2", "v2", 40, 80),
        node("n3", "arr.append", 200, 40), wr("n4", "v1", 360, 40),
    ], [
        wire(1, ("n1", "out"), ("n3", "a")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n3", "out"), ("n4", "in")),
    ], [var("v1", "Xtab", "f64[]", "inout"), var("v2", "x", "f64", "in", 1)])


def test_le_tableau_revient_modifie(tmp_path):
    """Deux appels à la suite : le tableau sort du premier, entre dans le second, et revient à la
    variable de l'appelant avec ses deux éléments de plus."""
    vis = {
        "Ajout": ajout(),
        "Main": ([
            rd("n1", "v1", 20, 40),
            node("n2", "subvi", 160, 40, vi="Ajout"), const("n3", "f64", 2, 60, 120),
            node("n4", "subvi", 400, 40, vi="Ajout"),
            wr("n5", "v1", 640, 40),
            rd("n6", "v1", 760, 40), show("n7", 880, 40),
        ], [
            wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n3", "out"), ("n2", "v2")),
            wire(3, ("n2", "v1"), ("n4", "v1")), wire(4, ("n4", "v1"), ("n5", "in")),
            wire(5, ("n6", "out"), ("n7", "x")),
        ], [var("v1", "points", "f64[]", "local", [5])]),
    }
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["[5, 2, 1]"]

    # La fonction reçoit la variable par référence ; l'appel lui donne une variable qui part de ce
    # que reçoit la broche de gauche, et la broche de droite la redonne.
    callee = generated(d, "vi_Ajout.cpp")
    assert "void vi_Ajout(std::vector<double>& Xtab, double x)\n{\n" in callee
    assert "    Xtab = append_n3;\n" in callee
    with open(os.path.join(d, "build", "gen", "vi_Ajout.h"), encoding="utf-8") as f:
        header = f.read()
    assert "//   Entrées : Xtab (std::vector<double>, entrée et sortie), x (double)\n" in header
    assert "//   Sorties : Xtab (std::vector<double>, entrée et sortie)\n" in header
    caller = generated(d)
    assert (
        "    // Sous-VI « Ajout » [n2]\n"
        "    std::vector<double> Ajout_n2_Xtab = points;\n"
        "    vi_Ajout(Ajout_n2_Xtab, 2.0);\n"
    ) in caller
    assert (
        "    std::vector<double> Ajout_n4_Xtab = Ajout_n2_Xtab;\n"
        "    vi_Ajout(Ajout_n4_Xtab, 1.0);\n"
    ) in caller
    assert "    points = Ajout_n4_Xtab;\n" in caller
    strict(d)


def test_entree_non_cablee_et_sortie_inutilisee(tmp_path):
    """Non câblée, l'entrée part de la valeur initiale de la variable ; la sortie qu'on ne lit pas
    ne laisse aucun avertissement. Un entier câblé sur une entrée et sortie flottante est converti."""
    compteur = ([
        rd("n1", "v1", 40, 40), node("n2", "num.inc", 160, 40), wr("n3", "v1", 280, 40),
        rd("n4", "v1", 400, 40), show("n5", 520, 40),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "in")), wire(3, ("n4", "out"), ("n5", "x")),
    ], [var("v1", "n", "f64", "inout", 10)])
    vis = {
        "Compteur": compteur,
        "Main": ([
            node("n1", "subvi", 40, 40, vi="Compteur"),
            const("n2", "i32", 3, 20, 140), node("n3", "subvi", 160, 140, vi="Compteur"), show("n4", 400, 140),
        ], [
            wire(1, ("n2", "out"), ("n3", "v1")), wire(2, ("n3", "v1"), ("n4", "x")),
        ]),
    }
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["11", "4", "4"]
    caller = generated(d)
    assert "    double Compteur_n1_n = 10.0;\n    vi_Compteur(Compteur_n1_n);\n" in caller
    assert "    double Compteur_n3_n = static_cast<double>(3);\n" in caller
    strict(d)


def test_un_vi_qui_ne_touche_pas_a_son_entree_et_sortie(tmp_path):
    """Un VI qui ne fait rien de sa variable la rend telle quelle ; un VI qui ne fait que la lire
    aussi. Le paramètre inutilisé est marqué comme tel : le code compile sans avertissement."""
    vis = {
        "Rien": ([node("n1", "comment", 20, 20, text="rien")], [], [var("v1", "t", "string", "inout")]),
        "Lire": ([rd("n1", "v1", 20, 40), show("n2", 140, 40)], [wire(1, ("n1", "out"), ("n2", "x"))], [var("v1", "t", "string", "inout")]),
        "Main": ([
            const("n1", "string", "abc", 20, 40), node("n2", "subvi", 140, 40, vi="Rien"),
            node("n3", "subvi", 300, 40, vi="Lire"), show("n4", 460, 40),
        ], [
            wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n2", "v1"), ("n3", "v1")), wire(3, ("n3", "v1"), ("n4", "x")),
        ]),
    }
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["abc", "abc"]
    assert "void vi_Rien([[maybe_unused]] std::string& t)\n" in generated(d, "vi_Rien.cpp")
    assert "void vi_Lire(std::string& t)\n" in generated(d, "vi_Lire.cpp")
    strict(d)


def test_le_vi_principal(tmp_path):
    """Dans le VI principal, une entrée et sortie se règle en option et s'affiche à la fin."""
    vis = {"Main": ([
        rd("n1", "v1", 20, 40), node("n2", "num.mul", 160, 40), const("n3", "i32", 2, 20, 100), wr("n4", "v1", 300, 40),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n4", "in")),
    ], [var("v1", "gain", "i32", "inout", 3)])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["gain = 6"]
    with open(os.path.join(d, "build", "gen", "main.cpp"), encoding="utf-8") as f:
        main = f.read()
    assert '    int32_t gain = args.get_i32("gain", 3);\n' in main
    assert "        vi_Main(gain);\n" in main
    assert 'flrt::show("gain", gain);' in main
    assert "Sorties du VI principal" not in main
    assert run_exe(d, "--gain=21")[1] == "gain = 42\n"
    strict(d)


def test_une_erreur_dans_l_appel(tmp_path):
    """Le VI écrit sa variable, puis lève une erreur : l'appel ne rend rien, et la variable de
    l'appelant, qui ne devait recevoir la valeur qu'après l'appel, garde la sienne."""
    leve = ([
        const("n1", "f64", 99, 20, 40), wr("n2", "v1", 140, 40),
        const("n3", "i32", 7, 260, 40), const("n4", "string", "non", 260, 100), node("n5", "err.raise", 400, 40),
    ], [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n5", "code")), wire(3, ("n4", "out"), ("n5", "message")),
    ], [var("v1", "x", "f64", "inout")])
    essai = struct("n2", "try", 120, 20, 400, 160, frames=[([
        node("n3", "subvi", 40, 40, vi="Leve"), wr("n4", "v1", 240, 40),
    ], [wire(1, ("n3", "v1"), ("n4", "in"))]), ([], []), ([], [])])
    # Un tunnel fait entrer la valeur lue avant la structure.
    essai["tunnels"] = [{"id": "t1", "kind": "in", "y": 40}]
    essai["frames"][0]["wires"].append(wire(2, ("n2", "t1"), ("n3", "v1")))
    # Le cadre « En cas d'erreur » attrape : une lecture qui n'alimente rien suffirait, un fil le dit mieux.
    essai["frames"][1]["nodes"] = [node("n6", "comment", 20, 20, text="rien à faire")]
    essai["frames"][1]["wires"] = []
    vis = {
        "Leve": leve,
        "Main": ([
            rd("n1", "v1", 20, 60), essai, rd("n5", "v1", 600, 60), show("n7", 720, 60),
        ], [
            wire(1, ("n1", "out"), ("n2", "t1")), wire(3, ("n5", "out"), ("n7", "x")),
        ], [var("v1", "valeur", "f64", "local", 1.5)]),
    }
    code, out, d = run_project(tmp_path, vis)
    assert code == 1, out          # le cadre « En cas d'erreur » ne contient qu'un commentaire : il n'attrape pas
    assert "non" in out

    # Avec un cadre qui attrape (une constante sur la relance), la variable garde sa valeur.
    essai["frames"][1]["nodes"] = [const("n8", "bool", False, 20, 20)]
    essai["frames"][1]["wires"] = [wire(4, ("n8", "out"), ("n2", "rethrow"))]
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["1.5"]
    strict(d)


def test_format_interface_et_diagnostics(tmp_path):
    """Un VI qui a une entrée et sortie est au format 12 ; l'analyse la met dans ses entrées et dans
    ses sorties. Comme une entrée, elle a toujours un type déclaré, et ce qu'on y câble doit s'y
    convertir."""
    vis = {"Ajout": ajout(), "Main": ([
        const("n1", "string", "a", 20, 40), node("n2", "subvi", 160, 40, vi="Ajout"),
    ], [wire(1, ("n1", "out"), ("n2", "v1"))])}
    code, out = check(tmp_path, vis)
    assert code == 1
    assert "Types incompatibles" in out or "attend" in out, out

    d = make_project(str(tmp_path / "f"), {"Ajout": ajout(), "Main": ([node("n1", "subvi", 40, 40, vi="Ajout")], [])})
    with Server(workspace=str(tmp_path / "f")) as srv:
        status, res = srv.post("/api/check", {"project": "P"})
        assert status == 200
        iface = res["vis"]["Ajout"]["interface"]
        assert [(t["id"], t.get("inout", False)) for t in iface["inputs"]] == [("v1", True), ("v2", False)]
        assert [(t["id"], t.get("inout", False)) for t in iface["outputs"]] == [("v1", True)]
        assert res["vis"]["Main"]["pins"]["n1.v1"] == "f64[]"
        # Enregistré par l'éditeur, le VI prend le format 12 ; sans entrée et sortie, il garde le sien.
        status, got = srv.get("/api/vi?project=P&vi=Ajout")
        assert status == 200
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Ajout", "data": got})[0] == 200
        with open(os.path.join(d, "Ajout.vi.json"), encoding="utf-8") as f:
            saved = json.load(f)
        assert saved["format"] == 12
        assert saved["variables"][0] == {"id": "v1", "name": "Xtab", "type": "f64[]", "scope": "inout"}
        got["variables"] = [dict(v, scope="in") if v["scope"] == "inout" else v for v in got["variables"]]
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Ajout", "data": got})[0] == 200
        with open(os.path.join(d, "Ajout.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 4

