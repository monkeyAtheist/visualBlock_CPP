"""Exécution parallèle, suite et fin (0.34) : la boucle For dont les tours s'exécutent en même temps, le verrou
lecteurs-écrivain, que la section exclusive tient pour lire ou pour écrire, et le compteur atomique.

    python3 -m pytest tests/test_parallele.py
"""
import json
import os
import subprocess
import time

from harness import Server
from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, wire
from test_structures import generated, struct
from test_synchro import section, sequence, task, wait
from test_time_errors import attempt, frame
from test_variables import const, rd, show, var, wr


def chrono(d, *args):
    """Lance l'exécutable du projet : ce qu'il écrit, et le temps qu'il met, en secondes."""
    start = time.time()
    code, out, err = run_exe(d, *args)
    assert code == 0, (out, err)
    return out, time.time() - start


def parallel(loop, workers=0):
    """La même boucle For, ses tours en parallèle."""
    loop["props"] = dict(loop.get("props", {}), parallel=True, **({"workers": workers} if workers else {}))
    return loop


# --- des tours qui s'exécutent en même temps --------------------------------------------------------

def carres(workers=-1, n=8, ms=100, en_parallele=True):
    """Chaque tour attend ms, puis rend i × i par un tunnel indexé, « i > 3 » par un autre, et i × i encore par
    un tunnel ordinaire : la somme des carrés, un booléen par tour, et la valeur du dernier tour."""
    w_nodes, w_wires = wait("a", ms, 20, 30)
    loop = struct("f1", "for", 100, 20, 420, 200, tunnels=[("t1", "out", 60, "index"), ("t2", "out", 100, "index"), ("t3", "out", 140)], frames=[(
        w_nodes + [node("m1", "num.mul", 220, 60), node("p1", "cmp.gt", 220, 120), const("k3", "i32", 3, 150, 150)],
        w_wires + [wire(10, ("f1", "i"), ("m1", "x")), wire(11, ("f1", "i"), ("m1", "y")), wire(12, ("m1", "out"), ("f1", "t1")),
                   wire(13, ("f1", "i"), ("p1", "x")), wire(14, ("k3", "out"), ("p1", "y")), wire(15, ("p1", "out"), ("f1", "t2")),
                   wire(16, ("m1", "out"), ("f1", "t3"))])])
    if en_parallele:
        parallel(loop, workers)
    return ([const("n1", "i32", n, 10, 40), loop, node("s1", "arr.sum", 560, 60), wr("o1", "v1", 660, 60), wr("o2", "v2", 660, 120), wr("o3", "v3", 660, 160)],
            [wire(1, ("n1", "out"), ("f1", "n")), wire(2, ("f1", "t1"), ("s1", "a")), wire(3, ("s1", "out"), ("o1", "in")), wire(4, ("f1", "t2"), ("o2", "in")),
             wire(5, ("f1", "t3"), ("o3", "in"))],
            [var("v1", "somme", scope="out"), var("v2", "grands", scope="out"), var("v3", "dernier", scope="out")])


ATTENDU = "somme = 140\ngrands = [false, false, false, false, true, true, true, true]\ndernier = 49\n"


def test_tours_paralleles(tmp_path):
    """Huit tours de 100 ms, un fil d'exécution par tour : 100 ms et non 800. Chaque valeur est à la place de
    son tour, quel que soit l'ordre où ils finissent ; le tunnel ordinaire garde celle du dernier tour."""
    d = make_project(str(tmp_path / "par"), {"Main": carres()})
    code, out = cli("build", d)
    assert code == 0, out
    assert "-pthread" in out   # une boucle parallèle a ses fils d'exécution, comme une tâche
    for _ in range(3):
        text, seconds = chrono(d)
        assert text == ATTENDU
        assert seconds < 0.5, seconds
    cpp = generated(d)
    assert "#define FLRT_TASKS" in cpp
    assert ("    // Boucle For aux tours parallèles [f1]\n"
            "    flrt::Slots<int32_t> tours_f1_t1(8);   // tunnel de sortie indexé : une case par tour\n"
            "    flrt::Slots<bool> tours_f1_t2(8);   // tunnel de sortie indexé : une case par tour\n"
            "    int32_t tunnel_f1_t3{};   // tunnel de sortie : la valeur du dernier tour\n"
            '    flrt::parallel_for(8, -1, "un tour de la boucle For f1 du VI « Main »", [&](const int32_t i_f1) {\n') in cpp, cpp
    assert ("        tours_f1_t1.put(i_f1, mul_m1);\n"
            "        tours_f1_t2.put(i_f1, gt_p1);\n"
            "        if (i_f1 == 8 - 1) tunnel_f1_t3 = mul_m1;   // le dernier tour\n"
            "    });\n"
            "    const std::vector<int32_t> tunnel_f1_t1 = tours_f1_t1.take();\n"
            "    const std::vector<bool> tunnel_f1_t2 = tours_f1_t2.take();\n") in cpp, cpp
    strict(d)

    # La même boucle, ses tours l'un après l'autre : le même résultat, huit fois plus long, et aucun fil d'exécution.
    d = make_project(str(tmp_path / "seq"), {"Main": carres(en_parallele=False)})
    assert cli("build", d)[0] == 0
    text, seconds = chrono(d)
    assert text == ATTENDU and seconds >= 0.8
    assert "FLRT_TASKS" not in generated(d) and "parallel_for" not in generated(d)


