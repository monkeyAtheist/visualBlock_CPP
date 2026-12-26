"""Synchronisation (0.33) : files d'attente, notificateurs, verrous, sémaphores, barrières et jetons d'arrêt,
des références que leurs copies partagent ; la section exclusive, une structure dont le contenu s'exécute
sous un verrou. Chaque objet peut porter un nom : « Obtenir » retrouve alors celui de ce nom, n'importe où
dans le programme.

    python3 -m pytest tests/test_synchro.py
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
from test_variables import const, rd, show, var, wr

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(os.path.dirname(HERE), "resources")


def task(nid, x, y, w, h, nodes, wires, tunnels=()):
    """Tâche : un seul cadre."""
    return struct(nid, "task", x, y, w, h, tunnels=tunnels, frames=[(list(nodes), list(wires))])


def section(nid, x, y, w, h, nodes, wires, tunnels=()):
    """Section exclusive : un seul cadre."""
    return struct(nid, "exclusive", x, y, w, h, tunnels=tunnels, frames=[(list(nodes), list(wires))])


def sequence(nid, x, y, w, h, frames, tunnels=()):
    """Séquence : ses cadres, dans l'ordre."""
    return struct(nid, "sequence", x, y, w, h, tunnels=tunnels, frames=[(list(f[0]), list(f[1])) for f in frames])


def wait(nid, ms, x, y):
    """Attendre ms millisecondes : une constante n<nid>c et le bloc n<nid>."""
    return [const(nid + "c", "i32", ms, x, y), node(nid, "time.wait", x + 80, y)], [wire(nid + "w", (nid + "c", "out"), (nid, "ms"))]


# --- file d'attente : un producteur, un consommateur -------------------------------------------------

def producteur_consommateur(n=10, taille=4):
    """Une tâche dépose 0, 1, … n - 1 dans une file de flottants, puis la ferme ; une autre les retire et
    les additionne, jusqu'à ce que la file soit fermée et vide. La file traverse la boucle For par un
    registre : avec zéro tour, elle en ressortirait encore."""
    boucle_p = struct("p2", "for", 40, 30, 300, 140, tunnels=[("t1", "shift", 40)], frames=[([
        node("p3", "sync.queue_put", 120, 40),
    ], [
        wire("p10", ("p2", "t1"), ("p3", "queue")), wire("p11", ("p2", "i"), ("p3", "value")), wire("p18", ("p3", "out"), ("p2", "t1")),
    ])])
    prod = task("p1", 200, 20, 460, 220, [const("p4", "i32", n, 10, 120), boucle_p, node("p5", "sync.queue_close", 380, 60)], [
        wire("p12", ("p1", "t1"), ("p2", "t1")), wire("p13", ("p4", "out"), ("p2", "n")), wire("p14", ("p2", "t1"), ("p5", "queue")),
    ], tunnels=[("t1", "in", 40)])
    boucle_c = struct("c2", "while", 40, 30, 320, 160, tunnels=[("t1", "in", 40), ("t2", "shift", 80)], frames=[([
        node("c3", "sync.queue_take", 100, 40), node("c4", "num.add", 220, 80),
    ], [
        wire("c10", ("c2", "t1"), ("c3", "queue")), wire("c11", ("c3", "value"), ("c4", "x")), wire("c12", ("c2", "t2"), ("c4", "y")),
        wire("c13", ("c4", "out"), ("c2", "t2")), wire("c14", ("c3", "closed"), ("c2", "stop")),
    ])])
    cons = task("c1", 200, 280, 460, 240, [const("c5", "f64", 0, 10, 100), boucle_c], [
        wire("c15", ("c1", "t1"), ("c2", "t1")), wire("c16", ("c5", "out"), ("c2", "t2")), wire("c17", ("c2", "t2"), ("c1", "t2")),
    ], tunnels=[("t1", "in", 40), ("t2", "out", 80)])
    return ([const("m1", "f64", 0, 10, 20), const("m2", "i32", taille, 10, 60), node("m3", "sync.queue_obtain", 80, 20),
             prod, cons, wr("m4", "v1", 700, 300)],
            [wire(1, ("m1", "out"), ("m3", "element")), wire(2, ("m2", "out"), ("m3", "max")),
             wire(3, ("m3", "out"), ("p1", "t1")), wire(4, ("m3", "out"), ("c1", "t1")), wire(5, ("c1", "t2"), ("m4", "in"))],
            [var("v1", "somme", scope="out")])


def test_producteur_et_consommateur(tmp_path):
    d = make_project(str(tmp_path), {"Main": producteur_consommateur()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["somme = 45"]
    # Une file de taille 1 : le producteur attend à chaque dépôt que le consommateur ait retiré.
    d1 = make_project(str(tmp_path / "un"), {"Main": producteur_consommateur(500, 1)})
    code, out = cli("run", d1)
    assert code == 0 and program_output(out) == ["somme = 124750"], out

    cpp = generated(d)
    # La file se crée une fois ; elle se passe par référence à ce qui s'en sert, et se copie à peu de frais.
    assert ('    const flrt::Queue<double> queue_obtain_m3 = flrt::queue_obtain<double>(4, std::string(""), "VI « Main », bloc m3");\n'
            in cpp)
    assert '#include "fl_sync.h"\n' in cpp
    assert "flrt::queue_put(reg_p2_t1, static_cast<double>(i_p2), (-1), false, \"VI « Main », bloc p3\");" in cpp
    assert "flrt::queue_take(queue_obtain_m3, queue_take_c3_value, (-1), true, queue_take_c3_closed," in cpp
    # Aucun jeton d'arrêt dans le projet : les boucles ne s'en soucient pas.
    assert "stop_requested" not in cpp
    assert "fl_sync.h" in os.listdir(os.path.join(d, "build", "gen"))
    strict(d)


def file_en_sequence():
    """Sans tâche : 1 et 2 déposés, 0 déposé en tête ; l'état, la tête, puis tout ce qu'elle contient."""
    nodes = [
        const("n1", "f64", 0, 10, 20), node("n2", "sync.queue_obtain", 80, 20),
        const("n3", "f64", 1, 160, 80), node("n4", "sync.queue_put", 220, 20),
        const("n5", "f64", 2, 300, 80), node("n6", "sync.queue_put", 360, 20),
        const("n7", "f64", 0, 440, 80), node("n8", "sync.queue_put_front", 500, 20),
        node("n9", "sync.queue_status", 600, 20), node("n10", "sync.queue_peek", 700, 20),
        node("n11", "sync.queue_flush", 800, 20), node("n12", "sync.queue_status", 900, 20),
        wr("n13", "v1", 700, 200), wr("n14", "v2", 800, 200), wr("n15", "v3", 900, 200), wr("n16", "v4", 1000, 200),
        node("n17", "sync.queue_take", 1000, 20), const("n18", "i32", 0, 940, 80), wr("n19", "v5", 1100, 200),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "element")),
        wire(2, ("n2", "out"), ("n4", "queue")), wire(3, ("n3", "out"), ("n4", "value")),
        wire(4, ("n4", "out"), ("n6", "queue")), wire(5, ("n5", "out"), ("n6", "value")),
        wire(6, ("n6", "out"), ("n8", "queue")), wire(7, ("n7", "out"), ("n8", "value")),
        wire(8, ("n8", "out"), ("n9", "queue")), wire(9, ("n9", "out"), ("n10", "queue")),
        wire(10, ("n10", "out"), ("n11", "queue")), wire(11, ("n11", "out"), ("n12", "queue")),
        wire(12, ("n9", "count"), ("n13", "in")), wire(13, ("n10", "value"), ("n14", "in")),
        wire(14, ("n11", "items"), ("n15", "in")), wire(15, ("n12", "count"), ("n16", "in")),
        wire(16, ("n12", "out"), ("n17", "queue")), wire(17, ("n18", "out"), ("n17", "timeout")), wire(18, ("n17", "timedout"), ("n19", "in")),
    ]
    return (nodes, wires, [var("v1", "avant", scope="out"), var("v2", "tête", scope="out"), var("v3", "contenu", scope="out"),
                           var("v4", "après", scope="out"), var("v5", "rien", scope="out")])


