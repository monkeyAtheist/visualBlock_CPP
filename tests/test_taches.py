"""Tâches (0.29) : une structure dont le cadre s'exécute dans un fil à lui, en même temps que le reste du
diagramme. Elle part dès que ce qu'elle reçoit est prêt ; on l'attend juste avant le premier nœud qui lit
l'une de ses sorties, et au plus tard à la fin du cadre qui la contient. Une variable que des tâches se
partagent passe par un verrou ; la console, la saisie, l'environnement et le hasard aussi.

    python3 -m pytest tests/test_taches.py
"""
import glob
import json
import os
import subprocess
import time

from harness import Server
from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, wire
from test_structures import generated, struct
from test_time_errors import attempt, frame, merge
from test_variables import const, rd, show, var, wr


def task(nid, x, y, w, h, nodes, wires, tunnels=()):
    """Tâche : un seul cadre."""
    return struct(nid, "task", x, y, w, h, tunnels=tunnels, frames=[frame(nodes, wires)])


def somme(nid, x, y, carres=False):
    """Boucle For qui somme i (ou i²) de 0 à N - 1 dans un registre ; N arrive par la tâche n<nid>."""
    inner = [node(nid + "a", "num.add", 160, 40)]
    wires = [wire(nid + "1", (nid, "t1"), (nid + "a", "x"))]
    if carres:
        inner.append(node(nid + "m", "num.mul", 60, 80))
        wires += [wire(nid + "2", (nid, "i"), (nid + "m", "x")), wire(nid + "3", (nid, "i"), (nid + "m", "y")),
                  wire(nid + "4", (nid + "m", "out"), (nid + "a", "y"))]
    else:
        wires.append(wire(nid + "2", (nid, "i"), (nid + "a", "y")))
    wires.append(wire(nid + "5", (nid + "a", "out"), (nid, "t1")))
    return struct(nid, "for", x, y, 260, 140, tunnels=[("t1", "shift", 40)], frames=[(inner, wires)])


def deux_taches():
    """Deux tâches calculent chacune une somme sur N valeurs ; le VI écrit les deux résultats."""
    def une(nid, y, carres):
        loop = somme(nid + "f", 60, 30, carres)
        return task(nid, 160, y, 400, 200, [const(nid + "z", "i32", 0, 10, 40), loop], [
            wire(nid + "w1", (nid, "t1"), (nid + "f", "n")), wire(nid + "w2", (nid + "z", "out"), (nid + "f", "t1")),
            wire(nid + "w3", (nid + "f", "t1"), (nid, "t2")),
        ], tunnels=[("t1", "in", 40), ("t2", "out", 60)])
    return ([
        rd("n1", "v1", 20, 120), une("n2", 20, False), une("n3", 260, True),
        wr("n4", "v2", 640, 60), wr("n5", "v3", 640, 300),
    ], [
        wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n1", "out"), ("n3", "t1")),
        wire(3, ("n2", "t2"), ("n4", "in")), wire(4, ("n3", "t2"), ("n5", "in")),
    ], [var("v1", "N", "i32", "in", 1000), var("v2", "somme", scope="out"), var("v3", "carrés", scope="out")])


