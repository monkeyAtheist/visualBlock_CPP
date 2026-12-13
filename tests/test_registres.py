"""Registres à décalage qui travaillent sur une variable (0.20) : la boucle lit la variable au début de
chaque tour et y écrit à la fin, sans copie, là où il fallait une lecture et une écriture dans la boucle.
Comparés au registre sur une copie ; erreurs ; type automatique ; format 13 ; et l'expression C++ de
chaque valeur, que l'aperçu du code donne pour la fiche d'un fil.

    python3 -m pytest tests/test_registres.py
"""
import json
import os

from harness import Server
from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def loop(nid, kind, x, y, w, h, tunnels, frames, **props):
    """Boucle dont les tunnels sont donnés tels quels : un registre sur une variable porte « var »."""
    s = struct(nid, kind, x, y, w, h, frames=frames, **props)
    s["tunnels"] = tunnels
    return s


def reg(tid, y, on=None):
    t = {"id": tid, "kind": "shift", "y": y}
    if on:
        t["var"] = on
    return t


def compteur(kind="for", extra=(), extra_wires=()):
    """total = 1 + 2 + … + N : la boucle travaille sur « total » par un registre, là où
    test_variables.compteur_dans_une_boucle la lit et l'écrit par deux accès."""
    inner = [node("n4", "num.inc", 30, 100), node("n5", "num.add", 150, 60)] + list(extra)
    wires = [wire(10, ("n2", "i"), ("n4", "x")), wire(11, ("n2", "t1"), ("n5", "x")), wire(12, ("n4", "out"), ("n5", "y")),
             wire(13, ("n5", "out"), ("n2", "t1"))] + list(extra_wires)
    tunnels = [reg("t1", 60, "v2")]
    outside = [wire(1, ("n1", "out"), ("n2", "n" if kind == "for" else "t2")), wire(2, ("n8", "out"), ("n9", "in"))]
    if kind == "while":
        inner.append(node("n7", "cmp.ge", 150, 140))
        wires += [wire(14, ("n4", "out"), ("n7", "x")), wire(15, ("n2", "t2"), ("n7", "y")), wire(16, ("n7", "out"), ("n2", "stop"))]
        tunnels.append({"id": "t2", "kind": "in", "y": 150})
    return ([rd("n1", "v1", 20, 60), loop("n2", kind, 160, 20, 360, 200, tunnels, [(inner, wires)]),
             rd("n8", "v2", 560, 60), wr("n9", "v3", 680, 60)],
            outside,
            [var("v1", "N", "i32", "in", 5), var("v2", "total"), var("v3", "somme", scope="out")])


def test_un_registre_sur_une_variable(tmp_path):
    """Le même programme qu'avec deux accès dans la boucle, et le même C++ : la variable elle-même, lue et
    écrite à chaque tour."""
    code, out, d = run_project(tmp_path, {"Main": compteur()})
    assert code == 0, out
    assert program_output(out) == ["somme = 15"]
    assert run_exe(d, "--N=100")[1] == "somme = 5050\n"
    assert run_exe(d, "--N=0")[1] == "somme = 0\n"      # aucun tour : la variable garde sa valeur initiale
    cpp = generated(d)
    assert (
        "    // Variables locales\n"
        "    int32_t total = 0;\n"
        "\n"
        "    // Boucle For [n2]\n"
        "    // Registre sur « total » : la boucle la lit au début de chaque tour, et l'écrit à la fin\n"
        "    for (int32_t i_n2 = 0; i_n2 < N; ++i_n2) {\n"
        "        // Incrémenter [n4]\n"
        "        const int32_t inc_n4 = i_n2 + 1;\n"
        "\n"
        "        // Additionner [n5]\n"
        "        const int32_t add_n5 = total + inc_n4;\n"
        "\n"
        "        total = add_n5;\n"
        "    }\n"
        "\n"
        "    // Écriture de « somme » [n9]\n"
        "    somme = total;\n"
    ) in cpp
    strict(d)