def test_file_sans_tache(tmp_path):
    """Une file sert aussi dans un programme sans tâche : sans attente, ou avec un délai."""
    d = make_project(str(tmp_path), {"Main": file_en_sequence()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["avant = 3", "tête = 0", "contenu = [0, 1, 2]", "après = 0", "rien = true"]
    cpp = generated(d)
    assert "FLRT_TASKS" not in cpp and "-pthread" not in out
    strict(d)

    # Attendre sans fin, sans tâche pour déposer : personne ne viendra. Une erreur plutôt qu'un blocage.
    nodes = [const("n1", "string", "", 10, 20), node("n2", "sync.queue_obtain", 80, 20), node("n3", "sync.queue_take", 200, 20), show("n4", 320, 20)]
    wires = [wire(1, ("n1", "out"), ("n2", "element")), wire(2, ("n2", "out"), ("n3", "queue")), wire(3, ("n3", "value"), ("n4", "x"))]
    d2 = make_project(str(tmp_path / "vain"), {"Main": (nodes, wires)})
    code, out = cli("run", d2)
    assert code != 0
    assert ("Erreur -8 : la file d'attente est vide : le programme n'a pas de tâche, et l'attente ne finirait jamais "
            "(VI « Main », bloc n3)") in out, out


# --- jetons d'arrêt ---------------------------------------------------------------------------------

def compteur_sans_fin(nid, x, y, sous_vi=False):
    """Une boucle While qui ne s'arrête jamais d'elle-même : elle compte ses tours, une milliseconde chacun.
    Rend le nombre de tours par le tunnel t2 de la tâche n<nid>, ou par la sortie du sous-VI."""
    wait_nodes, wait_wires = wait(nid + "w", 1, 120, 90)
    loop = struct(nid + "l", "while", 40, 30, 320, 160, tunnels=[("t1", "shift", 40)], frames=[([
        node(nid + "i", "num.inc", 120, 40), const(nid + "f", "bool", False, 240, 120), *wait_nodes,
    ], [
        wire(nid + "1", (nid + "l", "t1"), (nid + "i", "x")), wire(nid + "2", (nid + "i", "out"), (nid + "l", "t1")),
        wire(nid + "3", (nid + "f", "out"), (nid + "l", "stop")), *wait_wires,
    ])])
    return loop, const(nid + "z", "i32", 0, 10, 40), wire(nid + "4", (nid + "z", "out"), (nid + "l", "t1"))


def arret_demande(sous_vi=False):
    """Une tâche, à laquelle est câblé un jeton d'arrêt, tourne sans fin ; le VI attend 60 ms, puis demande
    l'arrêt. Avec sous_vi, la boucle est dans un sous-VI que la tâche appelle : elle s'arrête aussi."""
    vis = {}
    if sous_vi:
        loop, zero, init = compteur_sans_fin("b", 0, 0)
        vis["Boucle"] = ([zero, loop, wr("b9", "v1", 420, 40)], [init, wire("b5", ("bl", "t1"), ("b9", "in"))], [var("v1", "tours", scope="out")])
        inside = [node("t3", "subvi", 40, 40, vi="Boucle")]
        inner_wires = [wire("t4", ("t3", "v1"), ("t1", "t2"))]
    else:
        loop, zero, init = compteur_sans_fin("t", 0, 0)
        inside = [zero, loop]
        inner_wires = [init, wire("t4", ("tl", "t1"), ("t1", "t2"))]
    tache = task("t1", 200, 20, 460, 240, inside, inner_wires, tunnels=[("t2", "out", 60)])
    wait_nodes, wait_wires = wait("s2", 60, 20, 40)
    seq = sequence("s1", 200, 300, 400, 160, [
        (wait_nodes, wait_wires),
        ([node("s3", "sync.stop_request", 40, 40)], [wire("s4", ("s1", "x1"), ("s3", "token"))]),
    ], tunnels=[("x1", "in", 40)])
    vis["Main"] = ([node("m1", "sync.stop_obtain", 20, 20), tache, seq, wr("m2", "v1", 720, 60)], [
        wire(1, ("m1", "out"), ("t1", "token")), wire(2, ("m1", "out"), ("s1", "x1")), wire(3, ("t1", "t2"), ("m2", "in")),
    ], [var("v1", "tours", scope="out")])
    return vis


def test_le_jeton_arrete_la_tache(tmp_path):
    for sous_vi in (False, True):
        d = make_project(str(tmp_path / ("sous_vi" if sous_vi else "direct")), arret_demande(sous_vi))
        code, out = cli("run", d)
        assert code == 0, out
        lines = program_output(out)
        assert len(lines) == 1 and lines[0].startswith("tours = ") and int(lines[0].split(" = ")[1]) >= 1, lines
        cpp = generated(d, "vi_Boucle.cpp" if sous_vi else "vi_Main.cpp")
        # La boucle sans fin s'arrête quand le jeton de la tâche qui l'exécute l'en prie.
        assert "if (false || flrt::stop_requested()) break;" not in cpp
        assert "if (flrt::stop_requested()) break;" in cpp, cpp
        main = generated(d)
        assert 'flrt::Task tache_t1("la tâche t1 du VI « Main »", stop_obtain_m1, [&] {' in main
        assert "flrt::stop_token_request(" in main
        strict(d)
        # Le programme se termine à coup sûr, et vite.
        start = time.monotonic()
        rc, _out, _err = run_exe(d)
        assert rc == 0 and time.monotonic() - start < 5


def test_boucle_cadencee_arretee(tmp_path):
    """Une boucle cadencée sans fin, dans une tâche à jeton : l'arrêt la fait sortir, même au milieu d'une
    longue période. Une boucle For y lit « Arrêt demandé ? » pour ne plus rien faire ensuite."""
    timed = struct("t2", "timed", 20, 30, 300, 150, tunnels=[("x1", "shift", 40)], frames=[([
        node("t3", "num.inc", 80, 30), const("t4", "f64", 5000, 120, 80),
    ], [wire("t5", ("t2", "x1"), ("t3", "x")), wire("t6", ("t3", "out"), ("t2", "x1")), wire("t7", ("t4", "out"), ("t2", "period"))])])
    attente_nodes, attente_wires = wait("f8", 1, 20, 20)
    choix = struct("f7", "case", 80, 20, 200, 80, frames=[([], []), (attente_nodes, attente_wires)])   # Vrai : rien ; Faux : 1 ms
    boucle = struct("f2", "for", 20, 200, 320, 130, frames=[([node("f3", "sync.stop_requested", 0, 30), choix],
                                                             [wire("f9", ("f3", "out"), ("f7", "sel"))])])
    tache = task("t1", 200, 20, 420, 380, [const("t8", "i32", 0, 0, 40), timed, const("f1", "i32", 1000000, 0, 220), boucle], [
        wire("t9", ("t8", "out"), ("t2", "x1")), wire("t10", ("t2", "x1"), ("t1", "x2")), wire("f6", ("f1", "out"), ("f2", "n")),
    ], tunnels=[("x2", "out", 60)])
    wait_nodes, wait_wires = wait("s2", 80, 20, 40)
    seq = sequence("s1", 200, 420, 400, 160, [
        (wait_nodes, wait_wires),
        ([node("s3", "sync.stop_request", 40, 40)], [wire("s4", ("s1", "x1"), ("s3", "token"))]),
    ], tunnels=[("x1", "in", 40)])
    main = ([node("m1", "sync.stop_obtain", 20, 20), tache, seq, wr("m2", "v1", 720, 60)], [
        wire(1, ("m1", "out"), ("t1", "token")), wire(2, ("m1", "out"), ("s1", "x1")), wire(3, ("t1", "x2"), ("m2", "in")),
    ], [var("v1", "tours", scope="out")])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("build", d)
    assert code == 0, out
    start = time.monotonic()
    rc, stdout, stderr = run_exe(d)
    assert rc == 0, stderr
    assert stdout == "tours = 1\n", stdout   # le premier tour part tout de suite ; le second attendrait 5 s
    assert time.monotonic() - start < 4
    cpp = generated(d)
    assert "cadence_t2.wait(5000.0);\n            if (flrt::stop_requested()) break;\n" in cpp, cpp
    strict(d)


def test_attentes_interrompues(tmp_path):
    """Une tâche qu'on prie de s'arrêter n'attend plus : ni « Attendre », ni une file vide sans délai."""
    wait_nodes, wait_wires = wait("t2", 60000, 20, 40)
    tache = task("t1", 200, 20, 420, 200, [
        *wait_nodes, const("t4", "string", "", 20, 120), node("t5", "sync.queue_take", 200, 120),
    ], [*wait_wires, wire("t6", ("t1", "x1"), ("t5", "queue")), wire("t7", ("t5", "timedout"), ("t1", "x2"))],
        tunnels=[("x1", "in", 120), ("x2", "out", 120)])
    wait2_nodes, wait2_wires = wait("s2", 50, 20, 40)
    seq = sequence("s1", 200, 300, 400, 160, [
        (wait2_nodes, wait2_wires),
        ([node("s3", "sync.stop_request", 40, 40)], [wire("s4", ("s1", "x1"), ("s3", "token"))]),
    ], tunnels=[("x1", "in", 40)])
    main = ([node("m1", "sync.stop_obtain", 20, 20), const("m3", "string", "", 20, 100), node("m4", "sync.queue_obtain", 80, 100),
             tache, seq, wr("m2", "v1", 720, 60)], [
        wire(1, ("m1", "out"), ("t1", "token")), wire(2, ("m1", "out"), ("s1", "x1")), wire(3, ("t1", "x2"), ("m2", "in")),
        wire(4, ("m3", "out"), ("m4", "element")), wire(5, ("m4", "out"), ("t1", "x1")),
    ], [var("v1", "rien", scope="out")])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("build", d)
    assert code == 0, out
    start = time.monotonic()
    rc, stdout, stderr = run_exe(d)
    assert rc == 0, stderr
    assert stdout == "rien = true\n"
    assert time.monotonic() - start < 5


def test_jeton_nomme_et_tache_imbriquee(tmp_path):
    """Un jeton nommé se retrouve par son nom ; une tâche lancée par une tâche prend son jeton, et
    « Arrêt demandé ? » le lit. Hors de toute tâche, il est toujours faux."""
    inner_loop = struct("u2", "while", 20, 20, 260, 120, frames=[([
        node("u3", "sync.stop_requested", 40, 40), *wait("u4", 1, 40, 80)[0],
    ], [wire("u5", ("u3", "out"), ("u2", "stop")), *wait("u4", 1, 40, 80)[1]])])
    fille = task("u1", 20, 20, 320, 180, [inner_loop], [])
    mere = task("t1", 200, 20, 400, 260, [fille], [])
    wait_nodes, wait_wires = wait("s2", 40, 20, 40)
    seq = sequence("s1", 200, 320, 400, 160, [
        (wait_nodes, wait_wires),
        ([const("s5", "string", "fin", 10, 40), node("s6", "sync.stop_obtain", 60, 40), node("s3", "sync.stop_request", 160, 40)],
         [wire("s7", ("s5", "out"), ("s6", "name")), wire("s4", ("s6", "out"), ("s3", "token"))]),
    ])
    main = ([const("m0", "string", "fin", 10, 20), node("m1", "sync.stop_obtain", 60, 20), mere, seq,
             node("m3", "sync.stop_requested", 20, 500), wr("m4", "v1", 120, 500)], [
        wire(0, ("m0", "out"), ("m1", "name")), wire(1, ("m1", "out"), ("t1", "token")), wire(2, ("m3", "out"), ("m4", "in")),
    ], [var("v1", "ici", scope="out")])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["ici = false"]


# --- section exclusive ------------------------------------------------------------------------------

def incrementeur(nid, y, n=2000, verrou=None):
    """Une tâche qui ajoute 1 à « compteur » n fois, dans une section exclusive : celle des variables
    partagées, ou celle du verrou (ou du sémaphore) qui arrive par le tunnel x1."""
    inner_nodes = [rd(nid + "r", "v1", 10, 30), node(nid + "i", "num.inc", 100, 30), wr(nid + "w", "v1", 200, 30)]
    inner_wires = [wire(nid + "1", (nid + "r", "out"), (nid + "i", "x")), wire(nid + "2", (nid + "i", "out"), (nid + "w", "in"))]
    sec = section(nid + "s", 30, 30, 300, 120, inner_nodes, inner_wires)
    loop_wires = []
    loop_tunnels = []
    if verrou:
        loop_tunnels = [("x1", "in", 30)]
        loop_wires = [wire(nid + "3", (nid + "f", "x1"), (nid + "s", "lock"))]
    loop = struct(nid + "f", "for", 30, 30, 380, 180, tunnels=loop_tunnels, frames=[([sec], loop_wires)])
    task_wires = [wire(nid + "4", (nid + "n", "out"), (nid + "f", "n"))]
    task_tunnels = []
    if verrou:
        task_tunnels = [("x1", "in", 30)]
        task_wires.append(wire(nid + "5", (nid, "x1"), (nid + "f", "x1")))
    return task(nid, 30, y, 460, 240, [const(nid + "n", "i32", n, 5, 60), loop], task_wires, tunnels=task_tunnels)


def compteur_exclusif(verrou=None, n=2000):
    """Deux tâches incrémentent le même compteur ; une fois les deux finies, le VI rend le total."""
    a, b = incrementeur("a", 20, n, verrou), incrementeur("b", 280, n, verrou)
    nodes = [a, b]
    wires = []
    if verrou == "mutex":
        nodes.append(node("m1", "sync.mutex_obtain", 0, 0))
        wires += [wire(1, ("m1", "out"), ("a", "x1")), wire(2, ("m1", "out"), ("b", "x1"))]
    seq = sequence("s1", 10, 10, 600, 600, [(nodes, wires), ([rd("s2", "v1", 20, 40), wr("s3", "v2", 120, 40)], [wire("s4", ("s2", "out"), ("s3", "in"))])])
    return ([seq], [], [var("v1", "compteur", "i32", "local", 0), var("v2", "total", scope="out")])


def test_section_exclusive_sans_mise_a_jour_perdue(tmp_path):
    d = make_project(str(tmp_path), {"Main": compteur_exclusif()})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out   # la section garde la lecture et l'écriture ensemble
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["total = 4000"]
    for _ in range(3):
        assert run_exe(d)[1] == "total = 4000\n"
    cpp = generated(d)
    assert ("// Section exclusive [as]\n"
            "                {\n"
            '                    const flrt::Guard section_as(flrt::Lock::Shared, "VI « Main », section exclusive as");'
            "   // les variables partagées attendent la fin de la section\n"
            "\n"
            "                    // Lecture de « compteur », partagée entre des tâches [ar]\n"
            "                    const int32_t compteur_ar = flrt::shared_get(compteur);\n") in cpp, cpp
    assert "fl_sync.h" not in cpp   # le verrou commun est celui du runtime
    strict(d)

    # Sans la section, l'analyse prévient : une mise à jour peut se perdre.
    sans = compteur_exclusif()
    for t in sans[0][0]["frames"][0]["nodes"]:
        loop = t["frames"][0]["nodes"][1]
        sec = loop["frames"][0]["nodes"][0]
        loop["frames"][0]["nodes"] = sec["frames"][0]["nodes"]
        loop["frames"][0]["wires"] = sec["frames"][0]["wires"]
    code, out = check(tmp_path / "sans", {"Main": sans})
    assert code == 0 and "une écriture peut se glisser entre une lecture et l'écriture qui la suit" in out, out
    assert "Une section exclusive autour de la lecture et de l'écriture les garde ensemble." in out


def test_section_sous_un_verrou(tmp_path):
    """Un verrou câblé sur les deux sections : elles s'excluent l'une l'autre, et seulement elles. L'analyse
    ne peut pas savoir que c'est le même verrou : elle prévient encore."""
    d = make_project(str(tmp_path), {"Main": compteur_exclusif("mutex")})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["total = 4000"]
    cpp = generated(d)
    assert 'const flrt::Hold section_as(entree_a_x1, "VI « Main », section exclusive as");   // le verrou, rendu à la fin de la section\n' in cpp \
        or "const flrt::Hold section_as(" in cpp, cpp
    assert "flrt::mutex_obtain(" in cpp
    strict(d)


def test_semaphore_limite_les_taches(tmp_path):
    """Trois tâches tiennent 300 ms chacune une place d'un sémaphore à deux places : deux vagues."""
    def tenant(nid, y):
        wait_nodes, wait_wires = wait(nid + "w", 300, 20, 40)
        sec = section(nid + "s", 20, 30, 260, 120, wait_nodes, wait_wires)
        return task(nid, 30, y, 340, 200, [sec], [wire(nid + "1", (nid, "x1"), (nid + "s", "lock"))], tunnels=[("x1", "in", 30)])
    nodes = [const("m1", "i32", 2, 0, 0), node("m2", "sync.semaphore_obtain", 60, 0), tenant("a", 20), tenant("b", 240), tenant("c", 460)]
    wires = [wire(1, ("m1", "out"), ("m2", "places"))] + [wire(k + 2, ("m2", "out"), (t, "x1")) for k, t in enumerate("abc")]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out   # attendre sous un sémaphore câblé ne gêne personne d'autre
    code, out = cli("build", d)
    assert code == 0, out
    cpp = generated(d)
    assert "// une place du sémaphore, rendue à la fin de la section" in cpp
    durations = []
    for _ in range(2):
        start = time.monotonic()
        assert run_exe(d)[0] == 0
        durations.append(time.monotonic() - start)
    assert 0.59 < min(durations) < 0.88, durations


def semaphore_compte():
    """Sans tâche : deux places prises, la troisième refusée sans attendre ; une rendue."""
    nodes = [
        const("n1", "i32", 2, 0, 0), node("n2", "sync.semaphore_obtain", 60, 0),
        node("n3", "sync.semaphore_acquire", 160, 0), node("n4", "sync.semaphore_acquire", 260, 0),
        const("n5", "i32", 0, 300, 80), node("n6", "sync.semaphore_acquire", 360, 0),
        node("n7", "sync.semaphore_free", 460, 0), node("n8", "sync.semaphore_release", 560, 0), node("n9", "sync.semaphore_free", 660, 0),
        wr("n10", "v1", 400, 200), wr("n11", "v2", 500, 200), wr("n12", "v3", 700, 200),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "places")), wire(2, ("n2", "out"), ("n3", "semaphore")), wire(3, ("n3", "out"), ("n4", "semaphore")),
        wire(4, ("n4", "out"), ("n6", "semaphore")), wire(5, ("n5", "out"), ("n6", "timeout")), wire(6, ("n6", "out"), ("n7", "semaphore")),
        wire(7, ("n7", "out"), ("n8", "semaphore")), wire(8, ("n8", "out"), ("n9", "semaphore")),
        wire(9, ("n6", "timedout"), ("n10", "in")), wire(10, ("n7", "free"), ("n11", "in")), wire(11, ("n9", "free"), ("n12", "in")),
    ]
    return (nodes, wires, [var("v1", "refusé", scope="out"), var("v2", "libres", scope="out"), var("v3", "puis", scope="out")])


