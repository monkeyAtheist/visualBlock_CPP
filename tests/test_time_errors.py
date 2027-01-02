"""Temps et erreurs : boucle cadencée, gestion d'erreur, blocs « Lever une erreur ».

    python3 -m pytest tests/test_time_errors.py
"""
import json
import os
import time

from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def frame(nodes, wires=()):
    return (list(nodes), list(wires))


def timed(nid, x, y, w, h, nodes, wires, tunnels=()):
    """Boucle cadencée : un seul cadre."""
    return struct(nid, "timed", x, y, w, h, tunnels=tunnels, frames=[frame(nodes, wires)])


def attempt(nid, x, y, w, h, body, handler=None, last=None, tunnels=()):
    """Gestion d'erreur : ses trois cadres, Essayer, En cas d'erreur, Dans tous les cas."""
    return struct(nid, "try", x, y, w, h, tunnels=tunnels, frames=[body, handler or frame([]), last or frame([])])


def say(k, text, x, y):
    """Affiche un texte : une constante n<k> et un bloc Afficher n<k+1>, reliés par le fil w<k>."""
    return [const(f"n{k}", "string", text, x, y), show(f"n{k + 1}", x + 120, y)], [wire(k, (f"n{k}", "out"), (f"n{k + 1}", "x"))]


def boom(k, code, message, x, y):
    """Lève une erreur : constantes n<k> (code) et n<k+1> (message), bloc n<k+2>, fils w<k> et w<k+1>."""
    return ([const(f"n{k}", "i32", code, x, y), const(f"n{k + 1}", "string", message, x, y + 40), node(f"n{k + 2}", "err.raise", x + 140, y)],
            [wire(k, (f"n{k}", "out"), (f"n{k + 2}", "code")), wire(k + 1, (f"n{k + 1}", "out"), (f"n{k + 2}", "message"))])


def merge(*parts):
    """Réunit des couples (nœuds, fils) en un cadre."""
    nodes, wires = [], []
    for part in parts:
        nodes += part[0]
        wires += part[1]
    return frame(nodes, wires)


def body_of(cpp):
    """Corps de la fonction générée, sans sa signature."""
    return cpp.split("{\n", 1)[1]


# --- boucle cadencée ------------------------------------------------------------------------------

def test_n_tours_a_la_cadence(tmp_path):
    """Trois tours de 40 ms. Chaque tour affiche son numéro, l'instant prévu de son début, et l'heure
    qu'il est vraiment : un tour ne commence jamais avant son échéance."""
    loop = timed("n1", 40, 40, 460, 220, [
        show("n2", 120, 30), show("n3", 120, 80), node("n4", "time.tick", 60, 130), show("n5", 180, 130),
        const("n6", "f64", 40, 300, 60), const("n7", "i32", 3, 300, 100),
    ], [
        wire(1, ("n1", "i"), ("n2", "x")), wire(2, ("n1", "elapsed"), ("n3", "x")), wire(3, ("n4", "out"), ("n5", "x")),
        wire(4, ("n6", "out"), ("n1", "period")), wire(5, ("n7", "out"), ("n1", "count")),
    ])
    began = time.time()
    code, out, d = run_project(tmp_path, {"Main": ([loop], [])})
    assert code == 0, out
    lines = program_output(out)
    assert lines[0::3] == ["0", "1", "2"]
    assert lines[1::3] == ["0", "40", "80"]
    ticks = [int(t) for t in lines[2::3]]
    # Le compteur part de 0 à sa première lecture, au tour 0 ; il est arrondi à la milliseconde inférieure.
    assert ticks[0] == 0 and ticks[1] >= 39 and ticks[2] >= 79, ticks
    assert ticks[2] < 2000 and time.time() - began < 60
    assert body_of(generated(d)) == (
        "    // Boucle cadencée [n1]\n"
        "    flrt::Pacer cadence_n1;\n"
        "    for (;;) {\n"
        "        const int32_t i_n1 = cadence_n1.turn();\n"
        "        const double elapsed_n1 = cadence_n1.elapsed_ms();\n"
        "\n"
        "        // Compteur (ms) [n4]\n"
        "        const int32_t tick_n4 = flrt::tick_ms();\n"
        "\n"
        "        // Afficher [n2]\n"
        "        flrt::print(i_n1);\n"
        "\n"
        "        // Afficher [n3]\n"
        "        flrt::print(elapsed_n1);\n"
        "\n"
        "        // Afficher [n5]\n"
        "        flrt::print(tick_n4);\n"
        "\n"
        "        if (cadence_n1.done(3)) break;\n"
        "        cadence_n1.wait(40.0);\n"
        "    }\n"
        "}\n")
    strict(d)
    # Le dernier tour n'est suivi d'aucune attente : deux périodes en tout, pas trois.
    began = time.time()
    code, text, _ = run_exe(d)
    assert code == 0 and 0.07 < time.time() - began < 0.118 + 1.0, time.time() - began