def test_deux_taches_et_leurs_sorties(tmp_path):
    d = make_project(str(tmp_path), {"Main": deux_taches()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["somme = 499500", "carrés = 332833500"]
    assert "-pthread" in out   # la commande de compilation, ailleurs que sous Windows
    assert run_exe(d, "--N=10")[1] == "somme = 45\ncarrés = 285\n"

    cpp = generated(d)
    # N n'est écrit nulle part : les tâches le lisent tel quel. Chacune remplit son tunnel de sortie.
    assert ("    // Tâche [n2]\n"
            "    int32_t tunnel_n2_t2{};   // tunnel de sortie\n"
            '    flrt::Task tache_n2("la tâche n2 du VI « Main »", [&] {\n') in cpp
    assert "for (int32_t i_n2f = 0; i_n2f < N; ++i_n2f) {" in cpp
    assert "        tunnel_n2_t2 = register_n2f_t1;\n    });\n" in cpp or "        tunnel_n2_t2 = " in cpp
    # Les deux tâches partent avant qu'on attende la première ; chacune est attendue juste avant sa lecture.
    assert cpp.index("flrt::Task tache_n3") < cpp.index("tache_n2.join();")
    assert ("    tache_n2.join();   // attend la fin de la tâche [n2], et relance son erreur\n\n"
            "    // Écriture de « somme » [n4]\n") in cpp
    assert cpp.index("tache_n2.join();") < cpp.index("tache_n3.join();")
    assert "shared_" not in cpp   # aucune variable partagée

    # Tout le projet se compile avec les tâches : chaque fichier, et le CMakeLists.
    assert '#define FLRT_TASKS   // tâches : fils d\'exécution et verrous, dans fl_runtime.h\n#include "fl_runtime.h"\n' in cpp
    assert "#define FLRT_TASKS" in generated(d, "main.cpp")
    cmake = generated(d, "CMakeLists.txt")
    assert "find_package(Threads REQUIRED)\ntarget_link_libraries(P PRIVATE Threads::Threads)\n" in cmake
    strict(d)

    # Un projet sans tâche n'en paie rien.
    d2 = make_project(str(tmp_path / "sans"), {"Main": ([const("n1", "i32", 3, 20, 20), show("n2", 120, 20)], [wire(1, ("n1", "out"), ("n2", "x"))])})
    code, out = cli("run", d2)
    assert code == 0 and program_output(out) == ["3"], out
    assert "-pthread" not in out and "FLRT_TASKS" not in generated(d2) and "Threads" not in generated(d2, "CMakeLists.txt")


def test_les_taches_tournent_en_meme_temps(tmp_path):
    """Deux tâches qui attendent chacune 400 ms : le programme dure 400 ms, pas 800."""
    def attente(nid, y):
        return task(nid, 40, y, 240, 120, [const(nid + "c", "i32", 400, 20, 40), node(nid + "w", "time.wait", 120, 40)],
                    [wire(nid + "1", (nid + "c", "out"), (nid + "w", "ms"))])
    d = make_project(str(tmp_path), {"Main": ([attente("n1", 20), attente("n2", 200)], [])})
    code, out = cli("run", d)
    assert code == 0, out
    exe = os.path.join(d, "build", "bin", "P")
    durations = []
    for _ in range(3):
        start = time.monotonic()
        assert subprocess.run([exe], timeout=20).returncode == 0
        durations.append(time.monotonic() - start)
    assert 0.39 < min(durations) < 0.75, durations


def drapeau():
    """Une tâche tourne tant que « arrêt » est faux, en comptant ses tours ; le VI attend 30 ms, puis
    écrit vrai dans « arrêt ». Sans verrou, rien n'obligerait la tâche à relire la variable."""
    loop = struct("n2", "while", 60, 30, 260, 140, tunnels=[("t1", "shift", 40)], frames=[([
        rd("n3", "v1", 30, 80), node("n4", "num.inc", 120, 40),
    ], [
        wire(10, ("n2", "t1"), ("n4", "x")), wire(11, ("n4", "out"), ("n2", "t1")), wire(12, ("n3", "out"), ("n2", "stop")),
    ])])
    tache = task("n1", 300, 20, 400, 200, [const("n5", "i32", 0, 10, 40), loop], [
        wire(13, ("n5", "out"), ("n2", "t1")), wire(14, ("n2", "t1"), ("n1", "t2")),
    ], tunnels=[("t2", "out", 60)])
    return ([
        tache, const("n6", "i32", 30, 20, 260), node("n7", "time.wait", 120, 260),
        const("n8", "bool", True, 200, 320), wr("n9", "v1", 280, 320), wr("n10", "v2", 760, 60),
    ], [
        wire(1, ("n6", "out"), ("n7", "ms")), wire(2, ("n8", "out"), ("n9", "in")), wire(3, ("n1", "t2"), ("n10", "in")),
    ], [var("v1", "arrêt", "bool", "local", False), var("v2", "tours", scope="out")])


def test_un_drapeau_partage_arrete_une_tache(tmp_path):
    d = make_project(str(tmp_path), {"Main": drapeau()})
    code, out = cli("run", d)
    assert code == 0, out
    lines = program_output(out)
    assert len(lines) == 1 and lines[0].startswith("tours = ") and int(lines[0].split(" = ")[1]) >= 1, lines

    cpp = generated(d)
    # La tâche part la première, bien qu'elle soit à droite de l'attente : elle n'attend rien.
    assert cpp.index("flrt::Task tache_n1") < cpp.index("flrt::wait_ms(") or cpp.index("flrt::Task tache_n1") < cpp.index("// Attendre (ms) [n7]")
    assert "            // Lecture de « arrêt », partagée entre des tâches [n3]\n            const bool arret_n3 = flrt::shared_get(arret);\n" in cpp
    assert "    // Écriture de « arrêt », partagée entre des tâches [n9]\n    flrt::shared_set(arret, true);\n" in cpp
    strict(d)

    # L'analyse le dit à l'éditeur : la variable est partagée.
    with Server(workspace=str(tmp_path)) as srv:
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
        vars_ = res["vis"]["Main"]["vars"]
        assert vars_["v1"].get("shared") is True and "shared" not in vars_["v2"]


def chaine_partagee():
    """Une tâche écrit 3 000 fois « texte », tour à tour mille « a » et mille « b » ; pendant ce temps,
    le VI le relit 3 000 fois et compte les lectures qui ne sont ni l'un, ni l'autre, ni le texte vide."""
    n = 3000
    writer = struct("n10", "for", 30, 30, 300, 150, tunnels=[("t1", "in", 40), ("t2", "in", 80)], frames=[([
        wr("n11", "v1", 100, 30), wr("n12", "v1", 200, 90),
    ], [wire(20, ("n10", "t1"), ("n11", "in")), wire(21, ("n10", "t2"), ("n12", "in"))])])
    tache = task("n9", 300, 20, 400, 220, [const("n13", "i32", n, 5, 200), writer], [
        wire(22, ("n9", "t1"), ("n10", "t1")), wire(23, ("n9", "t2"), ("n10", "t2")), wire(24, ("n13", "out"), ("n10", "n")),
    ], tunnels=[("t1", "in", 40), ("t2", "in", 80)])
    reader = struct("n20", "for", 300, 300, 520, 220, tunnels=[("t1", "in", 30), ("t2", "in", 60), ("t3", "in", 90), ("t4", "shift", 120)], frames=[([
        rd("n21", "v1", 20, 20), node("n22", "cmp.eq", 120, 20), node("n23", "cmp.eq", 120, 70), node("n24", "cmp.eq", 120, 120),
        node("n25", "bool.or", 220, 40), node("n26", "bool.or", 300, 80), const("n27", "i32", 0, 300, 140), const("n28", "i32", 1, 300, 180),
        node("n29", "cmp.select", 380, 120), node("n30", "num.add", 460, 100),
    ], [
        wire(30, ("n21", "out"), ("n22", "x")), wire(31, ("n20", "t1"), ("n22", "y")),
        wire(32, ("n21", "out"), ("n23", "x")), wire(33, ("n20", "t2"), ("n23", "y")),
        wire(34, ("n21", "out"), ("n24", "x")), wire(35, ("n20", "t3"), ("n24", "y")),
        wire(36, ("n22", "out"), ("n25", "x")), wire(37, ("n23", "out"), ("n25", "y")),
        wire(38, ("n25", "out"), ("n26", "x")), wire(39, ("n24", "out"), ("n26", "y")),
        wire(40, ("n27", "out"), ("n29", "t")), wire(41, ("n26", "out"), ("n29", "s")), wire(42, ("n28", "out"), ("n29", "f")),
        wire(43, ("n20", "t4"), ("n30", "x")), wire(44, ("n29", "out"), ("n30", "y")), wire(45, ("n30", "out"), ("n20", "t4")),
    ])])
    return ([
        const("n1", "string", "a", 20, 20), const("n2", "string", "b", 20, 80), const("n3", "i32", 1000, 20, 140),
        node("n4", "str.repeat", 120, 20), node("n5", "str.repeat", 120, 80), const("n6", "string", "", 20, 400),
        const("n7", "i32", n, 20, 460), const("n8", "i32", 0, 20, 520), tache, reader, wr("n40", "v2", 900, 400),
    ], [
        wire(1, ("n1", "out"), ("n4", "s")), wire(2, ("n3", "out"), ("n4", "n")), wire(3, ("n2", "out"), ("n5", "s")), wire(4, ("n3", "out"), ("n5", "n")),
        wire(5, ("n4", "out"), ("n9", "t1")), wire(6, ("n5", "out"), ("n9", "t2")),
        wire(7, ("n4", "out"), ("n20", "t1")), wire(8, ("n5", "out"), ("n20", "t2")), wire(9, ("n6", "out"), ("n20", "t3")),
        wire(10, ("n7", "out"), ("n20", "n")), wire(11, ("n8", "out"), ("n20", "t4")), wire(12, ("n20", "t4"), ("n40", "in")),
    ], [var("v1", "texte", "string", "local", ""), var("v2", "écarts", scope="out")])


def test_une_chaine_partagee_se_lit_entiere(tmp_path):
    d = make_project(str(tmp_path), {"Main": chaine_partagee()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["écarts = 0"]
    cpp = generated(d)
    assert "flrt::shared_set(texte, " in cpp and "const std::string texte_n21 = flrt::shared_get(texte);" in cpp
    # Les deux chaînes calculées avant la tâche n'y sont pas recopiées : elles ne changent plus.
    assert "entree_n9" not in cpp
    strict(d)


def test_erreur_levee_dans_une_tache(tmp_path):
    """L'erreur d'une tâche reprend son chemin quand on l'attend : une gestion d'erreur autour l'attrape ;
    sans rien pour l'attraper, le programme s'arrête en l'affichant."""
    def panne(nid):
        return task(nid, 30, 30, 300, 120, [const(nid + "c", "i32", 7, 10, 20), const(nid + "m", "string", "panne du capteur", 10, 60),
                                            node(nid + "r", "err.raise", 140, 30)],
                    [wire(nid + "1", (nid + "c", "out"), (nid + "r", "code")), wire(nid + "2", (nid + "m", "out"), (nid + "r", "message"))])
    guarded = attempt("n1", 20, 20, 420, 260, body=frame([panne("n2")]),
                      handler=frame([show("n3", 120, 40)], [wire(1, ("n1", "message"), ("n3", "x"))]))
    after = [const("n4", "string", "suite", 500, 40), show("n5", 600, 40)], [wire(2, ("n4", "out"), ("n5", "x"))]
    d = make_project(str(tmp_path), {"Main": ([guarded, *after[0]], after[1])})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["panne du capteur", "suite"]
    cpp = generated(d)
    # Dans « Essayer » : la tâche part, puis on l'attend avant la fin du cadre.
    assert "        tache_n2.join();   // attend la fin de la tâche [n2], et relance son erreur\n    } catch (...) {   // en cas d'erreur\n" in cpp
    strict(d)

    d2 = make_project(str(tmp_path / "seule"), {"Main": ([panne("n1")], [])})
    code, out = cli("run", d2)
    assert code != 0 and "Erreur 7 : panne du capteur" in out, out


def test_tache_dans_une_boucle(tmp_path):
    """Une tâche par tour : elle est attendue à la fin du tour, avant que la boucle relève ses tunnels."""
    inner = task("n3", 40, 30, 200, 100, [node("n4", "num.mul", 60, 30)], [
        wire(10, ("n3", "t1"), ("n4", "x")), wire(11, ("n3", "t1"), ("n4", "y")), wire(12, ("n4", "out"), ("n3", "t2")),
    ], tunnels=[("t1", "in", 40), ("t2", "out", 40)])
    loop = struct("n2", "for", 120, 20, 320, 180, tunnels=[("t2", "out", 60, "index")], frames=[([inner], [
        wire(13, ("n2", "i"), ("n3", "t1")), wire(14, ("n3", "t2"), ("n2", "t2")),
    ])])
    main = ([const("n1", "i32", 5, 20, 40), loop, wr("n5", "v1", 520, 60)],
            [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n2", "t2"), ("n5", "in"))], [var("v1", "carrés", scope="out")])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["carrés = [0, 1, 4, 9, 16]"]
    cpp = generated(d)
    assert ("            tunnel_n3_t2 = mul_n4;\n        });\n\n"
            "        tache_n3.join();   // attend la fin de la tâche [n3], et relance son erreur\n") in cpp
    assert cpp.index("tache_n3.join();") < cpp.index(".push_back(tunnel_n3_t2);")
    strict(d)


def test_taches_dans_une_condition_et_une_desactivation(tmp_path):
    """Une tâche dans un cas d'une condition sur un entier, une autre dans une désactivation qui suit le
    mode Débogage : chacune est attendue dans son cadre, avant le « break » du cas, de part et d'autre
    du « #else »."""
    def dit(nid, text):
        return task(nid, 20, 20, 240, 100, [const(nid + "c", "string", text, 10, 30), show(nid + "p", 110, 30)],
                    [wire(nid + "1", (nid + "c", "out"), (nid + "p", "x"))])
    case = struct("n2", "case", 160, 20, 320, 160, frames=[([dit("n10", "un")], [], {"values": [1]}),
                                                            ([dit("n11", "autre")], [], {"default": True})])
    off = struct("n3", "disable", 160, 220, 320, 160, frames=[([dit("n12", "débogage")], []), ([dit("n13", "livraison")], [])], state="debug")
    main = ([rd("n1", "v1", 20, 40), case, off], [wire(1, ("n1", "out"), ("n2", "sel"))], [var("v1", "code", "i32", "in", 1)])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["un", "livraison"]
    assert run_exe(d, "--code=5")[1] == "autre\nlivraison\n"
    code, out = cli("run", d, "--debug")
    assert code == 0 and program_output(out) == ["un", "débogage"], out
    cpp = generated(d)
    assert ("            tache_n10.join();   // attend la fin de la tâche [n10], et relance son erreur\n"
            "            break;\n") in cpp
    assert "        tache_n12.join();   // attend la fin de la tâche [n12], et relance son erreur\n    }\n#else\n" in cpp \
        or "tache_n12.join();" in cpp.split("#else")[0]
    assert "tache_n13.join();" in cpp.split("#else")[1].split("#endif")[0]
    strict(d)
    strict(d, "-DFL_DEBUG")


def test_globale_partagee_par_un_sous_vi(tmp_path):
    """Une tâche appelle « Ajouter », qui ajoute « pas » à la globale « total » : « total » est partagée,
    dans « Ajouter » comme partout ; « pas », que rien n'écrit, ne l'est pas. Une séquence attend la tâche
    avant de relire le total."""
    globals_ = [{"id": "g1", "name": "total", "type": "i32", "default": 0}, {"id": "g2", "name": "pas", "type": "i32", "default": 3}]
    ajouter = ([rd("n1", "g1", 20, 20), rd("n2", "g2", 20, 80), node("n3", "num.add", 120, 40), wr("n4", "g1", 220, 40)],
               [wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "in"))])
    loop = struct("n3", "for", 40, 30, 200, 120, frames=[([node("n4", "subvi", 60, 30, vi="Ajouter")], [])])
    tache = task("n2", 30, 30, 320, 200, [const("n5", "i32", 100, 5, 40), loop], [wire(10, ("n5", "out"), ("n3", "n"))])
    seq = struct("n1", "sequence", 20, 20, 700, 280, frames=[
        ([tache], [], {"w": 380}),
        ([rd("n6", "g1", 20, 40), wr("n7", "v1", 160, 40)], [wire(11, ("n6", "out"), ("n7", "in"))], {"w": 320}),
    ])
    main = ([seq], [], [var("v1", "total lu", scope="out")])
    d = make_project(str(tmp_path), {"Main": main, "Ajouter": ajouter}, globals=globals_)
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["total lu = 300"]
    add = generated(d, "vi_Ajouter.cpp")
    assert "const int32_t total_n1 = flrt::shared_get(flg::total);" in add
    assert "flrt::shared_set(flg::total, add_n3);" in add
    assert "flrt::shared_get(flg::pas)" not in add and "flg::pas" in add
    assert "const int32_t total_n6 = flrt::shared_get(flg::total);" in generated(d)
    strict(d)


def test_les_lignes_de_la_console_restent_entieres(tmp_path):
    """Deux tâches écrivent chacune 400 lignes de 300 caractères : aucune ne se mêle à l'autre."""
    def ecrivain(nid, y, letter):
        loop = struct(nid + "f", "for", 40, 30, 220, 100, tunnels=[("t1", "in", 40)], frames=[([show(nid + "p", 80, 30)], [
            wire(nid + "1", (nid + "f", "t1"), (nid + "p", "x"))])])
        return task(nid, 30, y, 420, 200, [
            const(nid + "s", "string", letter, 5, 20), const(nid + "k", "i32", 300, 5, 70), node(nid + "r", "str.repeat", 60, 40),
            const(nid + "n", "i32", 400, 5, 150), loop,
        ], [
            wire(nid + "2", (nid + "s", "out"), (nid + "r", "s")), wire(nid + "3", (nid + "k", "out"), (nid + "r", "n")),
            wire(nid + "4", (nid + "r", "out"), (nid + "f", "t1")), wire(nid + "5", (nid + "n", "out"), (nid + "f", "n")),
        ])
    d = make_project(str(tmp_path), {"Main": ([ecrivain("n1", 20, "x"), ecrivain("n2", 260, "y")], [])})
    code, out = cli("run", d)
    assert code == 0, out
    for _ in range(3):
        rc, stdout, _err = run_exe(d)
        lines = stdout.splitlines()
        assert rc == 0 and len(lines) == 800
        assert set(lines) == {"x" * 300, "y" * 300}


def test_ce_que_l_analyse_refuse_ou_signale(tmp_path):
    # Deux tâches qui ajoutent chacune 1 au même compteur : une mise à jour peut se perdre.
    def ajout(nid, y):
        return task(nid, 30, y, 300, 120, [rd(nid + "r", "v1", 10, 30), node(nid + "i", "num.inc", 100, 30), wr(nid + "w", "v1", 200, 30)],
                    [wire(nid + "1", (nid + "r", "out"), (nid + "i", "x")), wire(nid + "2", (nid + "i", "out"), (nid + "w", "in"))])
    code, out = check(tmp_path / "rmw", {"Main": ([ajout("n1", 20), ajout("n2", 200)], [], [var("v1", "compteur", "i32", "local", 0)])})
    assert code == 0, out
    assert ("avertissement [Main / n1r] : La variable « compteur » est lue puis écrite par une tâche, et écrite par une autre en même "
            "temps : une écriture peut se glisser entre une lecture et l'écriture qui la suit, et se perdre.") in out
    # Une seule tâche qui l'ajoute, et le VI qui l'écrit avant : pas d'avertissement, la variable reste partagée.
    code, out = check(tmp_path / "seule", {"Main": ([ajout("n1", 20), const("n3", "i32", 5, 400, 20), wr("n4", "v1", 500, 20)],
                                                    [wire(1, ("n3", "out"), ("n4", "in"))], [var("v1", "compteur", "i32", "local", 0)])})
    assert code == 0 and "avertissement" not in out, out

    # Un registre sur une variable que des tâches se partagent : il la lirait sans son verrou.
    reg = struct("n2", "for", 300, 20, 260, 140, tunnels=[], frames=[([node("n3", "num.inc", 60, 40)], [
        wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n3", "out"), ("n2", "t1"))])])
    reg["tunnels"] = [{"id": "t1", "kind": "shift", "y": 40, "var": "v1"}]
    code, out = check(tmp_path / "registre", {"Main": ([
        task("n1", 20, 20, 240, 120, [const("n4", "i32", 2, 10, 30), wr("n5", "v1", 100, 30)], [wire(12, ("n4", "out"), ("n5", "in"))]),
        reg, const("n6", "i32", 3, 200, 200),
    ], [wire(13, ("n6", "out"), ("n2", "n"))], [var("v1", "compteur", "i32", "local", 0)])})
    assert code == 1
    assert ("erreur [Main / n2] : Un registre de cette boucle travaille sur « compteur », une variable que des tâches se partagent : il "
            "la lirait et l'écrirait sans passer par son verrou.") in out
    # La même tâche, dans le cadre qu'une désactivation écarte : rien n'en est généré, la variable n'est pas partagée.
    off = struct("n7", "disable", 20, 20, 300, 180, frames=[([], []), ([
        task("n1", 20, 20, 240, 120, [const("n4", "i32", 2, 10, 30), wr("n5", "v1", 100, 30)], [wire(12, ("n4", "out"), ("n5", "in"))]),
    ], [])], state="on")
    d = make_project(str(tmp_path / "ecartee"), {"Main": ([off, reg, const("n6", "i32", 3, 200, 300), wr("n8", "v2", 700, 40)],
                                                          [wire(13, ("n6", "out"), ("n2", "n")), wire(14, ("n2", "t1"), ("n8", "in"))],
                                                          [var("v1", "compteur", "i32", "local", 0), var("v2", "fin", scope="out")])})
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["fin = 3"], out
    assert "shared_" not in generated(d) and "Task" not in generated(d)

    # Les nœuds d'arguments restent dans le fil d'exécution du VI.
    somme_vi = ([task("n1", 20, 20, 240, 120, [node("n2", "argcount", 20, 30), show("n3", 120, 30)], [wire(1, ("n2", "out"), ("n3", "x"))])], [],
                [dict(var("v1", "valeurs", "i32[]", "in", []), repeat=True)])
    code, out = check(tmp_path / "args", {"Main": ([node("n1", "subvi", 20, 20, vi="Somme", repeat=2)], []), "Somme": somme_vi})
    assert "erreur [Somme / n2] : Un nœud d'arguments ne s'emploie ni dans une tâche ni dans une boucle For aux tours parallèles" in out, out

    # Tunnels : un tunnel de sortie se câble à l'intérieur ; ni indexation, ni registre sur une tâche.
    t = task("n1", 20, 20, 240, 120, [], [], tunnels=[("t1", "out", 40), ("t2", "in", 80, "index"), ("t3", "shift", 100)])
    code, out = check(tmp_path / "tunnels", {"Main": ([t, show("n2", 400, 40)], [wire(1, ("n1", "t1"), ("n2", "x"))])})
    assert code == 1
    assert "Un tunnel de sortie de la tâche n'est pas câblé à l'intérieur." in out
    assert "Un tunnel de la tâche est indexé : l'indexation n'a de sens que sur une boucle." in out
    assert "Un registre à décalage n'a de sens que sur une boucle." in out


def test_entree_copiee_au_depart_de_la_tache(tmp_path):
    """Une tâche reçoit la valeur du fil au moment où elle part : le VI peut écrire ensuite la variable lue,
    la tâche garde l'ancienne valeur. La lecture désigne la variable elle-même ; la tâche en prend copie."""
    tache = task("n2", 160, 20, 260, 140, [const("n3", "i32", 50, 10, 70), node("n4", "time.wait", 100, 70), show("n5", 120, 20)],
                 [wire(10, ("n3", "out"), ("n4", "ms")), wire(11, ("n2", "t1"), ("n5", "x"))], tunnels=[("t1", "in", 40)])
    main = ([rd("n1", "v1", 20, 40), tache, const("n6", "i32", 9, 300, 240), wr("n7", "v1", 400, 240)],
            [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n6", "out"), ("n7", "in"))], [var("v1", "x", "i32", "local", 4)])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["4"]
    cpp = generated(d)
    assert "    const int32_t entree_n2_t1 = x;   // pris au départ de la tâche\n" in cpp
    assert "flrt::print(entree_n2_t1);" in cpp
    assert "shared_" not in cpp   # la tâche n'accède pas à « x » : seul le VI le fait
    strict(d)


def test_format_19(tmp_path):
    """Une tâche fait un VI au format 19 : une version antérieure ne la connaît pas."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    data = {"format": 18, "description": "", "diagram": {"nodes": [task("n1", 20, 20, 200, 100, [], [])], "wires": []}}
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        saved = json.load(f)
    assert saved["format"] == 19 and saved["diagram"]["nodes"][0]["type"] == "task"
    # Une tâche vide ne génère rien.
    code, out = cli("run", d)
    assert code == 0, out
    assert "Task" not in generated(d)


def test_sans_course_de_donnees(tmp_path):
    """ThreadSanitizer, sur les programmes qui partagent des variables, des chaînes et la console."""
    projects = {
        "drapeau": ({"Main": drapeau()}, {}),
        "chaine": ({"Main": chaine_partagee()}, {}),
        "taches": ({"Main": deux_taches()}, {}),
    }
    for name, (vis, kw) in projects.items():
        d = make_project(str(tmp_path / name), vis, **kw)
        code, out = cli("build", d)
        assert code == 0, out
        gen = os.path.join(d, "build", "gen")
        exe = os.path.join(d, "build", "tsan")
        sources = sorted(glob.glob(os.path.join(gen, "*.cpp")))
        r = subprocess.run(["g++", "-std=c++17", "-O1", "-g", "-fsanitize=thread", "-pthread", "-I", gen, "-o", exe, *sources],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        for _ in range(2):
            r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
            assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (name, r.stderr[:3000])