def test_dans_une_boucle_while(tmp_path):
    """La condition d'arrêt se lit avant que le registre n'écrive la variable."""
    code, out, d = run_project(tmp_path, {"Main": compteur("while")})
    assert code == 0, out
    assert program_output(out) == ["somme = 15"]
    assert run_exe(d, "--N=1")[1] == "somme = 1\n"      # une boucle While fait toujours un tour
    strict(d)


def test_une_ecriture_dans_la_boucle(tmp_path):
    """Le contenu de la boucle écrit lui aussi dans la variable : le registre en garde la valeur du début
    du tour, par une copie, et l'écrit à la fin. Une lecture placée après l'écriture voit 1000."""
    extra = [const("c", "i32", 1000, 30, 160), wr("w", "v2", 150, 160), rd("r", "v2", 260, 160), show("s", 300, 160)]
    code, out, d = run_project(tmp_path, {"Main": compteur(extra=extra, extra_wires=[wire(17, ("c", "out"), ("w", "in")),
                                                                                     wire(18, ("r", "out"), ("s", "x"))])})
    assert code == 0, out
    assert program_output(out) == ["1000"] * 5 + ["somme = 15"]
    cpp = generated(d)
    assert "        const int32_t total_n2 = total;   // valeur au début du tour\n" in cpp
    assert "        const int32_t add_n5 = total_n2 + inc_n4;\n" in cpp
    assert "        total = add_n5;\n    }\n" in cpp
    strict(d)