def test_sans_fin_jusqu_a_l_arret(tmp_path):
    """Sans nombre de tours, la boucle tourne jusqu'à ce que sa condition d'arrêt soit vraie. Une période
    nulle : elle n'attend pas. Sa condition lit un registre à décalage, mis de côté avant son report."""
    loop = timed("n1", 120, 40, 460, 200, tunnels=[("t1", "shift", 40), ("t2", "out", 80, "index")], nodes=[
        node("n2", "num.add", 120, 30), const("n3", "i32", 10, 120, 90), node("n4", "cmp.ge", 220, 80), const("n5", "f64", 0, 300, 140),
    ], wires=[
        wire(1, ("n1", "t1"), ("n2", "x")), wire(2, ("n1", "i"), ("n2", "y")), wire(3, ("n2", "out"), ("n1", "t1")),
        wire(4, ("n1", "t1"), ("n4", "x")), wire(5, ("n3", "out"), ("n4", "y")), wire(6, ("n4", "out"), ("n1", "stop")),
        wire(7, ("n1", "i"), ("n1", "t2")), wire(8, ("n5", "out"), ("n1", "period")),
    ])
    main = ([const("n10", "i32", 0, 20, 80), loop, wr("n11", "v1", 640, 80), wr("n12", "v2", 640, 120)],
            [wire(20, ("n10", "out"), ("n1", "t1")), wire(21, ("n1", "t1"), ("n11", "in")), wire(22, ("n1", "t2"), ("n12", "in"))],
            [var("v1", "somme", scope="out"), var("v2", "tours", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    # La somme des i précédents atteint 10 au début du tour 5 (0 + 1 + 2 + 3 + 4) : la boucle s'arrête à la fin de ce tour.
    assert program_output(out) == ["somme = 15", "tours = [0, 1, 2, 3, 4, 5]"]
    cpp = generated(d)
    assert "        const bool stop_n1 = ge_n4;\n" not in cpp   # la condition vient d'un bloc, pas du registre lui-même
    assert ("        tunnel_n1_t2.push_back(i_n1);\n"
            "        reg_n1_t1 = add_n2;\n"
            "        if (ge_n4) break;\n"
            "        cadence_n1.wait(0.0);\n") in cpp
    strict(d)

    # La condition d'arrêt câblée droit sur le registre : sa valeur d'avant le report.
    loop = timed("n1", 120, 40, 300, 200, tunnels=[("t1", "shift", 40)], nodes=[node("n2", "bool.not", 120, 30), const("n5", "i32", 1, 120, 140)], wires=[
        wire(1, ("n1", "t1"), ("n2", "x")), wire(2, ("n2", "out"), ("n1", "t1")), wire(3, ("n1", "t1"), ("n1", "stop")), wire(4, ("n5", "out"), ("n1", "period")),
        wire(5, ("n1", "t1"), ("n1", "reset")),
    ])
    main = ([const("n10", "bool", False, 20, 80), loop, wr("n11", "v1", 480, 80)],
            [wire(20, ("n10", "out"), ("n1", "t1")), wire(21, ("n1", "t1"), ("n11", "in"))], [var("v1", "fin", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main}, name="Registre")
    assert code == 0 and program_output(out) == ["fin = false"], out   # faux, vrai (un tour de plus), puis arrêt sur vrai : le registre est repassé à faux
    assert ("        const bool stop_n1 = reg_n1_t1;\n"
            "        const bool reset_n1 = reg_n1_t1;\n"
            "        reg_n1_t1 = not_n2;\n"
            "        if (stop_n1) break;\n"
            "        if (reset_n1) cadence_n1.restart();\n"
            "        cadence_n1.wait(static_cast<double>(1));\n") in generated(d, "vi_Main.cpp")
    strict(d)


def test_remise_a_zero(tmp_path):
    """La remise à zéro ramène au tour 0 : le compte des tours et le temps écoulé repartent, la cadence
    reste. Ici elle a lieu une fois, à la fin du tour 2 : sept tours en tout pour N = 4."""
    loop = timed("n1", 40, 40, 620, 260, [
        show("n2", 100, 30), show("n3", 100, 80),
        const("n4", "i32", 2, 100, 140), node("n5", "cmp.eq", 180, 130), rd("n6", "v1", 180, 180), node("n7", "bool.not", 280, 180),
        node("n8", "bool.and", 360, 140), node("n12", "bool.or", 360, 200), wr("n9", "v1", 460, 210),
        const("n10", "f64", 20, 460, 60), const("n11", "i32", 4, 460, 100),
    ], [
        wire(1, ("n1", "i"), ("n2", "x")), wire(2, ("n1", "elapsed"), ("n3", "x")),
        wire(3, ("n1", "i"), ("n5", "x")), wire(4, ("n4", "out"), ("n5", "y")), wire(5, ("n6", "out"), ("n7", "x")),
        wire(6, ("n5", "out"), ("n8", "x")), wire(7, ("n7", "out"), ("n8", "y")), wire(8, ("n8", "out"), ("n1", "reset")),
        wire(9, ("n12", "out"), ("n9", "in")), wire(12, ("n6", "out"), ("n12", "x")), wire(13, ("n5", "out"), ("n12", "y")),
        wire(10, ("n10", "out"), ("n1", "period")), wire(11, ("n11", "out"), ("n1", "count")),
    ])
    code, out, d = run_project(tmp_path, {"Main": ([loop], [], [var("v1", "déjà", "bool")])})
    assert code == 0, out
    lines = program_output(out)
    assert lines[0::2] == ["0", "1", "2", "0", "1", "2", "3"]
    assert lines[1::2] == ["0", "20", "40", "0", "20", "40", "60"]
    cpp = generated(d)
    assert ("        if (and_n8) cadence_n1.restart();\n"
            "        if (cadence_n1.done(4)) break;\n"
            "        cadence_n1.wait(20.0);\n") in cpp
    strict(d)


def test_n_et_periode_changent_en_route(tmp_path):
    """N et la période se relisent à la fin de chaque tour : une variable câblée dessus les change en
    route. Ici N vaut 2 au départ ; au tour 1, le contenu le porte à 5 et la période passe à 1 ms."""
    grow = struct("n3", "case", 100, 90, 220, 110, tunnels=[("t1", "in", 40)], frames=[
        frame([const("n4", "i32", 5, 30, 30), wr("n5", "v1", 110, 30), const("n6", "f64", 1, 30, 70), wr("n7", "v2", 110, 70)],
              [wire(10, ("n4", "out"), ("n5", "in")), wire(11, ("n6", "out"), ("n7", "in"))]),
        frame([]),
    ])
    loop = timed("n1", 40, 40, 620, 280, [
        show("n2", 100, 30), const("n8", "i32", 1, 20, 100), node("n9", "cmp.eq", 20, 140), grow,
        rd("n10", "v1", 420, 60), rd("n11", "v2", 420, 100),
    ], [
        wire(1, ("n1", "i"), ("n2", "x")), wire(2, ("n1", "i"), ("n9", "x")), wire(3, ("n8", "out"), ("n9", "y")), wire(4, ("n9", "out"), ("n3", "sel")),
        wire(5, ("n10", "out"), ("n1", "count")), wire(6, ("n11", "out"), ("n1", "period")),
    ])
    main = ([loop], [], [var("v1", "N", "i32", "local", 2), var("v2", "période (ms)", "f64", "in", 5)])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["0", "1", "2", "3", "4"]
    cpp = generated(d)
    assert ("        if (cadence_n1.done(N)) break;\n"
            "        cadence_n1.wait(periode_ms);\n") in cpp
    strict(d)
    # La même lecture placée à gauche de la condition qui écrit N s'exécute avant elle : la boucle voit le
    # changement un tour plus tard. Au tour 1 elle lit encore 2, et s'arrête.
    for n in loop["frames"][0]["nodes"]:
        if n["id"] in ("n10", "n11"):
            n["x"] = 0
    code, out, d = run_project(tmp_path, {"Main": main}, name="Avant")
    assert code == 0 and program_output(out) == ["0", "1"], out


def test_en_retard(tmp_path):
    """Un contenu plus long que la période : le tour suivant commence aussitôt, et se sait en retard."""
    loop = timed("n1", 40, 40, 460, 220, [
        show("n2", 120, 30), const("n3", "i32", 60, 40, 100), node("n4", "time.wait", 120, 90),
        const("n6", "f64", 15, 300, 60), const("n7", "i32", 3, 300, 100), node("n8", "time.tick", 60, 150), show("n9", 180, 150),
    ], [
        wire(1, ("n1", "late"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "ms")),
        wire(4, ("n6", "out"), ("n1", "period")), wire(5, ("n7", "out"), ("n1", "count")), wire(6, ("n8", "out"), ("n9", "x")),
    ])
    code, out, d = run_project(tmp_path, {"Main": ([loop], [])})
    assert code == 0, out
    lines = program_output(out)
    assert lines[0::2] == ["false", "true", "true"]
    ticks = [int(t) for t in lines[1::2]]
    # Chaque tour dure ses 60 ms d'attente, pas davantage : les tours manqués ne sont pas rattrapés en rafale.
    assert ticks[1] - ticks[0] >= 59 and ticks[2] - ticks[1] >= 59, ticks
    assert "        const bool late_n1 = cadence_n1.late();\n" in generated(d)
    strict(d)


def test_tableau_indexe_dans_une_boucle_cadencee(tmp_path):
    """Un tunnel d'entrée indexé donne l'élément du tour ; passé la fin du tableau, la valeur par défaut."""
    loop = timed("n1", 160, 40, 360, 200, tunnels=[("t1", "in", 40, "index"), ("t2", "out", 40, "index")], nodes=[
        node("n2", "num.inc", 120, 30), const("n3", "f64", 0, 200, 100), const("n4", "i32", 4, 200, 140),
    ], wires=[
        wire(1, ("n1", "t1"), ("n2", "x")), wire(2, ("n2", "out"), ("n1", "t2")), wire(3, ("n3", "out"), ("n1", "period")), wire(4, ("n4", "out"), ("n1", "count")),
    ])
    main = ([node("n10", "const.f64_array", 20, 60, value=[1.5, 2.5]), loop, wr("n11", "v1", 580, 60)],
            [wire(20, ("n10", "out"), ("n1", "t1")), wire(21, ("n1", "t2"), ("n11", "in"))], [var("v1", "suivants", scope="out")])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["suivants = [2.5, 3.5, 1, 1]"]
    assert "        const double elem_n1_t1 = flrt::at(const_f64_array_n10, i_n1);\n" in generated(d) or "flrt::at(" in generated(d)
    strict(d)


def test_boucle_cadencee_mal_cablee(tmp_path):
    def diagnostics(nodes, wires, variables=()):
        loop = timed("n1", 40, 40, 460, 220, nodes, wires)
        code, out = check(tmp_path, {"Main": ([loop], [], list(variables))})
        return code, out

    # Seule la période est obligatoire.
    code, out = diagnostics([], [])
    assert code == 1 and "La période de la boucle cadencée n'est pas câblée : reliez-y une durée en millisecondes." in out
    code, out = diagnostics([const("n2", "i32", 10, 40, 40)], [wire(1, ("n2", "out"), ("n1", "period"))])
    assert code == 0 and "aucune erreur" in out, out   # un entier y est converti
    # Chaque borne a son type.
    code, out = diagnostics(
        [const("n2", "string", "vite", 40, 40), const("n3", "bool", True, 40, 80), const("n4", "f64", 2, 40, 120), const("n5", "i32", 1, 40, 160)],
        [wire(1, ("n2", "out"), ("n1", "period")), wire(2, ("n3", "out"), ("n1", "count")), wire(3, ("n4", "out"), ("n1", "reset")), wire(4, ("n5", "out"), ("n1", "stop"))])
    assert code == 1
    for message in (
            "Types incompatibles sur la période de la boucle cadencée : attendu flottant (DBL), reçu chaîne.",
            "Types incompatibles sur le nombre de tours (N) de la boucle cadencée : attendu entier (I32), reçu booléen.",
            "Types incompatibles sur la remise à zéro de la boucle cadencée : attendu booléen, reçu flottant (DBL).",
            "Types incompatibles sur la condition d'arrêt de la boucle cadencée : attendu booléen, reçu entier (I32)."):
        assert message in out, out
    # Un nombre de tours flottant est arrondi.
    loop = timed("n1", 40, 40, 460, 220, [show("n2", 120, 30), const("n3", "f64", 0, 300, 60), const("n4", "f64", 2.4, 300, 100)],
                 [wire(1, ("n1", "i"), ("n2", "x")), wire(2, ("n3", "out"), ("n1", "period")), wire(3, ("n4", "out"), ("n1", "count"))])
    code, out, d = run_project(tmp_path, {"Main": ([loop], [])}, name="Arrondi")
    assert code == 0 and program_output(out) == ["0", "1"], out
    assert "if (cadence_n1.done(flrt::to_i32(2.4))) break;" in generated(d)
    # N nul ou négatif : le contenu s'exécute une fois, comme celui d'une boucle While.
    loop["frames"][0]["nodes"][2]["props"]["value"] = -3
    code, out, d = run_project(tmp_path, {"Main": ([loop], [])}, name="Negatif")
    assert code == 0 and program_output(out) == ["0"], out


# --- gestion d'erreur -----------------------------------------------------------------------------

def test_erreur_attrapee(tmp_path):
    """Une erreur interrompt « Essayer » là où elle est levée ; « En cas d'erreur » en lit le code et le
    message ; « Dans tous les cas » s'exécute ensuite, et le diagramme continue."""
    handler = frame([show("n30", 120, 40), show("n31", 120, 90)], [wire(30, ("n1", "code"), ("n30", "x")), wire(31, ("n1", "message"), ("n31", "x"))])
    tr = attempt("n1", 200, 40, 520, 220,
                 merge(say(10, "j'essaie", 20, 20), boom(14, 12, "tension hors limites", 20, 70), say(20, "jamais affiché", 300, 150)),
                 handler, merge(say(40, "dans tous les cas", 20, 40)))
    main = merge(say(2, "avant", 20, 40), ([tr], []), say(50, "après", 760, 40))
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    assert program_output(out) == ["avant", "j'essaie", "12", "tension hors limites", "dans tous les cas", "après"]
    cpp = generated(d)
    assert cpp.split("    // Gestion d'erreur [n1]\n")[1].split("\n    // Afficher [n51]")[0] == (
        "    std::exception_ptr pending_n1;   // l'erreur qui reprendra son chemin après « dans tous les cas »\n"
        "    try {\n"
        "        try {   // essayer\n"
        "            // Afficher [n11]\n"
        "            flrt::print(std::string(\"j'essaie\"));\n"
        "\n"
        "            // Lever une erreur [n16]\n"
        "            throw flrt::Error(12, std::string(\"tension hors limites\"), \"VI « Main », bloc n16\");\n"
        "\n"
        "            // Afficher [n21]\n"
        "            flrt::print(std::string(\"jamais affiché\"));\n"
        "        } catch (...) {   // en cas d'erreur\n"
        "            const flrt::Error error_n1 = flrt::current_error();\n"
        "\n"
        "            // Afficher [n30]\n"
        "            flrt::print(error_n1.code);\n"
        "\n"
        "            // Afficher [n31]\n"
        "            flrt::print(error_n1.message);\n"
        "        }\n"
        "    } catch (...) {\n"
        "        pending_n1 = std::current_exception();\n"
        "    }\n"
        "    {   // dans tous les cas\n"
        "        // Afficher [n41]\n"
        "        flrt::print(std::string(\"dans tous les cas\"));\n"
        "    }\n"
        "    if (pending_n1) std::rethrow_exception(pending_n1);\n")
    strict(d)

    # Sans erreur : « En cas d'erreur » ne s'exécute pas, « Dans tous les cas » si.
    tr = attempt("n1", 200, 40, 520, 220, merge(say(10, "j'essaie", 20, 20)), handler, merge(say(40, "dans tous les cas", 20, 40)))
    code, out, d = run_project(tmp_path, {"Main": merge(([tr], []), say(50, "après", 760, 40))}, name="Calme")
    assert code == 0 and program_output(out) == ["j'essaie", "dans tous les cas", "après"], out

    # Sans « Dans tous les cas » : un simple try / catch.
    tr = attempt("n1", 200, 40, 520, 220, merge(boom(14, 3, "court", 20, 70)), frame([show("n30", 120, 40)], [wire(30, ("n1", "code"), ("n30", "x"))]))
    code, out, d = run_project(tmp_path, {"Main": ([tr], [])}, name="Court")
    assert code == 0 and program_output(out) == ["3"], out
    assert body_of(generated(d)) == (
        "    // Gestion d'erreur [n1]\n"
        "    try {   // essayer\n"
        "        // Lever une erreur [n16]\n"
        "        throw flrt::Error(3, std::string(\"court\"), \"VI « Main », bloc n16\");\n"
        "    } catch (...) {   // en cas d'erreur\n"
        "        const flrt::Error error_n1 = flrt::current_error();\n"
        "\n"
        "        // Afficher [n30]\n"
        "        flrt::print(error_n1.code);\n"
        "    }\n"
        "}\n")
    strict(d)


def test_tunnels_d_une_gestion_d_erreur(tmp_path):
    """Un tunnel d'entrée se lit des trois cadres. Un tunnel de sortie reçoit sa valeur de « Essayer »,
    ou de « En cas d'erreur » quand une erreur est attrapée ; son type est leur type commun."""
    def program(limit):
        risky = struct("n3", "case", 20, 20, 200, 130, tunnels=[("t1", "in", 60)], frames=[
            merge(boom(4, 7, "trop grand", 20, 20)), frame([])])
        tr = attempt("n1", 200, 40, 520, 240, tunnels=[("t1", "in", 60), ("t2", "out", 60)], body=frame(
            [const("n8", "f64", limit, 20, 170), node("n9", "cmp.gt", 100, 170), risky, node("n10", "num.mul", 300, 60), const("n11", "f64", 2.5, 240, 100)],
            [wire(10, ("n1", "t1"), ("n9", "x")), wire(11, ("n8", "out"), ("n9", "y")), wire(12, ("n9", "out"), ("n3", "sel")),
             wire(13, ("n1", "t1"), ("n10", "x")), wire(14, ("n11", "out"), ("n10", "y")), wire(15, ("n10", "out"), ("n1", "t2"))]),
            handler=frame([node("n20", "num.neg", 120, 60), node("n21", "num.to_i32", 220, 60)],
                          [wire(20, ("n1", "t1"), ("n20", "x")), wire(21, ("n20", "out"), ("n21", "x")), wire(22, ("n21", "out"), ("n1", "t2"))]),
            last=frame([show("n30", 120, 60)], [wire(30, ("n1", "t1"), ("n30", "x"))]))
        return ([rd("n40", "v1", 20, 90), tr, wr("n41", "v2", 780, 90)], [wire(40, ("n40", "out"), ("n1", "t1")), wire(41, ("n1", "t2"), ("n41", "in"))],
                [var("v1", "x", "f64", "in", 4), var("v2", "résultat", scope="out")])

    code, out, d = run_project(tmp_path, {"Main": program(10)})
    assert code == 0, out
    assert program_output(out) == ["4", "résultat = 10"]          # 4 × 2,5
    cpp = generated(d)
    assert "    double tunnel_n1_t2{};   // tunnel de sortie\n" in cpp
    assert "            tunnel_n1_t2 = mul_n10;\n" in cpp and "            tunnel_n1_t2 = static_cast<double>(to_i32_n21);\n" in cpp
    strict(d)
    code, text, _ = run_exe(d, "--x=20")
    assert code == 0 and text.splitlines() == ["20", "résultat = -20"]   # l'erreur est attrapée : l'entier −20, converti

    code, out, d = run_project(tmp_path, {"Main": program(1)}, name="Erreur")
    assert code == 0 and program_output(out) == ["4", "résultat = -4"], out


def test_cadre_vide_l_erreur_poursuit_son_chemin(tmp_path):
    """Un cadre « En cas d'erreur » vide n'attrape rien : « Dans tous les cas » s'exécute, puis l'erreur
    reprend son chemin. Ici rien d'autre ne l'attrape : le programme s'arrête en l'affichant."""
    tr = attempt("n1", 200, 40, 520, 220, merge(boom(14, 5, "alimentation muette", 20, 70)), None, merge(say(40, "je coupe l'alimentation", 20, 40)))
    main = merge(([tr], []), say(50, "après", 760, 40), ([wr("n60", "v1", 760, 100), const("n61", "i32", 1, 700, 100)], [wire(60, ("n61", "out"), ("n60", "in"))]))
    code, out, d = run_project(tmp_path, {"Main": (main[0], main[1], [var("v1", "fait", scope="out")])})
    assert code == 1, out
    assert program_output(out)[:2] == ["je coupe l'alimentation", "Erreur 5 : alimentation muette (VI « Main », bloc n16)"]
    assert "après" not in out and "fait =" not in out
    assert body_of(generated(d)).startswith(
        "    // Gestion d'erreur [n1]\n"
        "    std::exception_ptr pending_n1;   // l'erreur qui reprendra son chemin après « dans tous les cas »\n"
        "    try {   // essayer\n"
        "        // Lever une erreur [n16]\n"
        "        throw flrt::Error(5, std::string(\"alimentation muette\"), \"VI « Main », bloc n16\");\n"
        "    } catch (...) {\n"
        "        pending_n1 = std::current_exception();\n"
        "    }\n"
        "    {   // dans tous les cas\n"
        "        // Afficher [n41]\n"
        "        flrt::print(std::string(\"je coupe l'alimentation\"));\n"
        "    }\n"
        "    if (pending_n1) std::rethrow_exception(pending_n1);\n"
        "\n")
    strict(d)
    # Le programme écrit l'erreur sur sa sortie d'erreur, et rend le code 1.
    code, text, err = run_exe(d)
    assert code == 1 and text == "je coupe l'alimentation\n" and err == "Erreur 5 : alimentation muette (VI « Main », bloc n16)\n"

    # Ni l'un ni l'autre : la structure n'attrape rien, et le dit.
    tr = attempt("n1", 200, 40, 520, 220, merge(boom(14, 5, "alimentation muette", 20, 70)))
    code, out, d = run_project(tmp_path, {"Main": ([tr], [])}, name="Rien")
    assert code == 1 and "Cette gestion d'erreur n'attrape rien : ses cadres « En cas d'erreur » et « Dans tous les cas » sont vides." in out
    assert body_of(generated(d)).startswith("    // Gestion d'erreur [n1]\n    {   // essayer\n")
    # Un commentaire n'est pas un contenu.
    tr["frames"][1]["nodes"].append(node("n70", "comment", 20, 20, text="à faire"))
    code, out, d = run_project(tmp_path, {"Main": ([tr], [])}, name="Note")
    assert code == 1 and "n'attrape rien" in out
    # « Essayer » vide : rien ne peut y échouer. Il reste ce qui se fait dans tous les cas.
    tr = attempt("n1", 200, 40, 520, 220, frame([]), merge(say(30, "inutile", 20, 40)), merge(say(40, "toujours", 20, 40)))
    code, out, d = run_project(tmp_path, {"Main": ([tr], [])}, name="Vide")
    assert code == 0 and program_output(out) == ["toujours"], out
    assert "Le cadre « Essayer » de cette gestion d'erreur est vide : aucune erreur ne peut y être levée." in out
    assert body_of(generated(d)) == (
        "    // Gestion d'erreur [n1]\n"
        "    {   // dans tous les cas\n"
        "        // Afficher [n41]\n"
        "        flrt::print(std::string(\"toujours\"));\n"
        "    }\n"
        "}\n")
    strict(d)


def test_relancer(tmp_path):
    """La borne « relancer » : vraie à la fin de « En cas d'erreur », l'erreur reprend son chemin vers la
    gestion d'erreur qui entoure celle-ci. Ici seule l'erreur 2 est relancée."""
    def inner(code_value):
        handler = merge(say(30, "attrapée dedans", 20, 20),
                        ([const("n34", "i32", 2, 20, 80), node("n35", "cmp.eq", 120, 80)],
                         [wire(34, ("n2", "code"), ("n35", "x")), wire(35, ("n34", "out"), ("n35", "y")), wire(36, ("n35", "out"), ("n2", "rethrow"))]))
        return attempt("n2", 20, 20, 460, 200, merge(boom(14, code_value, "échec", 20, 70)), handler, merge(say(40, "nettoyage", 20, 40)))

    def program(code_value):
        outer = attempt("n1", 40, 40, 560, 300, frame([inner(code_value)]), frame([show("n50", 120, 40)], [wire(50, ("n1", "code"), ("n50", "x"))]))
        return merge(([outer], []), say(60, "suite", 660, 40))

    code, out, d = run_project(tmp_path, {"Main": program(1)})
    assert code == 0 and program_output(out) == ["attrapée dedans", "nettoyage", "suite"], out
    assert "                if (eq_n35) throw;\n" in generated(d)
    strict(d)
    code, out, d = run_project(tmp_path, {"Main": program(2)}, name="Relance")
    assert code == 0 and program_output(out) == ["attrapée dedans", "nettoyage", "2", "suite"], out

    # Toujours relancer : journaliser, puis laisser passer. Faux : l'erreur s'arrête là, sans rien faire.
    for value, expected, line in ((True, 1, "        throw;\n"), (False, 0, "        // rien à faire : l'erreur s'arrête ici\n")):
        tr = attempt("n1", 40, 40, 460, 200, merge(boom(14, 9, "échec", 20, 70)),
                     frame([const("n30", "bool", value, 120, 60)], [wire(30, ("n30", "out"), ("n1", "rethrow"))]))
        code, out, d = run_project(tmp_path, {"Main": merge(([tr], []), say(60, "suite", 560, 40))}, name="Toujours" if value else "Jamais")
        assert code == expected, out
        assert line in generated(d)
        assert ("suite" in program_output(out)) == (not value)
        strict(d)


def test_erreur_levee_dans_un_sous_vi_et_dans_une_boucle(tmp_path):
    """Une erreur remonte de VI en VI, et sort des boucles : ce qui a été écrit avant elle reste écrit."""
    sub = merge(([rd("n1", "v1", 20, 40), const("n2", "f64", 3, 20, 90), node("n3", "cmp.ge", 120, 60), node("n4", "err.raise_if", 240, 60),
                  const("n5", "i32", 44, 120, 120), const("n6", "string", "limite atteinte", 120, 160), wr("n7", "v2", 420, 40)],
                 [wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "si")),
                  wire(4, ("n5", "out"), ("n4", "code")), wire(5, ("n6", "out"), ("n4", "message")), wire(6, ("n1", "out"), ("n7", "in"))]))
    loop = struct("n2", "for", 20, 20, 400, 160, frames=[frame(
        [node("n3", "subvi", 60, 40, vi="Verifier"), wr("n4", "v1", 220, 40), show("n5", 220, 90)],
        [wire(10, ("n2", "i"), ("n3", "v1")), wire(11, ("n3", "v2"), ("n4", "in")), wire(12, ("n3", "v2"), ("n5", "x"))])])
    tr = attempt("n1", 120, 40, 520, 260, frame([loop, const("n6", "i32", 10, 20, 200)], [wire(13, ("n6", "out"), ("n2", "n"))]),
                 frame([show("n30", 120, 40), show("n31", 120, 90)], [wire(30, ("n1", "code"), ("n30", "x")), wire(31, ("n1", "message"), ("n31", "x"))]))
    main = ([tr, rd("n40", "v1", 700, 60), wr("n41", "v2", 800, 60)], [wire(40, ("n40", "out"), ("n41", "in"))],
            [var("v1", "dernier", "f64"), var("v2", "dernier vérifié", scope="out")])
    vis = {"Main": main, "Verifier": (sub[0], sub[1], [var("v1", "x", "f64", "in"), var("v2", "vu", scope="out")])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["0", "1", "2", "44", "limite atteinte", "dernier vérifié = 2"]
    assert "if (ge_n3) throw flrt::Error(44, std::string(\"limite atteinte\"), \"VI « Verifier », bloc n4\");" in generated(d, "vi_Verifier.cpp")
    strict(d)


def test_erreur_dans_le_cadre_dans_tous_les_cas(tmp_path):
    """Une erreur levée dans « Dans tous les cas » remplace celle qui attendait de reprendre son chemin."""
    inner = attempt("n2", 20, 20, 460, 200, merge(boom(14, 1, "première", 20, 70)), None, merge(boom(24, 2, "seconde", 20, 70)))
    outer = attempt("n1", 40, 40, 560, 300, frame([inner]),
                    frame([show("n50", 120, 40), show("n51", 120, 90)], [wire(50, ("n1", "code"), ("n50", "x")), wire(51, ("n1", "message"), ("n51", "x"))]))
    code, out, d = run_project(tmp_path, {"Main": ([outer], [])})
    assert code == 0 and program_output(out) == ["2", "seconde"], out
    strict(d)


def test_erreur_d_un_bloc_cpp(tmp_path):
    """Un bloc C++ du projet lève ses erreurs comme le diagramme : flrt::Error, avec $HERE pour dire d'où ; $ICI, son nom d'avant,
    vaut toujours, et un bloc dont une entrée s'appelle HERE la garde. Toute autre exception C++ est attrapée de même, avec le
    code -1 et son propre message."""
    lib = {"format": 1, "library": "banc", "blocks": [
        {"id": "banc.lire", "name": "Lire la tension", "category": "Banc", "inputs": [{"id": "voie", "name": "voie", "type": "i32"}],
         "outputs": [{"id": "out", "name": "tension", "type": "f64"}], "code": ["$out = banc::lire($voie, $HERE);"], "includes": ["\"banc.h\""]},
        {"id": "banc.lire_avant", "name": "Lire la tension", "category": "Banc", "inputs": [{"id": "voie", "name": "voie", "type": "i32"}],
         "outputs": [{"id": "out", "name": "tension", "type": "f64"}], "code": ["$out = banc::lire($voie, $ICI);"], "includes": ["\"banc.h\""]},
        {"id": "banc.lire_ici", "name": "Lire la tension", "category": "Banc", "inputs": [{"id": "HERE", "name": "ici", "type": "i32"}],
         "outputs": [{"id": "out", "name": "tension", "type": "f64"}], "code": ["$out = banc::lire($HERE, $ICI);"], "includes": ["\"banc.h\""]},
        {"id": "banc.casse", "name": "Casser", "category": "Banc", "inputs": [{"id": "x", "name": "x", "type": "i32"}],
         "outputs": [{"id": "out", "name": "y", "type": "i32"}], "expr": "banc::casse($x)", "includes": ["\"banc.h\""]},
    ]}
    header = ("#pragma once\n#include <stdexcept>\n#include <string>\n#include \"fl_runtime.h\"\nnamespace banc {\n"
              "inline double lire(int voie, const std::string& ici) { if (voie > 3) throw flrt::Error(100 + voie, \"voie inconnue\", ici); return voie * 1.5; }\n"
              "inline int casse(int x) { if (x > 0) throw std::out_of_range(\"indice hors de la table\"); return x; }\n}\n")

    def program(block, pin, value):
        tr = attempt("n1", 40, 40, 520, 220, tunnels=[("t1", "out", 60)],
                     body=frame([const("n2", "i32", value, 20, 60), node("n3", block, 120, 60)], [wire(1, ("n2", "out"), ("n3", pin)), wire(2, ("n3", "out"), ("n1", "t1"))]),
                     handler=frame([show("n30", 120, 40), show("n31", 120, 90), const("n32", "i32", -1, 300, 60)],
                                   [wire(30, ("n1", "code"), ("n30", "x")), wire(31, ("n1", "message"), ("n31", "x")), wire(32, ("n32", "out"), ("n1", "t1"))]))
        return ([tr, show("n40", 640, 90)], [wire(40, ("n1", "t1"), ("n40", "x"))])

    blocs = {"banc.blocks.json": lib, "banc.h": header}
    code, out, d = run_project(tmp_path, {"Main": program("banc.lire", "voie", 2)}, blocs=blocs)
    assert code == 0 and program_output(out) == ["3"], out
    assert "banc::lire(2, \"VI « Main », bloc n3\");" in generated(d)
    for bloc, entree in (("banc.lire_avant", "voie"), ("banc.lire_ici", "HERE")):
        code, out, d = run_project(tmp_path, {"Main": program(bloc, entree, 2)}, blocs=blocs, name=bloc[5:])
        assert code == 0 and program_output(out) == ["3"] and "banc::lire(2, \"VI « Main », bloc n3\");" in generated(d), out
    code, out, d = run_project(tmp_path, {"Main": program("banc.lire", "voie", 7)}, blocs=blocs, name="Voie")
    assert code == 0 and program_output(out) == ["107", "voie inconnue", "-1"], out
    code, out, d = run_project(tmp_path, {"Main": program("banc.casse", "x", 1)}, blocs=blocs, name="Autre")
    assert code == 0 and program_output(out) == ["-1", "indice hors de la table", "-1"], out
    # La même, sans rien pour l'attraper : le programme la montre comme une erreur du diagramme.
    code, out, d = run_project(tmp_path, {"Main": ([const("n2", "i32", 1, 20, 60), node("n3", "banc.casse", 120, 60)], [wire(1, ("n2", "out"), ("n3", "x"))])}, blocs=blocs, name="Libre")
    assert code == 1 and program_output(out) == ["Erreur -1 : indice hors de la table"], out


def test_erreur_non_attrapee(tmp_path):
    """Sans gestion d'erreur : le message, d'où vient l'erreur, et le code de sortie 1. Les sorties du VI
    principal ne s'affichent pas. Une option invalide garde son code 2."""
    main = merge(say(2, "avant", 20, 40), boom(10, -8, "", 20, 100),
                 ([const("n20", "i32", 1, 400, 40), wr("n21", "v1", 480, 40)], [wire(20, ("n20", "out"), ("n21", "in"))]))
    code, out, d = run_project(tmp_path, {"Main": (main[0], main[1], [var("v1", "fait", scope="out"), var("v2", "x", "i32", "in", 0)])})
    assert code == 1, out
    assert program_output(out)[:2] == ["avant", "Erreur -8 (VI « Main », bloc n12)"]   # sans message : le code seul
    assert "fait =" not in out
    assert ("    try {\n"
            "        vi_Main(x, fait);\n"
            "    } catch (...) {\n"
            "        return flrt::uncaught_error();") in generated(d, "main.cpp")
    strict(d)
    code, text, err = run_exe(d, "--x=douze")
    assert code == 2 and "entier 32 bits attendu" in err and "avant" not in text


def test_gestion_d_erreur_mal_cablee(tmp_path):
    def diagnostics(tr, extra=((), ())):
        return check(tmp_path, {"Main": ([tr, *extra[0]], list(extra[1]))})

    # Le code et le message de l'erreur, comme la borne « relancer », n'existent que dans « En cas d'erreur ».
    tr = attempt("n1", 40, 40, 520, 220,
                 frame([show("n2", 120, 40), const("n3", "bool", True, 120, 100)], [wire(1, ("n1", "message"), ("n2", "x")), wire(2, ("n3", "out"), ("n1", "rethrow"))]),
                 None, frame([show("n4", 120, 40)], [wire(3, ("n1", "code"), ("n4", "x"))]))
    code, out = diagnostics(tr)
    assert code == 1
    assert out.count("Le code et le message d'une erreur ne se lisent que dans le cadre « En cas d'erreur » de la gestion d'erreur.") == 2
    assert "La borne « relancer » de la gestion d'erreur ne se câble que dans le cadre « En cas d'erreur »." in out
    tr = attempt("n1", 40, 40, 520, 220, merge(boom(14, 1, "x", 20, 70)), frame([const("n3", "i32", 1, 120, 100)], [wire(2, ("n3", "out"), ("n1", "rethrow"))]))
    code, out = diagnostics(tr)
    assert code == 1 and "La borne « relancer » de la gestion d'erreur doit recevoir un booléen (reçu entier (I32))." in out

    # Tunnel de sortie : câblé dans « Essayer », et dans « En cas d'erreur » dès que ce cadre attrape.
    def with_tunnel(body, handler=None, last=None):
        tr = attempt("n1", 40, 40, 520, 220, body, handler, last, tunnels=[("t1", "out", 60)])
        return diagnostics(tr, ([show("n90", 640, 60)], [wire(90, ("n1", "t1"), ("n90", "x"))]))

    one = lambda k, typ="i32", value=1: ([const(f"n{k}", typ, value, 40, 40)], [wire(k, (f"n{k}", "out"), ("n1", "t1"))])
    code, out = with_tunnel(merge(one(2)))
    assert code == 0, out
    code, out = with_tunnel(merge(one(2)), merge(say(30, "oups", 20, 100)))
    assert code == 1 and ("Un tunnel de sortie de la gestion d'erreur doit être câblé aussi dans le cadre « En cas d'erreur » : c'est la valeur "
                          "qu'il donne quand une erreur est attrapée.") in out
    code, out = with_tunnel(frame([]), merge(one(3)))
    assert code == 1 and "Un tunnel de sortie de la gestion d'erreur doit être câblé dans le cadre « Essayer »." in out
    code, out = with_tunnel(merge(one(2)), None, merge(one(4)))
    assert code == 1 and "Un tunnel de sortie de la gestion d'erreur ne se câble pas dans le cadre « Dans tous les cas »" in out
    code, out = with_tunnel(merge(one(2)), merge(one(3, "string", "rien")))
    assert code == 1 and ("Types incompatibles sur un tunnel de sortie de la gestion d'erreur : entier (I32) dans le cadre « Essayer », "
                          "chaîne dans le cadre « En cas d'erreur ».") in out
    code, out = with_tunnel(merge(one(2)), merge(one(3, "f64", 0.5)))
    assert code == 0, out   # entier et flottant : flottant

    # Un fil ne relie pas deux cadres ; un registre ou un tunnel indexé n'y ont pas leur place.
    tr = attempt("n1", 40, 40, 520, 220, frame([const("n2", "i32", 1, 40, 40)]), frame([show("n3", 120, 40)], [wire(1, ("n2", "out"), ("n3", "x"))]),
                 tunnels=[("t1", "shift", 60), ("t2", "in", 90, "index")])
    code, out = diagnostics(tr)
    assert code == 1
    assert "Fil relié à un bloc situé dans un autre cadre" in out
    assert "Un registre à décalage n'a de sens que sur une boucle." in out
    assert "Un tunnel de la gestion d'erreur est indexé : l'indexation n'a de sens que sur une boucle." in out
    # Trois cadres, ni plus ni moins : il en manque, ils sont complétés ; il y en a trop, le VI est refusé.
    short = struct("n1", "try", 40, 40, 300, 160, frames=[merge(say(2, "seul", 20, 40))])
    code, out, d = run_project(tmp_path, {"Main": ([short], [])}, name="Court")
    assert code == 0 and program_output(out) == ["seul"], out
    long = struct("n1", "try", 40, 40, 300, 160, frames=[frame([])] * 4)
    code, out = check(tmp_path, {"Main": ([long], [])}, name="Long")
    assert "la structure n1 a trop de cadres" in out and "0 VI" in out


def test_ecritures_sures_et_valeur_lue_avant(tmp_path):
    """Une écriture placée dans « Essayer » peut ne pas avoir lieu : la sortie part de sa valeur initiale.
    Dans « Dans tous les cas », elle a lieu à coup sûr. Et un fil garde la valeur lue avant la structure,
    quoi que ses cadres écrivent ensuite."""
    tr = attempt("n1", 200, 40, 520, 220, tunnels=[("t1", "in", 60)],
                 body=merge(([const("n2", "i32", 5, 20, 20), wr("n3", "v1", 100, 20), const("n4", "i32", 50, 20, 60), wr("n5", "v3", 100, 60)],
                             [wire(1, ("n2", "out"), ("n3", "in")), wire(2, ("n4", "out"), ("n5", "in"))]), boom(14, 1, "stop", 20, 110)),
                 handler=frame([show("n30", 120, 40)], [wire(30, ("n1", "t1"), ("n30", "x"))]),
                 last=frame([const("n40", "i32", 7, 20, 40), wr("n41", "v2", 100, 40)], [wire(40, ("n40", "out"), ("n41", "in"))]))
    main = ([rd("n50", "v3", 20, 90), tr], [wire(50, ("n50", "out"), ("n1", "t1"))],
            [var("v1", "essayé", "i32", "out", -1), var("v2", "toujours", "i32", "out", -1), var("v3", "état", "i32", "local", 3)])
    code, out, d = run_project(tmp_path, {"Main": main})
    assert code == 0, out
    # « En cas d'erreur » affiche la valeur lue avant la structure (3), pas celle qu'« Essayer » a écrite (50).
    assert program_output(out) == ["3", "essayé = 5", "toujours = 7"]
    cpp = generated(d)
    assert "    // Valeur initiale des sorties\n    essaye = -1;\n\n" in cpp and "toujours = -1;" not in cpp
    assert "    const int32_t etat_n50 = etat;\n" in cpp
    strict(d)


def test_formats_6_et_7(tmp_path):
    """Un VI n'est au format 7 que s'il contient une boucle cadencée ou une gestion d'erreur ; les blocs
    « Lever une erreur » sont des blocs de bibliothèque, qui ne changent pas le format."""
    from harness import Server
    vis = {
        "Cadence": ([timed("n1", 40, 40, 300, 180, [const("n2", "f64", 0, 40, 40), const("n3", "i32", 1, 40, 80)],
                           [wire(1, ("n2", "out"), ("n1", "period")), wire(2, ("n3", "out"), ("n1", "count"))])], []),
        "Essai": ([attempt("n1", 40, 40, 300, 180, merge(say(2, "essai", 20, 40)), merge(say(6, "erreur", 20, 40)))], []),
        "Leve": merge(boom(2, 1, "sans structure", 20, 40)),
    }
    make_project(str(tmp_path), vis, main="Essai")
    with Server(workspace=str(tmp_path)) as srv:
        formats = {}
        for name in vis:
            code, data = srv.get(f"/api/vi?project=P&vi={name}")
            assert code == 200, data
            assert srv.post("/api/vi/save", {"project": "P", "vi": name, "data": data})[0] == 200
            with open(os.path.join(str(tmp_path), "P", name + ".vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            formats[name] = saved["format"]
            if name == "Essai":
                assert len(saved["diagram"]["nodes"][0]["frames"]) == 3
        assert formats == {"Cadence": 7, "Essai": 7, "Leve": 1}
        # Les bornes propres à ces structures ne peuvent pas servir d'identifiants de tunnel.
        bad = {"format": 7, "diagram": {"nodes": [struct("n1", "timed", 40, 40, 300, 180, tunnels=[("period", "in", 40)], frames=[frame([])])], "wires": []}}
        code, data = srv.post("/api/vi/save", {"project": "P", "vi": "Cadence", "data": bad})
        assert code == 400 and "identifiant de tunnel réservé : period" in data["error"]