def test_nombre_de_fils(tmp_path):
    """Deux fils pour huit tours de 100 ms : quatre vagues. Un seul : les tours se suivent. Autant que de cœurs :
    le réglage par défaut."""
    d = make_project(str(tmp_path / "deux"), {"Main": carres(workers=2)})
    assert cli("build", d)[0] == 0
    text, seconds = chrono(d)
    assert text == ATTENDU and 0.39 <= seconds < 0.7, seconds
    assert "flrt::parallel_for(8, 2, " in generated(d)

    d = make_project(str(tmp_path / "un"), {"Main": carres(workers=1)})
    assert cli("build", d)[0] == 0
    text, seconds = chrono(d)
    assert text == ATTENDU and seconds >= 0.8, seconds

    d = make_project(str(tmp_path / "coeurs"), {"Main": carres(workers=0, ms=10)})
    assert cli("build", d)[0] == 0
    assert chrono(d)[0] == ATTENDU
    assert "flrt::parallel_for(8, 0, " in generated(d)


def test_tableaux_indexes_et_aucun_tour(tmp_path):
    """N libre : la boucle fait autant de tours que le plus court des tableaux indexés. Une valeur qui traverse
    la boucle se prend à l'entrée. Sans aucun tour, les tunnels rendent un tableau vide et la valeur par défaut."""
    def produits(n=None):
        loop = parallel(struct("f1", "for", 200, 20, 300, 200, tunnels=[("a", "in", 50, "index"), ("b", "in", 90, "index"), ("c", "in", 150),
                                                                         ("p", "out", 60, "index"), ("d", "out", 150), ("e", "out", 110)],
                               frames=[([node("m1", "num.mul", 120, 50)],
                                        [wire(10, ("f1", "a"), ("m1", "x")), wire(11, ("f1", "b"), ("m1", "y")), wire(12, ("m1", "out"), ("f1", "p")),
                                         wire(13, ("f1", "c"), ("f1", "d")), wire(14, ("m1", "out"), ("f1", "e"))])]), 3)
        nodes = [node("a1", "const.f64_array", 20, 40, value=[1, 2, 3, 4, 5]), node("b1", "const.f64_array", 20, 100, value=[10, 20, 30]),
                 const("c1", "string", "tel quel", 20, 170), loop, wr("o1", "v1", 560, 60), wr("o2", "v2", 560, 110), wr("o3", "v3", 560, 160)]
        wires = [wire(1, ("a1", "out"), ("f1", "a")), wire(2, ("b1", "out"), ("f1", "b")), wire(3, ("c1", "out"), ("f1", "c")),
                 wire(4, ("f1", "p"), ("o1", "in")), wire(5, ("f1", "e"), ("o2", "in")), wire(6, ("f1", "d"), ("o3", "in"))]
        if n is not None:
            nodes.append(const("n1", "i32", n, 120, 0))
            wires.append(wire(7, ("n1", "out"), ("f1", "n")))
        return (nodes, wires, [var("v1", "produits", scope="out"), var("v2", "dernier", scope="out"), var("v3", "texte", scope="out")])

    d = make_project(str(tmp_path / "libre"), {"Main": produits()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["produits = [10, 40, 90]", "dernier = 90", "texte = tel quel"]
    cpp = generated(d)
    assert "const int32_t n_f1 = flrt::fewest(flrt::size(f64_array_a1), flrt::size(f64_array_b1));" in cpp, cpp
    assert "const std::string tunnel_f1_d = c1;   // traverse la boucle" in cpp or "   // traverse la boucle\n" in cpp, cpp
    strict(d)

    d = make_project(str(tmp_path / "deux"), {"Main": produits(2)})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["produits = [10, 40]", "dernier = 40", "texte = tel quel"]

    d = make_project(str(tmp_path / "zero"), {"Main": produits(0)})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["produits = []", "dernier = 0", "texte = tel quel"]


def test_boucles_imbriquees(tmp_path):
    """Une boucle parallèle dans une boucle parallèle : une table de multiplication, chaque case à sa place. Dans
    un tour, la boucle intérieure réglée sur « autant que de cœurs » fait ses tours l'un après l'autre."""
    inner = parallel(struct("f2", "for", 40, 30, 240, 130, tunnels=[("a", "in", 60), ("p", "out", 60, "index")], frames=[(
        [node("m1", "num.mul", 100, 50)],
        [wire(20, ("f2", "i"), ("m1", "x")), wire(21, ("f2", "a"), ("m1", "y")), wire(22, ("m1", "out"), ("f2", "p"))])]))
    outer = parallel(struct("f1", "for", 120, 20, 340, 220, tunnels=[("p", "out", 90, "index")], frames=[(
        [const("n2", "i32", 4, 0, 50), inner],
        [wire(10, ("n2", "out"), ("f2", "n")), wire(11, ("f1", "i"), ("f2", "a")), wire(12, ("f2", "p"), ("f1", "p"))])]), 3)
    vi = ([const("n1", "i32", 3, 20, 40), outer, wr("o1", "v1", 520, 100)],
          [wire(1, ("n1", "out"), ("f1", "n")), wire(2, ("f1", "p"), ("o1", "in"))], [var("v1", "table", scope="out")])
    d = make_project(str(tmp_path), {"Main": vi})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["table = [[0, 0, 0, 0], [0, 1, 2, 3], [0, 2, 4, 6]]"]
    cpp = generated(d)
    assert "flrt::Slots<std::vector<int32_t>> tours_f1_p(3);" in cpp and "flrt::Slots<int32_t> tours_f2_p(4);" in cpp, cpp
    strict(d)


# --- ce que les tours se partagent -------------------------------------------------------------------

def cumul(avec_section, n=500):
    """total = total + i, dans chaque tour : sous une section exclusive, ou non."""
    inner = ([rd("r1", "v1", 10, 30), node("a1", "num.add", 110, 30), wr("w1", "v1", 200, 30)],
             [wire(20, ("r1", "out"), ("a1", "x")), wire(22, ("a1", "out"), ("w1", "in"))])
    if avec_section:
        body = ([section("s1", 60, 30, 280, 110, inner[0], inner[1] + [wire(21, ("s1", "t1"), ("a1", "y"))], tunnels=[("t1", "in", 60)])],
                [wire(23, ("f1", "i"), ("s1", "t1"))])
    else:
        body = (inner[0], inner[1] + [wire(21, ("f1", "i"), ("a1", "y"))])
    loop = parallel(struct("f1", "for", 100, 20, 400, 180, frames=[body]), 4)
    seq = sequence("q1", 10, 10, 700, 260, [([const("n1", "i32", n, 10, 40), loop], [wire(1, ("n1", "out"), ("f1", "n"))]),
                                           ([rd("r9", "v1", 20, 40), wr("w9", "v2", 120, 40)], [wire(2, ("r9", "out"), ("w9", "in"))])])
    return ([seq], [], [var("v1", "total", "i32", "local", 0), var("v2", "somme", scope="out")])


def test_variable_ecrite_par_les_tours(tmp_path):
    """Une variable écrite dans la boucle est partagée entre ses tours : chaque accès passe par le verrou des
    variables partagées. Sans section autour de la lecture et de l'écriture, l'analyse prévient ; avec, rien ne
    se perd."""
    code, out = check(tmp_path / "sans", {"Main": cumul(False)})
    assert code == 0, out
    assert ("avertissement [Main / w1] : La variable « total » est écrite dans une boucle For aux tours parallèles : ses tours l'écrivent en "
            "même temps, dans un ordre qui change d'une exécution à l'autre.") in out, out
    assert "ou comptez avec un compteur atomique" in out

    d = make_project(str(tmp_path / "avec"), {"Main": cumul(True)})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["somme = 124750"]
    for _ in range(3):
        assert run_exe(d)[1] == "somme = 124750\n"
    cpp = generated(d)
    assert 'const flrt::Guard section_s1(flrt::Lock::Shared, "VI « Main », section exclusive s1");' in cpp, cpp
    assert "const int32_t total_r1 = flrt::shared_get(total);" in cpp and "flrt::shared_set(total, add_a1);" in cpp, cpp
    strict(d)


def test_globale_ecrite_par_un_sous_vi(tmp_path):
    """Un sous-VI appelé par chaque tour ajoute à une globale, sous une section exclusive : la globale est
    partagée, et rien ne se perd."""
    ajouter = ([section("s1", 40, 20, 300, 110, [rd("r1", "g1", 10, 30), rd("r2", "v1", 10, 70), node("a1", "num.add", 110, 40), wr("w1", "g1", 200, 40)],
                        [wire(1, ("r1", "out"), ("a1", "x")), wire(2, ("r2", "out"), ("a1", "y")), wire(3, ("a1", "out"), ("w1", "in"))])],
               [], [var("v1", "x", "i32", "in", 0)])
    loop = parallel(struct("f1", "for", 100, 20, 300, 140, frames=[([node("c1", "subvi", 100, 40, vi="Ajouter")], [wire(10, ("f1", "i"), ("c1", "v1"))])]), 4)
    main = ([sequence("q1", 10, 10, 640, 220, [([const("n1", "i32", 400, 10, 40), loop], [wire(1, ("n1", "out"), ("f1", "n"))]),
                                              ([rd("r9", "g1", 20, 40), wr("w9", "v2", 120, 40)], [wire(2, ("r9", "out"), ("w9", "in"))])])],
            [], [var("v2", "somme", scope="out")])
    d = make_project(str(tmp_path), {"Main": main, "Ajouter": ajouter}, globals=[{"id": "g1", "name": "total", "type": "i32", "default": 0}])
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["somme = 79800"]
    assert "flrt::shared_set(flg::total, add_a1);" in generated(d, "vi_Ajouter.cpp")
    strict(d)


def test_ce_que_l_analyse_refuse(tmp_path):
    # Pas de registre à décalage : un tour n'attend pas le précédent.
    loop = parallel(struct("n2", "for", 150, 40, 260, 140, tunnels=[("t1", "shift", 60)], frames=[([node("n4", "num.add", 150, 40)], [
        wire(11, ("n2", "t1"), ("n4", "x")), wire(12, ("n2", "i"), ("n4", "y")), wire(13, ("n4", "out"), ("n2", "t1"))])]))
    vi = ([const("n1", "i32", 5, 20, 60), const("n0", "i32", 0, 20, 100), loop, wr("n5", "v1", 460, 100)],
          [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n0", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("n5", "in"))], [var("v1", "somme", scope="out")])
    code, out = check(tmp_path / "registre", {"Main": vi})
    assert code == 1
    assert ("erreur [Main / n2] : Une boucle For aux tours parallèles n'a pas de registre à décalage : un tour n'attend pas la fin du "
            "précédent. Sortez une valeur par tour par un tunnel indexé") in out, out
    # La même boucle, ses tours l'un après l'autre : rien à redire.
    del loop["props"]
    code, out = check(tmp_path / "suivi", {"Main": vi})
    assert code == 0, out

    # Pas dans une section exclusive : elle attendrait ses tours en tenant son verrou.
    inside = parallel(struct("f1", "for", 30, 30, 200, 100, frames=[([show("p1", 60, 30)], [wire(10, ("f1", "i"), ("p1", "x"))])]))
    vi = ([const("n1", "i32", 3, 0, 0), section("s1", 100, 20, 300, 180, [inside], [wire(2, ("s1", "t1"), ("f1", "n"))], tunnels=[("t1", "in", 60)])],
          [wire(1, ("n1", "out"), ("s1", "t1"))])
    code, out = check(tmp_path / "section", {"Main": vi})
    assert code == 1
    assert "erreur [Main / f1] : Une boucle For aux tours parallèles ne se pose pas dans une section exclusive" in out, out

    # Un nœud d'arguments reste dans le fil d'exécution du VI.
    somme_vi = ([const("n1", "i32", 2, 0, 0), parallel(struct("f1", "for", 100, 20, 240, 120, frames=[(
        [node("n2", "argcount", 20, 30), show("n3", 120, 30)], [wire(1, ("n2", "out"), ("n3", "x"))])]))],
        [wire(2, ("n1", "out"), ("f1", "n"))], [dict(var("v1", "valeurs", "i32[]", "in", []), repeat=True)])
    code, out = check(tmp_path / "args", {"Main": ([node("n1", "subvi", 20, 20, vi="Somme", repeat=2)], []), "Somme": somme_vi})
    assert "erreur [Somme / n2] : Un nœud d'arguments ne s'emploie ni dans une tâche ni dans une boucle For aux tours parallèles" in out, out


def test_erreur_dans_un_tour(tmp_path):
    """Une erreur levée par un tour empêche d'en commencer d'autres, puis reprend son chemin : une gestion
    d'erreur autour de la boucle l'attrape."""
    def avec_erreur(attrapee):
        w_nodes, w_wires = wait("a", 20, 20, 80)
        loop = parallel(struct("f1", "for", 60, 30, 420, 170, tunnels=[("t1", "out", 60, "index")], frames=[(
            w_nodes + [const("k1", "i32", 3, 20, 30), node("e1", "cmp.eq", 110, 30), const("k2", "i32", 12, 110, 80), const("k3", "string", "voie en défaut", 110, 120),
                       node("e2", "err.raise_if", 260, 40)],
            w_wires + [wire(10, ("f1", "i"), ("e1", "x")), wire(11, ("k1", "out"), ("e1", "y")), wire(12, ("e1", "out"), ("e2", "si")),
                       wire(13, ("k2", "out"), ("e2", "code")), wire(14, ("k3", "out"), ("e2", "message")), wire(15, ("f1", "i"), ("f1", "t1"))])]), 2)
        body = frame([const("n1", "i32", 1000, 10, 60), loop, show("p1", 520, 80)], [wire(1, ("n1", "out"), ("f1", "n")), wire(2, ("f1", "t1"), ("p1", "x"))])
        if not attrapee:
            return (body[0], body[1])
        handler = frame([show("h1", 60, 40), show("h2", 60, 90)], [wire(3, ("t9", "code"), ("h1", "x")), wire(4, ("t9", "message"), ("h2", "x"))])
        return ([attempt("t9", 10, 10, 640, 260, body, handler)], [])

    d = make_project(str(tmp_path / "libre"), {"Main": avec_erreur(False)})
    assert cli("build", d)[0] == 0
    start = time.time()
    code, out, err = run_exe(d)
    assert code == 1 and out == "" and err == "Erreur 12 : voie en défaut (VI « Main », bloc e2)\n", (out, err)
    assert time.time() - start < 2   # mille tours de 20 ms sur deux fils dureraient dix secondes

    d = make_project(str(tmp_path / "attrapee"), {"Main": avec_erreur(True)})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["12", "voie en défaut"]
    strict(d)


# --- compteur atomique ------------------------------------------------------------------------------

def comptage(n=1000, workers=4):
    """Une boucle parallèle compte ses tours pairs avec un compteur atomique, et garde le plus grand i dans un autre."""
    loop = parallel(struct("f1", "for", 220, 20, 560, 260, tunnels=[("c1", "in", 50), ("c2", "in", 150), ("c3", "out", 50), ("c4", "out", 150)], frames=[([
        const("k2", "i32", 2, 20, 100), node("q1", "num.quotrem", 110, 80), const("k0", "i32", 0, 110, 130), node("z1", "cmp.eq", 210, 90),
        struct("i1", "case", 300, 30, 220, 110, tunnels=[("c1", "in", 40)], frames=[
            ([node("a1", "sync.counter_add", 40, 30)], [wire("x1", ("i1", "c1"), ("a1", "counter"))]), ([], [])]),
        node("mx", "sync.counter_max", 330, 170),
    ], [wire(20, ("f1", "i"), ("q1", "x")), wire(21, ("k2", "out"), ("q1", "y")), wire(22, ("q1", "r"), ("z1", "x")), wire(23, ("k0", "out"), ("z1", "y")),
        wire(24, ("z1", "out"), ("i1", "sel")), wire(25, ("f1", "c1"), ("i1", "c1")), wire(26, ("f1", "c2"), ("mx", "counter")), wire(27, ("f1", "i"), ("mx", "value")),
        wire(28, ("f1", "c1"), ("f1", "c3")), wire(29, ("f1", "c2"), ("f1", "c4"))])]), workers)
    return ([const("n1", "i32", n, 10, 60), node("o1", "sync.counter_obtain", 20, 110), node("o2", "sync.counter_obtain", 20, 190), loop,
             node("g1", "sync.counter_get", 820, 60), node("g2", "sync.counter_get", 820, 160), wr("w1", "v1", 1000, 60), wr("w2", "v2", 1000, 160)],
            [wire(1, ("n1", "out"), ("f1", "n")), wire(2, ("o1", "out"), ("f1", "c1")), wire(3, ("o2", "out"), ("f1", "c2")),
             wire(4, ("f1", "c3"), ("g1", "counter")), wire(5, ("f1", "c4"), ("g2", "counter")), wire(6, ("g1", "value"), ("w1", "in")), wire(7, ("g2", "value"), ("w2", "in"))],
            [var("v1", "pairs", scope="out"), var("v2", "plus grand", scope="out")])


def test_compteur_dans_une_boucle_parallele(tmp_path):
    d = make_project(str(tmp_path), {"Main": comptage()})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["pairs = 500", "plus grand = 999"]
    for _ in range(3):
        assert run_exe(d)[1] == "pairs = 500\nplus grand = 999\n"
    cpp = generated(d)
    assert 'counter_add_a1_value = flrt::counter_add(entree, 1, counter_add_a1_previous, "VI « Main », bloc a1");' in cpp.replace("counter_obtain_o1", "entree"), cpp
    assert "flrt::counter_keep(counter_obtain_o2, i_f1, true, " in cpp
    assert '#include "fl_sync.h"' in cpp
    strict(d)


def test_les_operations_du_compteur(tmp_path):
    """Un compteur dans un programme sans tâche : chaque opération, l'une après l'autre. Une attente que rien ne
    peut satisfaire dure son délai, ou lève une erreur si elle est sans fin."""
    chain = [("o", "sync.counter_obtain"), ("a", "sync.counter_add"), ("s", "sync.counter_set"), ("x", "sync.counter_swap_if"), ("y", "sync.counter_swap_if"),
             ("M", "sync.counter_max"), ("m", "sync.counter_min"), ("g", "sync.counter_get"), ("u", "sync.counter_wait_min"), ("d", "sync.counter_wait_max")]
    nodes = [node(nid, typ, 160 * k, 100) for k, (nid, typ) in enumerate(chain)]
    wires = [wire(f"c{k}", (chain[k][0], "out"), (chain[k + 1][0], "counter")) for k in range(len(chain) - 1)]
    consts = {("o", "initial"): 5, ("a", "step"): 3, ("s", "value"): 10, ("x", "expected"): 10, ("x", "desired"): 1, ("y", "expected"): 10, ("y", "desired"): 2,
              ("M", "value"): 7, ("m", "value"): 3, ("u", "threshold"): 3, ("u", "timeout"): 0, ("d", "threshold"): 2, ("d", "timeout"): 30}
    for k, ((nid, pin), value) in enumerate(consts.items()):
        nodes.append(const(f"k{k}", "i32", value, 160 * [c[0] for c in chain].index(nid), 20 + 30 * (k % 2)))
        wires.append(wire(f"k{k}", (f"k{k}", "out"), (nid, pin)))
    nodes.append(const("nom", "string", "pièces", 0, 200))
    wires.append(wire("nom", ("nom", "out"), ("o", "name")))
    outs = [("a", "value", "après l'ajout"), ("a", "previous", "avant l'ajout"), ("s", "previous", "avant l'écriture"), ("x", "swapped", "remplacé"),
            ("x", "found", "trouvé"), ("y", "swapped", "remplacé encore"), ("y", "found", "trouvé encore"), ("M", "highest", "plus grand"),
            ("m", "lowest", "plus petit"), ("g", "value", "valeur"), ("u", "timedout", "atteint trop tard"), ("d", "timedout", "retombé trop tard"),
            ("d", "value", "à la fin")]
    variables = []
    for k, (nid, pin, name) in enumerate(outs):
        nodes.append(wr(f"w{k}", f"v{k}", 160 * k, 300))
        wires.append(wire(f"o{k}", (nid, pin), (f"w{k}", "in")))
        variables.append(var(f"v{k}", name, scope="out"))
    d = make_project(str(tmp_path / "seul"), {"Main": (nodes, wires, variables)})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == [
        "après l'ajout = 8", "avant l'ajout = 5", "avant l'écriture = 8", "remplacé = true", "trouvé = 10", "remplacé encore = false",
        "trouvé encore = 1", "plus grand = 7", "plus petit = 3", "valeur = 3", "atteint trop tard = false", "retombé trop tard = true", "à la fin = 3"]
    assert "FLRT_TASKS" not in generated(d)
    strict(d)

    # Sans fin, et sans tâche pour le changer : une erreur qui dit pourquoi, plutôt qu'un programme bloqué.
    vi = ([node("o", "sync.counter_obtain", 0, 0), const("n", "string", "prêts", 0, 80), const("k", "i32", 4, 100, 80), node("u", "sync.counter_wait_min", 200, 0)],
          [wire(1, ("o", "out"), ("u", "counter")), wire(2, ("n", "out"), ("o", "name")), wire(3, ("k", "out"), ("u", "threshold"))])
    d = make_project(str(tmp_path / "bloque"), {"Main": vi})
    assert cli("build", d)[0] == 0
    code, out, err = run_exe(d)
    assert code == 1 and err == ("Erreur -8 : le compteur « prêts » vaut 0, et rien ne le fera atteindre 4 : le programme n'a pas de tâche, et "
                                 "l'attente ne finirait jamais (VI « Main », bloc u)\n"), err

    # Un compteur non créé.
    code, out = cli("run", make_project(str(tmp_path / "nul"), {"Main": ([node("g", "sync.counter_get", 0, 0), rd("r", "v1", -100, 0)], [wire(1, ("r", "out"), ("g", "counter"))],
                                                                        [var("v1", "c", "counter")])}))
    assert code == 1 and "Erreur -8 : compteur non créé : « Obtenir un compteur » le crée (VI « Main », bloc g)" in out, out


def test_attendre_le_compteur(tmp_path):
    """Trois tâches se disent prêtes, puis finies, par un compteur : le diagramme attend qu'il atteigne 3, puis
    qu'il retombe à 0."""
    def ouvriere(k, y):
        p = f"t{k}"
        a_nodes, a_wires = wait(p + "a", 30 + 10 * k, 20, 30)
        b_nodes, b_wires = wait(p + "b", 60, 20, 30)
        moins = const(p + "m", "i32", -1, 100, 100)
        seq = sequence(p + "q", 20, 20, 520, 160, [
            (a_nodes, a_wires),
            ([node(p + "1", "sync.counter_add", 20, 40)], [wire(p + "w1", (p + "q", "c"), (p + "1", "counter"))]),
            (b_nodes, b_wires),
            ([moins, node(p + "2", "sync.counter_add", 20, 40)], [wire(p + "w2", (p + "q", "c"), (p + "2", "counter")), wire(p + "w3", (p + "m", "out"), (p + "2", "step"))]),
        ], tunnels=[("c", "in", 60)])
        return task(p, 200, y, 580, 210, [seq], [wire(p + "w4", (p, "c"), (p + "q", "c"))], tunnels=[("c", "in", 60)])

    nodes = [node("o", "sync.counter_obtain", 20, 40), const("k3", "i32", 3, 820, 20), node("u", "sync.counter_wait_min", 900, 40), node("d", "sync.counter_wait_max", 1100, 40),
             wr("w1", "v1", 1100, 160), wr("w2", "v2", 1300, 160), wr("w3", "v3", 1300, 60)]
    wires = [wire(1, ("o", "out"), ("u", "counter")), wire(2, ("k3", "out"), ("u", "threshold")), wire(3, ("u", "out"), ("d", "counter")),
             wire(4, ("u", "value"), ("w1", "in")), wire(5, ("d", "value"), ("w2", "in")), wire(6, ("d", "timedout"), ("w3", "in"))]
    for k in range(3):
        nodes.append(ouvriere(k, 20 + 230 * k))
        wires.append(wire(10 + k, ("o", "out"), (f"t{k}", "c")))
    d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("v1", "atteint", scope="out"), var("v2", "retombé", scope="out"), var("v3", "trop tard", scope="out")])})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["trop tard = false", "atteint = 3", "retombé = 0"]
    strict(d)