def test_semaphore_sans_tache(tmp_path):
    d = make_project(str(tmp_path), {"Main": semaphore_compte()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["refusé = true", "libres = 0", "puis = 1"]
    strict(d)


# --- barrière, notificateur ------------------------------------------------------------------------

def test_barriere(tmp_path):
    """Trois tâches se retrouvent à une barrière de trois : une seule est la dernière arrivée."""
    def arrivant(nid, y, ms):
        wait_nodes, wait_wires = wait(nid + "w", ms, 20, 80)
        return task(nid, 30, y, 360, 180, [*wait_nodes, node(nid + "b", "sync.barrier_wait", 200, 40)], [
            *wait_wires, wire(nid + "1", (nid, "x1"), (nid + "b", "barrier")), wire(nid + "2", (nid + "b", "last"), (nid, "x2")),
        ], tunnels=[("x1", "in", 40), ("x2", "out", 40)])
    nodes = [const("m1", "i32", 3, 0, 0), node("m2", "sync.barrier_obtain", 60, 0),
             arrivant("a", 20, 0), arrivant("b", 220, 30), arrivant("c", 420, 60),
             wr("m3", "v1", 500, 40), wr("m4", "v2", 500, 240), wr("m5", "v3", 500, 440)]
    wires = [wire(1, ("m1", "out"), ("m2", "parties"))] + [wire(k + 2, ("m2", "out"), (t, "x1")) for k, t in enumerate("abc")]
    wires += [wire(10, ("a", "x2"), ("m3", "in")), wire(11, ("b", "x2"), ("m4", "in")), wire(12, ("c", "x2"), ("m5", "in"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("v1", "a", scope="out"), var("v2", "b", scope="out"), var("v3", "c", scope="out")])})
    code, out = cli("run", d)
    assert code == 0, out
    # c arrive le dernier : il fait repartir les deux autres.
    assert program_output(out) == ["a = false", "b = false", "c = true"]
    strict(d)


def test_notificateur(tmp_path):
    """Deux tâches attendent une notification ; le VI l'envoie une fois : toutes deux la reçoivent. La
    dernière se relit ensuite, sans attendre."""
    def attente(nid, y):
        return task(nid, 30, y, 360, 180, [const(nid + "t", "i32", 5000, 20, 80), node(nid + "n", "sync.notifier_wait", 200, 40)], [
            wire(nid + "1", (nid, "x1"), (nid + "n", "notifier")), wire(nid + "2", (nid + "t", "out"), (nid + "n", "timeout")),
            wire(nid + "3", (nid + "n", "value"), (nid, "x2")),
        ], tunnels=[("x1", "in", 40), ("x2", "out", 40)])
    wait_nodes, wait_wires = wait("s2", 50, 20, 40)
    seq = sequence("s1", 300, 600, 500, 200, [
        (wait_nodes, wait_wires),
        ([const("s3", "string", "go", 20, 80), node("s4", "sync.notifier_send", 100, 40), node("s5", "sync.notifier_latest", 220, 40)],
         [wire("s6", ("s1", "x1"), ("s4", "notifier")), wire("s7", ("s3", "out"), ("s4", "value")), wire("s8", ("s4", "out"), ("s5", "notifier")),
          wire("s9", ("s5", "value"), ("s1", "x2")), wire("s10", ("s5", "sent"), ("s1", "x3"))]),
    ], tunnels=[("x1", "in", 40), ("x2", "out", 40), ("x3", "out", 80)])
    nodes = [const("m1", "string", "", 0, 0), node("m2", "sync.notifier_obtain", 60, 0), attente("a", 20), attente("b", 220), seq,
             wr("m3", "v1", 500, 40), wr("m4", "v2", 500, 240), wr("m5", "v3", 900, 640), wr("m6", "v4", 900, 700)]
    wires = [wire(1, ("m1", "out"), ("m2", "element")), wire(2, ("m2", "out"), ("a", "x1")), wire(3, ("m2", "out"), ("b", "x1")),
             wire(4, ("m2", "out"), ("s1", "x1")), wire(5, ("a", "x2"), ("m3", "in")), wire(6, ("b", "x2"), ("m4", "in")),
             wire(7, ("s1", "x2"), ("m5", "in")), wire(8, ("s1", "x3"), ("m6", "in"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("v1", "a", scope="out"), var("v2", "b", scope="out"),
                                                             var("v3", "dernière", scope="out"), var("v4", "envoyée", scope="out")])})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ['a = go', 'b = go', 'dernière = go', 'envoyée = true']
    strict(d)