def test_sur_une_globale_ou_sur_une_copie(tmp_path):
    """Un sous-VI appelé dans la boucle lit la globale : il la voit changer quand le registre travaille sur
    elle, pas quand il travaille sur une copie, qui ne la change pas."""
    voir = ([rd("a", "g1", 20, 20), show("b", 160, 20)], [wire(1, ("a", "out"), ("b", "x"))])
    sur_variable = ([const("k", "i32", 3, 20, 40),
                     loop("n2", "for", 160, 20, 300, 160, [reg("t1", 60, "g1")], [([
                         node("c", "subvi", 40, 100, vi="Voir"), node("n", "num.inc", 150, 50),
                     ], [wire(10, ("n2", "t1"), ("n", "x")), wire(11, ("n", "out"), ("n2", "t1"))])]),
                     rd("r", "g1", 520, 60), show("s", 640, 60)],
                    [wire(1, ("k", "out"), ("n2", "n")), wire(2, ("r", "out"), ("s", "x"))])
    sur_copie = ([const("k", "i32", 3, 20, 40), rd("r0", "g1", 20, 80),
                  loop("n2", "for", 160, 20, 300, 160, [reg("t1", 60)], [([
                      node("c", "subvi", 40, 100, vi="Voir"), node("n", "num.inc", 150, 50),
                  ], [wire(10, ("n2", "t1"), ("n", "x")), wire(11, ("n", "out"), ("n2", "t1"))])]),
                  show("s1", 520, 60), rd("r", "g1", 520, 140), show("s", 640, 140)],
                 [wire(1, ("k", "out"), ("n2", "n")), wire(2, ("r0", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("s1", "x")),
                  wire(4, ("r", "out"), ("s", "x"))])
    glob = [{"id": "g1", "name": "compteur", "type": "i32", "default": 0}]
    code, out, d = run_project(tmp_path / "a", {"Main": sur_variable, "Voir": voir}, globals=glob)
    assert code == 0, out
    assert program_output(out) == ["0", "1", "2", "3"]
    cpp = generated(d)
    # Un sous-VI pourrait écrire dans la globale : le registre en prend la valeur au début du tour.
    assert "        const int32_t compteur_n2 = flg::compteur;   // valeur au début du tour\n" in cpp
    assert "        const int32_t inc_n = compteur_n2 + 1;\n\n        flg::compteur = inc_n;\n    }\n" in cpp
    strict(d)
    code, out, d = run_project(tmp_path / "b", {"Main": sur_copie, "Voir": voir}, globals=glob)
    assert code == 0, out
    assert program_output(out) == ["0", "0", "0", "3", "0"]


def test_la_valeur_apres_la_boucle(tmp_path):
    """À droite et dehors, le registre donne la valeur de la variable après la boucle. Écrite de nouveau
    avant que cette valeur ne serve, la variable en laisse une copie ; sinon, elle sert elle-même."""
    main = list(compteur())
    nodes, wires, variables = main
    nodes = [n for n in nodes if n["id"] not in ("n8", "n9")] + [
        const("c", "i32", 99, 560, 200), wr("w", "v2", 620, 200), show("p", 700, 20), rd("r", "v2", 800, 200), show("p2", 900, 200)]
    wires = [w for w in wires if w["id"] != "w2"] + [wire(3, ("n2", "t1"), ("p", "x")), wire(4, ("c", "out"), ("w", "in")),
                                                      wire(5, ("r", "out"), ("p2", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, variables[:2])})
    assert code == 0, out
    assert program_output(out) == ["15", "99"]
    cpp = generated(d)
    assert "    }\n    const int32_t total_n2 = total;   // après la boucle\n" in cpp
    strict(d)


def test_deux_registres_qui_s_echangent(tmp_path):
    """a et b s'échangent à chaque tour : les deux nouvelles valeurs se calculent avant d'écrire."""
    body = ([], [wire(10, ("n2", "t1"), ("n2", "t2")), wire(11, ("n2", "t2"), ("n2", "t1"))])
    main = ([const("k", "i32", 3, 20, 40), loop("n2", "for", 160, 20, 240, 160, [reg("t1", 60, "a"), reg("t2", 100, "b")], [body]),
             rd("ra", "a", 460, 40), show("pa", 560, 40), rd("rb", "b", 460, 100), show("pb", 560, 100)],
            [wire(1, ("k", "out"), ("n2", "n")), wire(2, ("ra", "out"), ("pa", "x")), wire(3, ("rb", "out"), ("pb", "x"))],
            [var("a", "a", "i32", "local", 1), var("b", "b", "i32", "local", 2)])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["2", "1"]
    cpp = generated(d)
    assert "        const int32_t a_suivant = b;\n        const int32_t b_suivant = a;\n        a = a_suivant;\n        b = b_suivant;\n" in cpp
    strict(d)


def test_type_automatique(tmp_path):
    """Ce que le registre écrit compte pour le type d'une variable automatique : un entier écrit avant la
    boucle, un flottant par le registre, la variable est flottante. Écrite par le seul registre, à partir
    d'elle-même, elle prend le type que lui donneraient une lecture et une écriture dans la boucle."""
    body = ([const("h", "f64", 1.5, 40, 100), node("a", "num.add", 150, 50)],
            [wire(10, ("n2", "t1"), ("a", "x")), wire(11, ("h", "out"), ("a", "y")), wire(12, ("a", "out"), ("n2", "t1"))])
    main = ([const("z", "i32", 0, 20, 20), wr("w", "v", 100, 20), const("k", "i32", 2, 20, 80),
             loop("n2", "for", 200, 20, 260, 160, [reg("t1", 60, "v")], [body]), rd("r", "v", 520, 60), show("p", 620, 60)],
            [wire(1, ("z", "out"), ("w", "in")), wire(2, ("k", "out"), ("n2", "n")), wire(3, ("r", "out"), ("p", "x"))],
            [var("v", "total")])
    code, out, d = run_project(tmp_path / "a", {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["3"]
    assert "    double total = 0.0;\n" in generated(d)

    # Écrite par le seul registre, et à partir d'elle seule.
    lui_meme = ([node("n", "num.inc", 100, 50)], [wire(10, ("n2", "t1"), ("n", "x")), wire(11, ("n", "out"), ("n2", "t1"))])
    seul = ([main[0][2], loop("n2", "for", 200, 20, 260, 160, [reg("t1", 60, "v")], [lui_meme]), main[0][4], main[0][5]],
            main[1][1:], main[2])
    code, out, d = run_project(tmp_path / "b", {"Main": seul})
    assert code == 0, out
    assert program_output(out) == ["2"]
    assert "    double total = 0.0;\n" in generated(d)
    deux_acces = ([rd("r1", "v", 20, 40), node("n", "num.inc", 100, 50), wr("w1", "v", 200, 50)],
                  [wire(10, ("r1", "out"), ("n", "x")), wire(11, ("n", "out"), ("w1", "in"))])
    pareil = ([main[0][2], struct("n2", "for", 200, 20, 260, 160, frames=[deux_acces]), main[0][4], main[0][5]], main[1][1:], main[2])
    code, out, d = run_project(tmp_path / "c", {"Main": pareil})
    assert code == 0 and program_output(out) == ["2"] and "    double total = 0.0;\n" in generated(d)


def test_ce_qui_est_refuse(tmp_path):
    """Une valeur initiale câblée, une variable disparue, une constante, rien à droite, un type qui ne
    s'accorde pas, « var » ailleurs que sur un registre."""
    def one(tunnel, inner_wires, outer_nodes=(), outer_wires=(), variables=(var("v", "total", "f64"),), **kw):
        main = ([const("k", "i32", 3, 20, 40), *outer_nodes,
                 loop("n2", "for", 160, 20, 240, 160, [tunnel], [([const("s", "string", "x", 40, 100)], list(inner_wires))])],
                [wire(1, ("k", "out"), ("n2", "n")), *outer_wires], list(variables))
        return check(tmp_path / tunnel["id"], {"Main": main}, **kw)

    same = [wire(10, ("n2", "t1"), ("n2", "t1"))]
    code, out = one(reg("t1", 60, "v"), same, [const("i", "f64", 2, 20, 100)], [wire(2, ("i", "out"), ("n2", "t1"))])
    assert code == 1 and "Le registre sur la variable « total » part de la valeur de la variable : il ne prend pas de valeur initiale à gauche." in out
    code, out = one(reg("t2", 60, "zz"), [wire(10, ("n2", "t2"), ("n2", "t2"))])
    assert code == 1 and ("Un registre à décalage de la boucle For travaille sur une variable qui n'existe plus : "
                          "choisissez-en une autre, ou faites-le travailler sur une copie.") in out
    code, out = one(reg("t3", 60, "g1"), [wire(10, ("n2", "t3"), ("n2", "t3"))], variables=(),
                    globals=[{"id": "g1", "name": "K", "type": "f64", "const": True, "default": 1}])
    assert code == 1 and ("« K » est une constante du projet : un registre ne peut pas travailler dessus, puisqu'il y écrit à chaque tour. "
                          "Faites-le travailler sur une copie.") in out
    code, out = one(reg("t4", 60, "v"), [])
    assert code == 1 and ("Le registre sur la variable « total » n'est pas câblé à droite : reliez-y la valeur à écrire dans la variable "
                          "à la fin de chaque tour.") in out
    code, out = one(reg("t5", 60, "v"), [wire(10, ("s", "out"), ("n2", "t5"))])
    assert code == 1 and ("Types incompatibles sur le registre de la variable « total » : la variable est flottant (DBL), la valeur "
                          "renvoyée chaîne.") in out

    d = make_project(str(tmp_path / "f"), {"Main": ([loop("n2", "for", 0, 0, 200, 120, [{"id": "t1", "kind": "in", "y": 40, "var": "v"}],
                                                          [([], [])])], [])})
    code, out = cli("check", d)
    assert "tunnel mal formé dans la structure n2 (« var » ne se porte que sur un registre à décalage, et nomme une variable)" in out


def test_sur_une_entree_du_vi(tmp_path):
    """Un registre sur une entrée du VI l'écrit : le VI travaille sur sa copie, un tableau passe par copie
    et non plus par référence, et l'appelant ne voit rien changer."""
    ajout = ([const("k", "i32", 3, 20, 40),
              loop("n2", "for", 160, 20, 260, 160, [reg("t1", 60, "t")], [([node("a", "arr.append", 120, 50)],
                   [wire(10, ("n2", "t1"), ("a", "a")), wire(11, ("n2", "i"), ("a", "x")), wire(12, ("a", "out"), ("n2", "t1"))])]),
              rd("r", "t", 460, 60), node("z", "arr.size", 560, 60), wr("w", "n", 660, 60)],
             [wire(1, ("k", "out"), ("n2", "n")), wire(2, ("r", "out"), ("z", "a")), wire(3, ("z", "out"), ("w", "in"))],
             [var("t", "t", "f64[]", "in", [1.5]), var("n", "taille", "i32", "out", 0)])
    main = ([rd("a", "m", 20, 20), node("c", "subvi", 140, 20, vi="Ajout"), show("p", 320, 20), rd("b", "m", 140, 100),
             node("z", "arr.size", 240, 100), show("q", 340, 100)],
            [wire(1, ("a", "out"), ("c", "t")), wire(2, ("c", "n"), ("p", "x")), wire(3, ("b", "out"), ("z", "a")),
             wire(4, ("z", "out"), ("q", "x"))],
            [var("m", "mesures", "f64[]", "local", [1, 2])])
    code, out, d = run_project(tmp_path, {"Main": main, "Ajout": ajout})
    assert code == 0, out
    assert program_output(out) == ["5", "2"]
    header = open(os.path.join(d, "build", "gen", "vi_Ajout.h"), encoding="utf-8").read()
    assert "void vi_Ajout(std::vector<double> t, int32_t& taille);" in header
    strict(d)


def test_format_13():
    """Un VI qui a un registre sur une variable s'écrit au format 13 ; sans, il redescend."""
    with Server() as srv:
        assert srv.post("/api/project/create", {"name": "Reg"})[0] == 200
        nodes, wires, variables = compteur()
        data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}
        assert srv.post("/api/vi/save", {"project": "Reg", "vi": "Main", "data": data})[0] == 200
        path = os.path.join(srv.workspace, "Reg", "Main.vi.json")
        saved = json.load(open(path, encoding="utf-8"))
        assert saved["format"] == 13
        assert saved["diagram"]["nodes"][1]["tunnels"] == [{"id": "t1", "kind": "shift", "y": 60, "var": "v2"}]
        nodes[1]["tunnels"][0].pop("var")
        assert srv.post("/api/vi/save", {"project": "Reg", "vi": "Main", "data": data})[0] == 200
        assert json.load(open(path, encoding="utf-8"))["format"] < 13


def test_l_expression_de_chaque_valeur():
    """L'aperçu du code donne, à la demande, l'expression C++ de chaque valeur : ce que la fiche d'un fil
    montre. Le registre sur une variable, c'est la variable ; une valeur écrite en place, son expression."""
    with Server() as srv:
        assert srv.post("/api/project/create", {"name": "Val"})[0] == 200
        nodes, wires, variables = compteur()
        data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}
        _, res = srv.post("/api/codegen", {"project": "Val", "vi": "Main", "overrides": {"Main": data}, "values": True})
        values = res["values"]
        assert values["n2:t1"] == "total"
        assert values["n5.out"] == "add_n5" and values["n4.out"] == "inc_n4" and values["n2:i"] == "i_n2"
        assert values["n1.out"] == "N"
        # Sans la demande, rien de plus que les fichiers.
        _, res = srv.post("/api/codegen", {"project": "Val", "vi": "Main", "overrides": {"Main": data}})
        assert "values" not in res and res["files"]


def test_une_globale_encore_utilisee_par_un_registre(tmp_path):
    """Le serveur refuse de retirer une globale sur laquelle travaille un registre."""
    root = str(tmp_path / "ws")
    os.makedirs(root)
    main = ([const("k", "i32", 3, 20, 40), loop("n2", "for", 160, 20, 240, 160, [reg("t1", 60, "g1")],
                                                 [([], [wire(10, ("n2", "t1"), ("n2", "t1"))])])],
            [wire(1, ("k", "out"), ("n2", "n"))])
    make_project(root, {"Main": main}, globals=[{"id": "g1", "name": "compteur", "type": "i32"}])
    with Server(workspace=root) as srv:
        code, res = srv.post("/api/project/globals", {"project": "P", "globals": []})
    assert code == 400 and "La variable globale « compteur » est encore utilisée par le VI « Main »." in res["error"]