# --- verrou lecteurs-écrivain -----------------------------------------------------------------------

def lecteurs_ecrivain(lecteurs=3, tours=300):
    """Un écrivain ajoute 1 à deux variables, ensemble, sous une section d'écriture ; des lecteurs vérifient,
    sous des sections de lecture, qu'elles sont toujours égales."""
    def ecrivain():
        sec = struct("es", "exclusive", 30, 30, 360, 150, frames=[([
            rd("e1", "va", 10, 30), node("e2", "num.inc", 100, 30), wr("e3", "va", 200, 30),
            rd("e4", "vb", 10, 90), node("e5", "num.inc", 100, 90), wr("e6", "vb", 200, 90),
        ], [wire("e7", ("e1", "out"), ("e2", "x")), wire("e8", ("e2", "out"), ("e3", "in")),
            wire("e9", ("e4", "out"), ("e5", "x")), wire("e10", ("e5", "out"), ("e6", "in"))])])
        loop = struct("ef", "for", 30, 30, 440, 220, tunnels=[("x1", "in", 30)], frames=[([sec], [wire("e11", ("ef", "x1"), ("es", "lock"))])])
        t = task("E", 30, 20, 520, 290, [const("en", "i32", tours, 5, 70), loop],
                 [wire("e12", ("en", "out"), ("ef", "n")), wire("e13", ("E", "x1"), ("ef", "x1"))], tunnels=[("x1", "in", 30)])
        t["props"] = {"name": "Écrivain"}
        return t

    def lecteur(k, y):
        p = f"l{k}"
        sec = struct(p + "s", "exclusive", 30, 30, 360, 150, tunnels=[("o1", "out", 60)], frames=[([
            rd(p + "1", "va", 10, 30), rd(p + "2", "vb", 10, 90), node(p + "3", "cmp.ne", 120, 50),
        ], [wire(p + "4", (p + "1", "out"), (p + "3", "x")), wire(p + "5", (p + "2", "out"), (p + "3", "y")),
            wire(p + "6", (p + "3", "out"), (p + "s", "o1"))])], access="read")
        loop = struct(p + "f", "for", 30, 30, 560, 220, tunnels=[("x1", "in", 30), ("r1", "shift", 120)], frames=[([
            sec, node(p + "7", "bool.or", 450, 100),
        ], [wire(p + "8", (p + "f", "x1"), (p + "s", "lock")), wire(p + "9", (p + "s", "o1"), (p + "7", "x")),
            wire(p + "10", (p + "f", "r1"), (p + "7", "y")), wire(p + "11", (p + "7", "out"), (p + "f", "r1"))])])
        t = task(f"L{k}", 600, y, 640, 290, [const(p + "n", "i32", tours, 5, 70), const(p + "z", "bool", False, 5, 130), loop],
                 [wire(p + "12", (p + "n", "out"), (p + "f", "n")), wire(p + "13", (f"L{k}", "x1"), (p + "f", "x1")),
                  wire(p + "14", (p + "z", "out"), (p + "f", "r1")), wire(p + "15", (p + "f", "r1"), (f"L{k}", "o1"))],
                 tunnels=[("x1", "in", 30), ("o1", "out", 120)])
        t["props"] = {"name": f"Lecteur {k + 1}"}
        return t

    nodes = [node("m1", "sync.rwlock_obtain", 10, 400), ecrivain()]
    wires = [wire(1, ("m1", "out"), ("E", "x1"))]
    for k in range(lecteurs):
        nodes.append(lecteur(k, 20 + 310 * k))
        wires.append(wire(10 + k, ("m1", "out"), (f"L{k}", "x1")))
    prev = ("L0", "o1")
    for k in range(1, lecteurs):
        nodes.append(node(f"o{k}", "bool.or", 1300, 100 + 60 * k))
        wires += [wire(30 + 2 * k, prev, (f"o{k}", "x")), wire(31 + 2 * k, (f"L{k}", "o1"), (f"o{k}", "y"))]
        prev = (f"o{k}", "out")
    nodes.append(wr("w1", "v1", 1420, 100))
    wires.append(wire(90, prev, ("w1", "in")))
    seq = sequence("S", 10, 10, 1560, 1000, [(nodes, wires), ([rd("r9", "va", 20, 40), wr("w2", "v2", 120, 40)], [wire(91, ("r9", "out"), ("w2", "in"))])])
    return ([seq], [], [var("va", "a", "i32", "local", 0), var("vb", "b", "i32", "local", 0),
                        var("v1", "incohérence", scope="out"), var("v2", "total", scope="out")])