# --- objets nommés, verrous, erreurs ----------------------------------------------------------------

def test_objets_nommes(tmp_path):
    """Deux « Obtenir » du même nom rendent la même file ; un troisième, d'un autre type, échoue."""
    nodes = [
        const("n1", "f64", 0, 0, 0), const("n2", "string", "canal", 0, 60), node("n3", "sync.queue_obtain", 80, 0), node("n4", "sync.queue_obtain", 80, 120),
        const("n5", "f64", 7.5, 160, 60), node("n6", "sync.queue_put", 200, 0), const("n7", "i32", 0, 160, 180), node("n8", "sync.queue_take", 300, 120),
        wr("n9", "v1", 420, 120),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n3", "element")), wire(2, ("n2", "out"), ("n3", "name")), wire(3, ("n1", "out"), ("n4", "element")),
        wire(4, ("n2", "out"), ("n4", "name")), wire(5, ("n3", "out"), ("n6", "queue")), wire(6, ("n5", "out"), ("n6", "value")),
        wire(7, ("n6", "out"), ("n8", "queue")), wire(8, ("n4", "out"), ("n8", "queue")), wire(9, ("n7", "out"), ("n8", "timeout")),
        wire(10, ("n8", "value"), ("n9", "in")),
    ]
    # n8 ne peut recevoir qu'un fil : celui de n4, mais il doit retirer après le dépôt de n6. Une séquence l'ordonne.
    wires = [w for w in wires if w["id"] != "w7"]
    seq = sequence("s1", 0, 0, 800, 300, [
        ([n for n in nodes if n["id"] in ("n1", "n2", "n3", "n5", "n6")], [w for w in wires if w["id"] in ("w1", "w2", "w5", "w6")]),
        ([n for n in nodes if n["id"] in ("n4", "n7", "n8", "n9")] + [const("n10", "f64", 0, 0, 0), const("n11", "string", "canal", 0, 0)],
         [wire(3, ("n10", "out"), ("n4", "element")), wire(4, ("n11", "out"), ("n4", "name")), wire(8, ("n4", "out"), ("n8", "queue")),
          wire(9, ("n7", "out"), ("n8", "timeout")), wire(10, ("n8", "value"), ("n9", "in"))]),
    ])
    d = make_project(str(tmp_path), {"Main": ([seq], [], [var("v1", "reçu", scope="out")])})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["reçu = 7.5"]

    # Le même nom pour une file de chaînes : erreur −8, qui nomme l'objet et dit où.
    nodes = [const("n1", "f64", 0, 0, 0), const("n2", "string", "canal", 0, 60), node("n3", "sync.queue_obtain", 80, 0),
             const("n4", "string", "", 0, 120), node("n5", "sync.queue_obtain", 80, 120), show("n6", 200, 0), show("n7", 200, 120)]
    wires = [wire(1, ("n1", "out"), ("n3", "element")), wire(2, ("n2", "out"), ("n3", "name")), wire(3, ("n4", "out"), ("n5", "element")),
             wire(4, ("n2", "out"), ("n5", "name"))]
    seq = sequence("s1", 0, 0, 800, 300, [(nodes[:3], wires[:2]), (nodes[3:5] + [const("n8", "string", "canal", 0, 60)],
                                                                    [wires[2], wire(4, ("n8", "out"), ("n5", "name"))])])
    d2 = make_project(str(tmp_path / "autre"), {"Main": ([seq], [])})
    code, out = cli("build", d2)
    assert code == 0, out
    rc, _stdout, stderr = run_exe(d2)
    assert rc != 0
    assert "Erreur -8 : file d'attente « canal » existe déjà, avec des éléments d'un autre type (VI « Main », bloc n5)" in stderr, stderr


def test_verrou_rendu_par_la_tache_et_par_l_erreur(tmp_path):
    """Un verrou que tient une tâche finie est rendu ; un verrou tenu par une section que coupe une
    erreur aussi. Le rendre sans le tenir est une erreur."""
    # Cadre 1 : une tâche prend le verrou et s'en va. Cadre 2 : une autre le prend, sans attendre.
    prend = task("a", 20, 20, 300, 140, [node("a1", "sync.mutex_lock", 40, 40)], [wire("a2", ("a", "x1"), ("a1", "mutex"))], tunnels=[("x1", "in", 40)])
    reprend = task("b", 20, 20, 300, 140, [const("b0", "i32", 0, 10, 80), node("b1", "sync.mutex_lock", 80, 40)], [
        wire("b2", ("b", "x1"), ("b1", "mutex")), wire("b3", ("b0", "out"), ("b1", "timeout")), wire("b4", ("b1", "timedout"), ("b", "x2")),
    ], tunnels=[("x1", "in", 40), ("x2", "out", 40)])
    seq = sequence("s1", 200, 20, 500, 300, [
        ([prend], [wire("s2", ("s1", "x1"), ("a", "x1"))]),
        ([reprend], [wire("s3", ("s1", "x1"), ("b", "x1")), wire("s4", ("b", "x2"), ("s1", "x2"))]),
    ], tunnels=[("x1", "in", 40), ("x2", "out", 40)])
    main = ([node("m1", "sync.mutex_obtain", 20, 20), seq, wr("m2", "v1", 800, 40)],
            [wire(1, ("m1", "out"), ("s1", "x1")), wire(2, ("s1", "x2"), ("m2", "in"))], [var("v1", "occupé", scope="out")])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["occupé = false"]

    # Une erreur levée dans la section : le verrou est rendu, l'erreur attrapée.
    sec = section("x", 20, 20, 300, 120, [const("x1", "string", "panne", 10, 40), node("x2", "err.raise", 100, 40)],
                  [wire("x3", ("x1", "out"), ("x2", "message"))])
    essai = struct("e", "try", 20, 20, 400, 200, tunnels=[("x1", "in", 40)], frames=[
        ([sec], [wire("e1", ("e", "x1"), ("x", "lock"))]), ([show("h1", 40, 40)], [wire("e2", ("e", "message"), ("h1", "x"))]), ([], [])])
    seq = sequence("s1", 200, 20, 600, 300, [
        ([essai], [wire("s2", ("s1", "x1"), ("e", "x1"))]),
        ([reprend], [wire("s3", ("s1", "x1"), ("b", "x1")), wire("s4", ("b", "x2"), ("s1", "x2"))]),
    ], tunnels=[("x1", "in", 40), ("x2", "out", 40)])
    main = ([node("m1", "sync.mutex_obtain", 20, 20), seq, wr("m2", "v1", 800, 40)],
            [wire(1, ("m1", "out"), ("s1", "x1")), wire(2, ("s1", "x2"), ("m2", "in"))], [var("v1", "occupé", scope="out")])
    d = make_project(str(tmp_path / "erreur"), {"Main": main})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["panne", "occupé = false"]

    # Rendre un verrou qu'on ne tient pas.
    d = make_project(str(tmp_path / "rendre"), {"Main": ([node("m1", "sync.mutex_obtain", 20, 20), node("m2", "sync.mutex_unlock", 120, 20)],
                                                         [wire(1, ("m1", "out"), ("m2", "mutex"))])})
    code, out = cli("build", d)
    assert code == 0, out
    rc, _stdout, stderr = run_exe(d)
    assert rc != 0 and ("Erreur -8 : le verrou n'est pas tenu par qui le rend : seule la tâche qui l'a pris peut le rendre "
                        "(VI « Main », bloc m2)") in stderr, stderr