def test_lecteurs_et_ecrivain(tmp_path):
    d = make_project(str(tmp_path), {"Main": lecteurs_ecrivain()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["total = 300", "incohérence = false"]
    for _ in range(3):
        assert run_exe(d)[1] == "total = 300\nincohérence = false\n"
    cpp = generated(d)
    # L'écrivain tient le verrou pour écrire, les lecteurs pour lire ; chaque tâche porte son nom.
    assert 'const flrt::Hold section_es(rwlock_obtain_m1, false, "VI « Main », section exclusive es");   // le verrou, tenu pour écrire, rendu à la fin de la section\n' in cpp, cpp
    assert 'const flrt::Hold section_l0s(rwlock_obtain_m1, true, "VI « Main », section exclusive l0s");   // le verrou, tenu pour lire, rendu à la fin de la section\n' in cpp, cpp
    assert 'flrt::Task tache_E("la tâche « Écrivain »", [&] {' in cpp and 'flrt::Task tache_L2("la tâche « Lecteur 3 »", [&] {' in cpp
    assert "const flrt::RwLock rwlock_obtain_m1 = flrt::rwlock_obtain(" in cpp
    strict(d)


def test_section_de_lecture_et_blocs(tmp_path):
    """Une écriture dans une section de lecture est signalée. Les blocs prennent et rendent le verrou à la
    main ; un lecteur qui demande l'écriture reçoit une erreur, au lieu de s'attendre lui-même."""
    def avec_section(acces):
        sec = struct("s1", "exclusive", 150, 20, 300, 110, frames=[([const("k1", "i32", 1, 10, 40), wr("w1", "v1", 120, 40)],
                                                                    [wire(10, ("k1", "out"), ("w1", "in"))])], **({"access": acces} if acces else {}))
        return ([node("m1", "sync.rwlock_obtain", 0, 30), sec, rd("r1", "v1", 500, 60), show("p1", 600, 60)],
                [wire(1, ("m1", "out"), ("s1", "lock")), wire(2, ("r1", "out"), ("p1", "x"))], [var("v1", "x", "i32", "local", 0)])
    code, out = check(tmp_path / "lecture", {"Main": avec_section("read")})
    assert code == 0, out
    assert ("avertissement [Main / w1] : « x » est écrite dans une section qui ne tient son verrou que pour lire : plusieurs tâches peuvent "
            "s'y trouver en même temps. Réglez la section « pour écrire » dans ses propriétés.") in out, out
    code, out = check(tmp_path / "ecriture", {"Main": avec_section(None)})
    assert code == 0 and "avertissement" not in out, out
    d = make_project(str(tmp_path / "run"), {"Main": avec_section(None)})
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["1"], out

    # Sur le cadenas d'une section : un verrou, un verrou lecteurs-écrivain ou un sémaphore, rien d'autre.
    bad = ([node("m1", "sync.counter_obtain", 0, 30), section("s1", 200, 20, 200, 100, [], [])], [wire(1, ("m1", "out"), ("s1", "lock"))])
    code, out = check(tmp_path / "compteur", {"Main": bad})
    assert code == 1
    assert ("Types incompatibles sur le verrou de la section exclusive : attendu un verrou, un verrou lecteurs-écrivain ou un sémaphore, "
            "reçu compteur.") in out, out

    # Les blocs : lire deux fois, rendre deux fois ; écrire ; puis un lecteur qui demande l'écriture.
    chain = [("o", "sync.rwlock_obtain"), ("r1", "sync.rwlock_read"), ("r2", "sync.rwlock_read"), ("u1", "sync.rwlock_unlock"), ("u2", "sync.rwlock_unlock"),
             ("w", "sync.rwlock_write"), ("u3", "sync.rwlock_unlock"), ("r3", "sync.rwlock_read"), ("w2", "sync.rwlock_write")]
    nodes = [node(nid, typ, 170 * k, 60) for k, (nid, typ) in enumerate(chain)]
    wires = [wire(f"c{k}", (chain[k][0], "out"), (chain[k + 1][0], "lock")) for k in range(len(chain) - 1)]
    nodes += [const("nom", "string", "réglages", 0, 160), show("p1", 400, 200), show("p2", 900, 200)]
    wires += [wire("n", ("nom", "out"), ("o", "name")), wire("p1", ("r2", "timedout"), ("p1", "x")), wire("p2", ("w", "timedout"), ("p2", "x"))]
    d = make_project(str(tmp_path / "blocs"), {"Main": (nodes, wires)})
    assert cli("build", d)[0] == 0
    code, out, err = run_exe(d)
    assert code == 1 and out == "false\nfalse\n", (out, err)
    assert err == ("Erreur -8 : le verrou lecteurs-écrivain « réglages » est déjà tenu pour lire par cette tâche : un lecteur ne devient pas "
                   "écrivain. Rendez la lecture avant de le demander pour écrire (VI « Main », bloc w2)\n"), err
    strict(d)


# --- format -----------------------------------------------------------------------------------------

def test_format_21(tmp_path):
    """Une boucle For aux tours parallèles, une section réglée « pour lire », une variable qui est un verrou
    lecteurs-écrivain ou un compteur font un VI au format 21 ; sans eux, le format reste celui d'avant. Le nom
    d'une tâche ne change pas le format : une version antérieure l'ignore."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    boucle = struct("n1", "for", 20, 20, 200, 100, frames=[([], [])])
    nommee = task("n2", 100, 0, 200, 100, [], [])
    nommee["props"] = {"name": "Acquisition"}
    cases = {
        "parallele": ({"nodes": [parallel(struct("n1", "for", 20, 20, 200, 100, frames=[([], [])]))], "wires": []}, 21),
        "suivie": ({"nodes": [boucle], "wires": []}, None),
        "lecture": ({"nodes": [struct("n1", "exclusive", 20, 20, 200, 100, frames=[([], [])], access="read")], "wires": []}, 21),
        "ecriture": ({"nodes": [struct("n1", "exclusive", 20, 20, 200, 100, frames=[([], [])])], "wires": []}, 20),
        "nom": ({"nodes": [nommee], "wires": []}, 19),
    }
    with Server(workspace=str(tmp_path)) as srv:
        for name, (diagram, wanted) in cases.items():
            data = {"format": 18, "description": "", "diagram": diagram}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            assert (saved["format"] < 19) if wanted is None else (saved["format"] == wanted), (name, saved["format"])
            if name == "parallele":
                assert saved["diagram"]["nodes"][0]["props"] == {"parallel": True}
            if name == "nom":
                assert saved["diagram"]["nodes"][0]["props"] == {"name": "Acquisition"}
        for typ, wanted in (("rwlock", 21), ("counter", 21), ("mutex", 20)):
            data = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}, "variables": [var("v1", "x", typ)]}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            assert saved["format"] == wanted and saved["variables"][0]["type"] == typ, (typ, saved)
    # Un fichier d'une version à venir n'est pas lu.
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- ThreadSanitizer --------------------------------------------------------------------------------

def test_sans_course_de_donnees(tmp_path):
    """Les programmes de cette suite, compilés avec ThreadSanitizer : aucun rapport."""
    projects = {
        "carres": {"Main": carres(workers=4, ms=1, n=200)},
        "cumul": {"Main": cumul(True, 300)},
        "comptage": {"Main": comptage(400)},
        "lecteurs": {"Main": lecteurs_ecrivain(2, 100)},
    }
    for name, vis in projects.items():
        d = make_project(str(tmp_path / name), vis)
        code, out = cli("build", d)
        assert code == 0, out
        gen = os.path.join(d, "build", "gen")
        exe = os.path.join(d, "build", "tsan")
        sources = sorted(os.path.join(gen, f) for f in os.listdir(gen) if f.endswith(".cpp"))
        r = subprocess.run(["g++", "-std=c++17", "-O1", "-g", "-fsanitize=thread", "-pthread", "-I", gen, "-o", exe, *sources],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (name, r.stderr[:3000])