# --- ce que l'analyse refuse ou signale -------------------------------------------------------------

def test_ce_que_l_analyse_refuse_ou_signale(tmp_path):
    # Une tâche ne part pas d'une section exclusive ; attendre sous le verrou commun bloque tout le monde.
    inner = task("n2", 20, 20, 200, 100, [], [])
    wait_nodes, wait_wires = wait("n3", 10, 20, 150)
    code, out = check(tmp_path / "dedans", {"Main": ([section("n1", 20, 20, 400, 300, [inner, *wait_nodes], wait_wires)], [])})
    assert code == 1
    assert ("erreur [Main / n2] : Une tâche ne se pose pas dans une section exclusive : la section l'attendrait à sa fin en tenant "
            "son verrou, que la tâche peut attendre elle aussi. Posez la tâche à côté de la section.") in out, out
    assert ("avertissement [Main / n3] : « Attendre (ms) » peut attendre longtemps dans une section exclusive : tant qu'il attend, "
            "toute lecture ou écriture d'une variable partagée attend aussi, dans toutes les tâches. Sortez l'attente de la section, "
            "ou câblez sur la section un verrou à elle.") in out, out

    # Sur la borne de jeton d'une tâche, un jeton ; sur la borne de verrou d'une section, un verrou ou un sémaphore.
    code, out = check(tmp_path / "bornes", {"Main": ([
        const("n1", "i32", 3, 0, 0), task("n2", 100, 0, 200, 100, [], []),
        node("n3", "sync.stop_obtain", 0, 200), section("n4", 100, 200, 200, 100, [], []),
    ], [wire(1, ("n1", "out"), ("n2", "token")), wire(2, ("n3", "out"), ("n4", "lock"))])})
    assert code == 1
    assert ("Types incompatibles sur le jeton d'arrêt de la tâche : attendu un jeton d'arrêt (« Obtenir un jeton d'arrêt »), "
            "reçu entier (I32).") in out, out
    assert "Types incompatibles sur le verrou de la section exclusive : attendu un verrou, un verrou lecteurs-écrivain ou un sémaphore, reçu jeton d'arrêt." in out

    # Une référence ne passe que par les blocs de la famille Synchronisation.
    code, out = check(tmp_path / "generique", {"Main": ([
        node("n1", "sync.mutex_obtain", 0, 0), show("n2", 100, 0), node("n3", "sync.barrier_obtain", 0, 100), node("n4", "arr.init", 100, 100),
        const("n5", "i32", 3, 0, 200),
    ], [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x")), wire(3, ("n5", "out"), ("n4", "n"))])})
    assert code == 1
    assert "« Afficher » ne prend pas de verrou : seuls les blocs de la famille Synchronisation s'en servent." in out, out
    assert "ne prend pas de barrière : seuls les blocs de la famille Synchronisation s'en servent." in out, out

    # Ni tableau de références, ni file de files, ni constante de référence.
    loop = struct("n2", "for", 100, 0, 200, 100, tunnels=[("t1", "out", 40, "index")], frames=[([node("n3", "sync.semaphore_obtain", 20, 20)],
                                                                                         [wire(10, ("n3", "out"), ("n2", "t1"))])])
    code, out = check(tmp_path / "tableau", {"Main": ([const("n1", "i32", 2, 0, 0), loop], [wire(1, ("n1", "out"), ("n2", "n"))])},
                      globals=[{"id": "g1", "name": "fin", "type": "stop_token", "const": True}])
    assert code == 1
    assert "Un sémaphore ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de la boucle For." in out, out
    assert ("La variable globale « fin » ne peut pas être une constante : un jeton d'arrêt se crée pendant l'exécution, par un bloc "
            "« Obtenir » de la famille Synchronisation.") in out, out
    code, out = check(tmp_path / "files", {"Main": ([node("n1", "sync.mutex_obtain", 0, 0), node("n2", "sync.queue_obtain", 100, 0)],
                                                    [wire(1, ("n1", "out"), ("n2", "element"))])})
    assert code == 1 and "ne prend pas de verrou" in out, out


def test_types_des_variables(tmp_path):
    """Une variable, une entrée de sous-VI peuvent être des références : la file passée à un sous-VI est
    la même file."""
    # Le sous-VI dépose dans la file qu'on lui passe.
    depot = ([rd("d1", "v1", 0, 0), const("d2", "string", "bonjour", 0, 60), node("d3", "sync.queue_put", 100, 0)],
             [wire(1, ("d1", "out"), ("d3", "queue")), wire(2, ("d2", "out"), ("d3", "value"))],
             [var("v1", "file", "queue<string>", "in")])
    seq = sequence("s1", 0, 0, 900, 400, [
        ([const("m1", "string", "", 0, 0), node("m2", "sync.queue_obtain", 60, 0), wr("m3", "v2", 160, 0)],
         [wire(1, ("m1", "out"), ("m2", "element")), wire(2, ("m2", "out"), ("m3", "in"))]),
        ([rd("m5", "v2", 0, 100), node("m4", "subvi", 100, 100, vi="Depot")], [wire(3, ("m5", "out"), ("m4", "v1"))]),
        ([rd("m8", "v2", 0, 100), const("m9", "i32", 0, 0, 160), node("m6", "sync.queue_take", 200, 100), wr("m7", "v3", 320, 100)],
         [wire(4, ("m8", "out"), ("m6", "queue")), wire(6, ("m9", "out"), ("m6", "timeout")), wire(5, ("m6", "value"), ("m7", "in"))]),
    ])
    d = make_project(str(tmp_path), {"Main": ([seq], [], [var("v2", "canal", "queue<string>"), var("v3", "reçu", scope="out")]), "Depot": depot})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["reçu = bonjour"]
    assert "void vi_Depot(const flrt::Queue<std::string>& file)" in generated(d, "vi_Depot.cpp")
    header = generated(d, "vi_Depot.h")
    assert "fl_runtime.h" not in header and "template <typename T> class Queue;" in header, header
    assert "    flrt::Queue<std::string> canal;\n" in generated(d)
    strict(d)

    # Un objet nommé vit jusqu'à la fin du programme : le sous-VI le crée et le remplit, le VI le retrouve.
    remplit = ([const("r1", "f64", 0, 0, 0), const("r2", "string", "mesures", 0, 60), node("r3", "sync.queue_obtain", 80, 0),
                const("r4", "f64", 7.5, 80, 80), node("r5", "sync.queue_put", 200, 0)],
               [wire(1, ("r1", "out"), ("r3", "element")), wire(2, ("r2", "out"), ("r3", "name")), wire(3, ("r3", "out"), ("r5", "queue")),
                wire(4, ("r4", "out"), ("r5", "value"))])
    seq = sequence("s1", 0, 0, 900, 400, [
        ([node("m1", "subvi", 0, 0, vi="Remplit")], []),
        ([const("m2", "f64", 0, 0, 0), const("m3", "string", "mesures", 0, 60), node("m4", "sync.queue_obtain", 80, 0),
          const("m5", "i32", 0, 80, 80), node("m6", "sync.queue_take", 200, 0), wr("m7", "v1", 320, 0)],
         [wire(5, ("m2", "out"), ("m4", "element")), wire(6, ("m3", "out"), ("m4", "name")), wire(7, ("m4", "out"), ("m6", "queue")),
          wire(8, ("m5", "out"), ("m6", "timeout")), wire(9, ("m6", "value"), ("m7", "in"))]),
    ])
    d = make_project(str(tmp_path / "nom"), {"Main": ([seq], [], [var("v1", "reçu", scope="out")]), "Remplit": remplit})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["reçu = 7.5"]


def test_format_20(tmp_path):
    """Une section exclusive, un jeton câblé sur une tâche ou une variable de référence font un VI au
    format 20 ; sans eux, le format reste celui d'avant."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    cases = {
        "section": {"nodes": [section("n1", 20, 20, 200, 100, [], [])], "wires": []},
        "jeton": {"nodes": [node("n1", "sync.stop_obtain", 0, 0), task("n2", 100, 0, 200, 100, [], [])],
                  "wires": [wire(1, ("n1", "out"), ("n2", "token"))]},
        "tache": {"nodes": [task("n2", 100, 0, 200, 100, [], [])], "wires": []},
    }
    with Server(workspace=str(tmp_path)) as srv:
        for name, diagram in cases.items():
            data = {"format": 18, "description": "", "diagram": diagram}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            assert saved["format"] == (19 if name == "tache" else 20), (name, saved["format"])
        data = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []},
                "variables": [var("v1", "fin", "stop_token")]}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 20
    # Une section vide ne génère rien.
    code, out = cli("run", d)
    assert code == 0, out


# --- le runtime seul, et ThreadSanitizer ------------------------------------------------------------

BANC = r"""
#include "fl_sync.h"
#include <cstdio>
#include <string>
#include <vector>
#if defined(FLRT_TASKS)
#include <atomic>
#include <thread>
#endif

static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::printf("ÉCHEC ligne %d : %s\n", __LINE__, #c); ++failures; } } while (0)

static int code_of(void (*f)())
{
    try { f(); } catch (const flrt::Error& e) { return e.code; }
    return 0;
}

int main()
{
    // File d'attente : ordre, tête, délai, fermeture.
    auto q = flrt::queue_obtain<int32_t>(2, std::string(""), "banc");
    CHECK(!flrt::queue_put(q, 1, -1, false, "banc"));
    CHECK(!flrt::queue_put(q, 2, -1, false, "banc"));
    CHECK(flrt::queue_put(q, 3, 0, false, "banc"));   // pleine : refusé sans attendre
    int32_t v = 0; bool closed = false;
    CHECK(!flrt::queue_take(q, v, 0, false, closed, "banc") && v == 1 && !closed);   // consulter
    CHECK(!flrt::queue_take(q, v, 0, true, closed, "banc") && v == 1);
    CHECK(!flrt::queue_put(q, 0, 0, true, "banc"));   // en tête
    CHECK(!flrt::queue_take(q, v, 0, true, closed, "banc") && v == 0);
    int32_t count = 0; bool shut = false;
    flrt::queue_status(q, count, shut, "banc");
    CHECK(count == 1 && !shut);
    flrt::queue_close(q, "banc");
    CHECK(!flrt::queue_take(q, v, -1, true, closed, "banc") && v == 2);   // une file fermée se vide encore
    CHECK(flrt::queue_take(q, v, -1, true, closed, "banc") && closed && v == 0);
    CHECK(code_of([] { auto f = flrt::queue_obtain<int32_t>(0, std::string("x"), "banc"); flrt::queue_close(f, "banc"); flrt::queue_put(f, 1, -1, false, "banc"); }) == -8);
    CHECK(code_of([] { flrt::Queue<double> nulle; bool c = false; double d = 0; flrt::queue_take(nulle, d, 0, true, c, "banc"); }) == -8);
    {
        // Une taille négative, comme 0 : une file sans limite.
        auto u = flrt::queue_obtain<double>(-1, std::string(""), "banc");
        bool refused = false;
        for (int k = 0; k < 100; ++k) refused = refused || flrt::queue_put(u, k, 0, false, "banc");
        CHECK(!refused);
    }
    // Le même nom : le même objet ; un autre type : une erreur.
    auto a = flrt::queue_obtain<std::string>(0, std::string("canal"), "banc");
    auto b = flrt::queue_obtain<std::string>(0, std::string("canal"), "banc");
    flrt::queue_put(a, std::string("x"), -1, false, "banc");
    std::string s; CHECK(!flrt::queue_take(b, s, 0, true, closed, "banc") && s == "x");
    CHECK(code_of([] { flrt::queue_obtain<double>(0, std::string("canal"), "banc"); }) == -8);
    CHECK(flrt::to_string(a) == "file d'attente « canal » (0 élément)");
    CHECK(flrt::to_string(flrt::Queue<double>()) == "file d'attente non créée");

    // Notificateur : la dernière valeur, une fois par fil.
    auto n = flrt::notifier_obtain<double>(std::string(""), "banc");
    double d = 0;
    CHECK(!flrt::notifier_latest(n, d, "banc"));
    CHECK(flrt::notifier_wait(n, d, 0, false, "banc"));   // rien d'envoyé
    flrt::notifier_send(n, 2.5, "banc");
    CHECK(!flrt::notifier_wait(n, d, 0, false, "banc") && d == 2.5);
    CHECK(flrt::notifier_wait(n, d, 0, false, "banc"));   // déjà reçue
    CHECK(flrt::notifier_latest(n, d, "banc") && d == 2.5);
    CHECK(flrt::to_string(n) == "notificateur, dernière notification : 2.5");

    // Verrou : récursif, rendu par qui le tient.
    auto m = flrt::mutex_obtain(std::string(""), "banc");
    CHECK(!flrt::mutex_lock(m, -1, "banc") && !flrt::mutex_lock(m, 0, "banc"));
    flrt::mutex_unlock(m, "banc");
    flrt::mutex_unlock(m, "banc");
    CHECK(code_of([] { auto x = flrt::mutex_obtain(std::string("m2"), "banc"); flrt::mutex_unlock(x, "banc"); }) == -8);
    {
        const flrt::Hold h(m, "banc");
        CHECK(!flrt::mutex_lock(m, 0, "banc"));   // le même fil y revient
        flrt::mutex_unlock(m, "banc");
    }

    // Sémaphore : des places, prises et rendues.
    auto sem = flrt::semaphore_obtain(2, -1, std::string(""), "banc");
    CHECK(!flrt::semaphore_acquire(sem, 0, "banc") && !flrt::semaphore_acquire(sem, 0, "banc"));
    CHECK(flrt::semaphore_acquire(sem, 0, "banc"));
    CHECK(flrt::semaphore_free(sem, "banc") == 0);
    CHECK(flrt::to_string(sem) == "sémaphore (0 places libres sur 2)");
    flrt::semaphore_release(sem, "banc"); flrt::semaphore_release(sem, "banc");
    CHECK(code_of([] { auto x = flrt::semaphore_obtain(1, -1, std::string(""), "banc"); flrt::semaphore_release(x, "banc"); }) == -8);
    CHECK(code_of([] { flrt::semaphore_obtain(0, -1, std::string(""), "banc"); }) == -8);
    CHECK(code_of([] { flrt::semaphore_obtain(2, 3, std::string(""), "banc"); }) == -8);

    // Barrière d'un seul participant : il est toujours le dernier.
    auto bar = flrt::barrier_obtain(1, std::string(""), "banc");
    bool last = false;
    CHECK(!flrt::barrier_wait(bar, -1, last, "banc") && last);
    CHECK(code_of([] { flrt::barrier_obtain(0, std::string(""), "banc"); }) == -8);

    // Jeton d'arrêt : hors de toute tâche, rien n'est demandé.
    auto tok = flrt::stop_token_obtain(std::string("fin"), "banc");
    CHECK(!flrt::stop_requested());
    flrt::stop_token_request(tok, "banc");
    CHECK(flrt::stop_token_obtain(std::string("fin"), "banc").requested());

#if defined(FLRT_TASKS)
    // Plusieurs fils : 4 producteurs, 2 consommateurs, une file de 8 ; rien ne se perd ni ne se double.
    {
        auto f = flrt::queue_obtain<int32_t>(8, std::string(""), "banc");
        std::atomic<long> total{0};
        std::atomic<int> recus{0};
        std::vector<std::thread> fils;
        for (int p = 0; p < 4; ++p)
            fils.emplace_back([f, p] { for (int32_t k = 1; k <= 1000; ++k) flrt::queue_put(f, k + p * 1000, -1, false, "banc"); });
        for (int c = 0; c < 2; ++c)
            fils.emplace_back([f, &total, &recus] {
                for (;;) {
                    int32_t x = 0; bool fermee = false;
                    flrt::queue_take(f, x, -1, true, fermee, "banc");
                    if (fermee) return;
                    total += x; ++recus;
                }
            });
        for (int p = 0; p < 4; ++p) fils[static_cast<std::size_t>(p)].join();
        flrt::queue_close(f, "banc");
        for (std::size_t k = 4; k < fils.size(); ++k) fils[k].join();
        CHECK(recus == 4000 && total == 4000L * 4001L / 2L);
    }
    // Un verrou que tient une tâche finie est rendu ; une section sous un sémaphore n'en laisse passer que deux.
    {
        auto v2 = flrt::mutex_obtain(std::string(""), "banc");
        { flrt::Task t([v2] { flrt::mutex_lock(v2, -1, "banc"); }); t.join(); }
        CHECK(!flrt::mutex_lock(v2, 0, "banc"));
        flrt::mutex_unlock(v2, "banc");
        auto places = flrt::semaphore_obtain(2, -1, std::string(""), "banc");
        std::atomic<int> dedans{0}, plus{0};
        {
            std::vector<std::unique_ptr<flrt::Task>> taches;
            for (int k = 0; k < 6; ++k)
                taches.push_back(std::make_unique<flrt::Task>([&, places] {
                    const flrt::Hold h(places, "banc");
                    const int now = ++dedans;
                    int seen = plus.load();
                    while (now > seen && !plus.compare_exchange_weak(seen, now)) {}
                    std::this_thread::sleep_for(std::chrono::milliseconds(5));
                    --dedans;
                }));
            for (auto& t : taches) t->join();
        }
        CHECK(plus.load() <= 2 && plus.load() >= 1);
        // Une barrière de trois : un seul dernier, à chaque phase.
        auto rdv = flrt::barrier_obtain(3, std::string(""), "banc");
        std::atomic<int> derniers{0};
        {
            std::vector<std::unique_ptr<flrt::Task>> taches;
            for (int k = 0; k < 3; ++k)
                taches.push_back(std::make_unique<flrt::Task>([&, rdv] {
                    for (int phase = 0; phase < 50; ++phase) {
                        bool l = false;
                        flrt::barrier_wait(rdv, -1, l, "banc");
                        if (l) ++derniers;
                    }
                }));
            for (auto& t : taches) t->join();
        }
        CHECK(derniers == 50);
        // Un notificateur : chaque fil voit la dernière valeur une fois.
        auto notif = flrt::notifier_obtain<int32_t>(std::string(""), "banc");
        std::atomic<int> vus{0};
        {
            std::vector<std::unique_ptr<flrt::Task>> taches;
            for (int k = 0; k < 4; ++k)
                taches.push_back(std::make_unique<flrt::Task>([&, notif] {
                    int32_t x = 0;
                    if (!flrt::notifier_wait(notif, x, 5000, false, "banc") && x == 9) ++vus;
                }));
            std::this_thread::sleep_for(std::chrono::milliseconds(20));
            flrt::notifier_send(notif, 9, "banc");
            for (auto& t : taches) t->join();
        }
        CHECK(vus == 4);
        // Un jeton d'arrêt interrompt une attente sans fin.
        auto stop = flrt::stop_token_obtain(std::string(""), "banc");
        auto vide = flrt::queue_obtain<double>(0, std::string(""), "banc");
        std::atomic<bool> sorti{false};
        {
            flrt::Task t(stop, [&, vide] {
                double x = 0; bool c = false;
                CHECK(flrt::queue_take(vide, x, -1, true, c, "banc"));   // délai « dépassé » : l'attente a tourné court
                CHECK(flrt::stop_requested());
                flrt::wait_ms(60000);
                sorti = true;
            });
            std::this_thread::sleep_for(std::chrono::milliseconds(30));
            flrt::stop_token_request(stop, "banc");
            t.join();
        }
        CHECK(sorti);
    }
#else
    // Sans tâche, une attente sans fin qui ne peut pas aboutir est une erreur ; avec un délai, il passe.
    CHECK(code_of([] { auto f = flrt::queue_obtain<double>(0, std::string(""), "banc"); bool c = false; double x = 0; flrt::queue_take(f, x, -1, true, c, "banc"); }) == -8);
    {
        auto f = flrt::queue_obtain<double>(0, std::string(""), "banc");
        bool c = false; double x = 1;
        CHECK(flrt::queue_take(f, x, 30, true, c, "banc") && x == 0);
    }
#endif
    std::printf(failures ? "%d échec(s)\n" : "banc : tout est bon\n", failures);
    return failures ? 1 : 0;
}
"""


def test_banc_du_runtime(tmp_path):
    """fl_sync.h seul, avec et sans FLRT_TASKS : sans le moindre avertissement, et chaque garantie tenue."""
    src = tmp_path / "banc.cpp"
    src.write_text(BANC, encoding="utf-8")
    for tasks in (False, True):
        exe = str(tmp_path / ("banc_taches" if tasks else "banc"))
        flags = ["-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror", "-I", RESOURCES]
        if tasks:
            flags += ["-DFLRT_TASKS", "-pthread"]
        r = subprocess.run(["g++", *flags, "-o", exe, str(src)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr[:4000]
        r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and r.stdout.endswith("banc : tout est bon\n"), (tasks, r.stdout, r.stderr)


def test_sans_course_de_donnees(tmp_path):
    """ThreadSanitizer, sur le banc et sur les programmes qui se synchronisent."""
    src = tmp_path / "banc.cpp"
    src.write_text(BANC, encoding="utf-8")
    exe = str(tmp_path / "banc_tsan")
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-g", "-fsanitize=thread", "-pthread", "-DFLRT_TASKS", "-I", RESOURCES, "-o", exe, str(src)],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:4000]
    r = subprocess.run([exe], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, r.stderr[:3000]

    projects = {
        "file": {"Main": producteur_consommateur(200, 2)},
        "section": {"Main": compteur_exclusif(n=300)},
        "verrou": {"Main": compteur_exclusif("mutex", n=300)},
        "arret": arret_demande(True),
    }
    for name, vis in projects.items():
        d = make_project(str(tmp_path / name), vis)
        code, out = cli("build", d)
        assert code == 0, out
        gen = os.path.join(d, "build", "gen")
        exe = os.path.join(d, "build", "tsan")
        sources = sorted(glob.glob(os.path.join(gen, "*.cpp")))
        r = subprocess.run(["g++", "-std=c++17", "-O1", "-g", "-fsanitize=thread", "-pthread", "-I", gen, "-o", exe, *sources],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (name, r.stderr[:3000])
