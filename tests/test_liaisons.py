"""Les liaisons dans les VI (0.35) : la famille Liaisons, ses trois types (liaison, écoute, socket UDP), le
code généré et son programme, contre le système lui-même : TCP et UDP sur l'interface locale, pipes nommés,
programmes lancés, port série par un pseudo-terminal.

Les blocs sans fil entre eux s'exécutent de gauche à droite : suite() place les nœuds dans l'ordre où on les
lui donne, et cet ordre est celui du programme.

    python3 -m pytest tests/test_liaisons.py
"""
import json
import os
import pty
import select
import subprocess
import sys
import termios
import threading
import time
import tty

import pytest

from harness import ROOT, Server
from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_synchro import task
from test_time_errors import attempt, frame
from test_variables import const, rd, show, var, wr

posix = pytest.mark.skipif(os.name == "nt", reason="sort, cat, printf et les pseudo-terminaux : Linux et macOS")

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    CATALOGUE = {b["id"]: b for b in json.load(_f)["blocks"]}


def K(nid, value):
    """Une constante, du type de sa valeur."""
    typ = "bool" if isinstance(value, bool) else "i32" if isinstance(value, int) else "f64" if isinstance(value, float) else "string"
    return const(nid, typ, value, 0, 0)


def suite(*nodes):
    """Les nœuds, placés de gauche à droite dans l'ordre donné : c'est l'ordre où ils s'exécutent, pourvu que
    chaque fil aille d'un nœud vers un nœud donné après lui."""
    for i, n in enumerate(nodes):
        n["x"], n["y"] = 40 + 120 * i, 40 + 50 * (i % 5)
    return list(nodes)


def fils(*links):
    """(source, broche) -> (destination, broche), pour chaque fil."""
    return [wire(i, src, dst) for i, (src, dst) in enumerate(links)]


def sorties(*names):
    """Des variables de sortie v1, v2… : le programme les affiche à la fin, dans cet ordre."""
    return [var(f"v{i + 1}", name, scope="out") for i, name in enumerate(names)]


def vers(k, source):
    """L'écriture de la sortie vk, et le fil qui l'alimente."""
    return wr(f"sortie{k}", f"v{k}", 0, 0), ((source), (f"sortie{k}", "in"))


def projet(tmp_path, nodes, links, variables=(), name="P", **vis):
    main = (nodes, fils(*links), list(variables))
    return make_project(str(tmp_path), dict({"Main": main}, **vis), name=name)


def lance(d, *args, timeout=60):
    code, out = cli("run", d, *(["--", *args] if args else []))
    assert code == 0, out
    return program_output(out), out


# --- TCP : un serveur dans une tâche, un client qui demande ------------------------------------------------

def echo_tcp():
    """Le VI écoute un port libre ; une tâche y attend un client, lit sa ligne et la renvoie en majuscules ;
    le VI s'y connecte, demande, et dit ce qu'est sa liaison."""
    serveur = task("s1", 260, 20, 760, 200, [
        const("s2", "i32", 5000, 20, 90),
        node("s3", "link.accept", 110, 40),
        node("s4", "link.read_line", 280, 40),
        node("s5", "str.upper", 440, 100),
        node("s6", "link.write_line", 540, 40),
        node("s7", "link.close", 680, 40),
    ], [
        wire("s1", ("s1", "t1"), ("s3", "listener")), wire("s2", ("s2", "out"), ("s3", "timeout")),
        wire("s3", ("s3", "client"), ("s4", "link")), wire("s4", ("s4", "line"), ("s5", "s")),
        wire("s5", ("s4", "out"), ("s6", "link")), wire("s6", ("s5", "out"), ("s6", "line")),
        wire("s7", ("s6", "out"), ("s7", "link")),
    ], tunnels=[("t1", "in", 50)])
    return ([
        node("n1", "link.tcp_listen", 40, 40),
        serveur,
        node("n2", "link.tcp_connect", 260, 300),
        const("n3", "string", "bonjour", 260, 380),
        node("n4", "link.query", 440, 300),
        node("n7", "link.info", 600, 300),
        wr("n5", "v1", 640, 400), wr("n8", "v2", 760, 400),
        node("n6", "link.close", 780, 300),
        node("n9", "link.listener_close", 1100, 40),
    ], [
        wire(1, ("n1", "out"), ("s1", "t1")), wire(2, ("n1", "actual"), ("n2", "port")),
        wire(3, ("n2", "out"), ("n4", "link")), wire(4, ("n3", "out"), ("n4", "question")),
        wire(5, ("n4", "answer"), ("n5", "in")), wire(6, ("n4", "out"), ("n7", "link")),
        wire(7, ("n7", "kind"), ("n8", "in")), wire(8, ("n7", "out"), ("n6", "link")), wire(9, ("n1", "out"), ("n9", "listener")),
    ], sorties("réponse", "nature"))


def test_tcp_un_serveur_dans_une_tache(tmp_path):
    d = make_project(str(tmp_path), {"Main": echo_tcp()})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["réponse = BONJOUR", "nature = connexion TCP"], out
    # Le projet généré amène les liaisons : leurs fichiers, la source compilée à part, ses bibliothèques.
    gen = os.path.join(d, "build", "gen")
    for name in ("fl_link.h", "link_transport.h", "link_transport.cpp", "fl_bytes.h", "fl_sync.h"):
        assert os.path.exists(os.path.join(gen, name)), name
    assert " -c gen/link_transport.cpp -o obj/release/link_transport.o" in out, out
    cmake = generated(d, "CMakeLists.txt")
    assert "link_transport.cpp" in cmake and "target_link_libraries(P PRIVATE ws2_32 advapi32)\nendif()\n" in cmake and "Threads::Threads" in cmake
    cpp = generated(d)
    assert '#include "fl_link.h"\n' in cpp
    assert '    tcp_listen_n1_out = flrt::link_tcp_listen(0, std::string("127.0.0.1"), tcp_listen_n1_actual, "VI « Main », bloc n1");\n' in cpp
    assert "flrt::link_query(tcp_connect_n2, std::string(\"bonjour\"), std::string(\"lf\"), 3000, query_n4_answer, query_n4_closed," in cpp
    strict(d)


def test_un_projet_sans_liaison_n_amene_rien(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": ([const("c", "string", "rien", 0, 0), show("p", 150, 0)], [wire(1, ("c", "out"), ("p", "x"))])})
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    assert not any(os.path.exists(os.path.join(gen, n)) for n in ("fl_link.h", "link_transport.h", "link_transport.cpp"))
    assert "ws2_32" not in generated(d, "CMakeLists.txt") and "link_transport" not in out
    # Les octets, eux, sont de tous les projets : un en-tête sans rien à compiler à part.
    assert os.path.exists(os.path.join(gen, "fl_bytes.h"))


# --- délais, lectures, fermeture --------------------------------------------------------------------------

def test_delais_lectures_et_fermeture(tmp_path):
    """Sans tâche : le VI se connecte à sa propre écoute et tient les deux bouts. Un délai dépassé n'est pas
    une erreur, et ne perd rien ; « fermée ? » dit que l'autre bout a fermé ; fermer ferme toutes les copies."""
    nodes = suite(
        node("ec", "link.tcp_listen"), node("cl", "link.tcp_connect"),
        K("k2", 2000), node("ac", "link.accept"),
        K("k1", 100), node("r1", "link.read_line"),                       # rien n'est encore arrivé
        K("m1", "mesure 12"), node("w1", "link.write_line"),
        node("r2", "link.read_line"),
        K("m2", "abc>def"), node("w2", "link.write"),
        K("k3", 3), node("r3", "link.read_exact"),                        # « abc »
        K("ma", ">"), node("r5", "link.read_until", keep=True),           # « > »
        node("pe", "link.pending"),                                        # « def » attend
        node("di", "link.discard"), node("p2", "link.pending"),
        node("fs", "link.close"),                                          # le côté serveur ferme
        node("r4", "link.read"),                                           # fermée ? vrai
        node("o1", "link.is_open"),
        node("fc", "link.close"),
        node("o2", "link.is_open"),
    )
    variables = sorties("sans rien", "fermée trop tôt", "ligne", "à temps", "octets", "marque", "en attente", "après vidage",
                        "reçu à la fin", "fin", "encore ouverte", "après fermeture")
    ecritures = [vers(1, ("r1", "timedout")), vers(2, ("r1", "closed")), vers(3, ("r2", "line")), vers(4, ("r2", "timedout")),
                 vers(5, ("r3", "data")), vers(6, ("r5", "data")), vers(7, ("pe", "count")), vers(8, ("p2", "count")),
                 vers(9, ("r4", "data")), vers(10, ("r4", "closed")), vers(11, ("o1", "open")), vers(12, ("o2", "open"))]
    for i, (n, _) in enumerate(ecritures):
        n["x"], n["y"] = 3200 + 20 * i, 400
    links = [
        (("ec", "actual"), ("cl", "port")), (("ec", "out"), ("ac", "listener")), (("k2", "out"), ("ac", "timeout")),
        (("cl", "out"), ("r1", "link")), (("k1", "out"), ("r1", "timeout")),
        (("ac", "client"), ("w1", "link")), (("m1", "out"), ("w1", "line")),
        (("r1", "out"), ("r2", "link")), (("k2", "out"), ("r2", "timeout")),
        (("w1", "out"), ("w2", "link")), (("m2", "out"), ("w2", "data")),
        (("r2", "out"), ("r3", "link")), (("k3", "out"), ("r3", "count")), (("k2", "out"), ("r3", "timeout")),
        (("r3", "out"), ("r5", "link")), (("ma", "out"), ("r5", "mark")), (("k2", "out"), ("r5", "timeout")),
        (("r5", "out"), ("pe", "link")), (("pe", "out"), ("di", "link")), (("di", "out"), ("p2", "link")),
        (("w2", "out"), ("fs", "link")),
        (("p2", "out"), ("r4", "link")), (("k2", "out"), ("r4", "timeout")),
        (("r4", "out"), ("o1", "link")), (("o1", "out"), ("fc", "link")), (("o1", "out"), ("o2", "link")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links, variables)
    lignes, out = lance(d)
    assert lignes == ["sans rien = true", "fermée trop tôt = false", "ligne = mesure 12", "à temps = false", "octets = abc", "marque = >",
                      "en attente = 3", "après vidage = 0", "reçu à la fin = ", "fin = true", "encore ouverte = true",
                      "après fermeture = false"], out
    strict(d)


# --- programmes lancés --------------------------------------------------------------------------------------

@posix
def test_programme_lance_on_lui_parle_et_on_l_ecoute(tmp_path):
    """« sort » : trois lignes écrites sur son entrée, « Finir l'émission » la ferme, il rend les lignes
    triées puis ferme sa sortie ; son code de sortie est 0."""
    nodes = suite(
        K("c", "sort"), node("p", "link.process_start"),
        K("t", "poire\npomme\nabricot\n"), node("w", "link.write"),
        node("f", "link.finish"),
        node("r1", "link.read_line"), node("r2", "link.read_line"), node("r3", "link.read_line"), node("r4", "link.read_line"),
        node("pw", "link.process_wait"), node("in", "link.info"), node("cl", "link.close"),
    )
    ecritures = [vers(1, ("r1", "line")), vers(2, ("r2", "line")), vers(3, ("r3", "line")), vers(4, ("r4", "closed")),
                 vers(5, ("pw", "code")), vers(6, ("pw", "timedout")), vers(7, ("in", "kind")), vers(8, ("in", "name"))]
    links = [
        (("c", "out"), ("p", "command")), (("p", "out"), ("w", "link")), (("t", "out"), ("w", "data")), (("w", "out"), ("f", "link")),
        (("f", "out"), ("r1", "link")), (("r1", "out"), ("r2", "link")), (("r2", "out"), ("r3", "link")), (("r3", "out"), ("r4", "link")),
        (("r4", "out"), ("pw", "link")), (("pw", "out"), ("in", "link")), (("in", "out"), ("cl", "link")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links,
               sorties("premier", "deuxième", "troisième", "fini", "code", "tourne encore", "nature", "nom"))
    lignes, out = lance(d)
    assert lignes == ["premier = abricot", "deuxième = poire", "troisième = pomme", "fini = true", "code = 0", "tourne encore = false",
                      "nature = programme", "nom = le programme « sort »"], out
    # Sans tâche ni arrière-plan, le programme n'emporte pas les fils d'exécution.
    assert "FLRT_TASKS" not in generated(d) and "-pthread" not in out
    strict(d)


@posix
def test_programme_lance_arrete(tmp_path):
    """Un programme qui ne finit pas : « Attendre la fin du programme » dit qu'il tourne encore, « Arrêter le
    programme » l'arrête, et son code de sortie n'est pas 0."""
    nodes = suite(
        K("c", "sleep 30"), node("p", "link.process_start"),
        K("k1", 100), node("w1", "link.process_wait"),
        node("st", "link.process_stop"),
        K("k2", 5000), node("w2", "link.process_wait"),
        node("cl", "link.close"),
    )
    ecritures = [vers(1, ("w1", "timedout")), vers(2, ("w2", "timedout")), vers(3, ("w2", "code"))]
    links = [
        (("c", "out"), ("p", "command")), (("p", "out"), ("w1", "link")), (("k1", "out"), ("w1", "timeout")),
        (("w1", "out"), ("st", "link")), (("st", "out"), ("w2", "link")), (("k2", "out"), ("w2", "timeout")), (("w2", "out"), ("cl", "link")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links, sorties("tourne encore", "toujours", "code"))
    t0 = time.time()
    lignes, out = lance(d)
    assert lignes[:2] == ["tourne encore = true", "toujours = false"] and lignes[2] != "code = 0", out
    exe = os.path.join(d, "build", "bin", "P")
    t0 = time.time()
    assert subprocess.run([exe], capture_output=True, text=True, timeout=30).returncode == 0
    assert time.time() - t0 < 5   # il n'a pas attendu les trente secondes


def lire_la_file(nid, x, y):
    """Une boucle While qui retire de la file (tunnel t1) jusqu'à ce qu'elle soit fermée et vide ; ce qu'elle
    a retiré sort en tableau par t2 (le dernier élément, celui de la file fermée, est vide)."""
    return struct(nid, "while", x, y, 300, 160, tunnels=[("t1", "in", 40), ("t2", "out", 80, "index")], frames=[([
        node(nid + "t", "sync.queue_take", 100, 40),
    ], [
        wire(nid + "1", (nid, "t1"), (nid + "t", "queue")), wire(nid + "2", (nid + "t", "value"), (nid, "t2")),
        wire(nid + "3", (nid + "t", "closed"), (nid, "stop")),
    ])])


@posix
def test_recevoir_dans_une_file(tmp_path):
    """L'échange asynchrone : « Recevoir dans une file » lance la réception et rend la main ; les lignes du
    programme lancé arrivent dans la file, qui se ferme quand il a fini. Aucune tâche dans le diagramme :
    le programme a pourtant ses fils d'exécution. La boucle qui lit la file est câblée sur la sortie « file
    d'attente » du bloc : elle s'exécute après lui, bien qu'elle soit posée à sa gauche."""
    nodes = suite(
        K("e", ""), node("q", "sync.queue_obtain"),
        K("c", "printf 'un\\ndeux\\ntrois\\n'"), node("p", "link.process_start"),
        lire_la_file("b", 0, 0),
        node("rq", "link.receive_to_queue"),
        node("bw", "link.background_wait"),
        node("pw", "link.process_wait"), node("cl", "link.close"),
    )
    ecritures = [vers(1, ("b", "t2")), vers(2, ("bw", "timedout")), vers(3, ("bw", "error")), vers(4, ("pw", "code"))]
    links = [
        (("e", "out"), ("q", "element")), (("c", "out"), ("p", "command")),
        (("p", "out"), ("rq", "link")), (("q", "out"), ("rq", "queue")), (("rq", "queue_out"), ("b", "t1")),
        (("rq", "out"), ("bw", "link")), (("bw", "out"), ("pw", "link")), (("pw", "out"), ("cl", "link")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links, sorties("lignes", "dure encore", "erreur", "code"))
    lignes, out = lance(d)
    assert lignes == ['lignes = ["un", "deux", "trois", ""]', "dure encore = false", "erreur = ", "code = 0"], out
    cpp = generated(d)
    assert "#define FLRT_TASKS " in cpp and " -pthread " in out
    assert 'flrt::link_receive_to_queue(process_start_p, queue_obtain_q, std::string("lines"), 64, std::string("lf"), true, ' in cpp
    strict(d)


@posix
def test_emettre_depuis_une_file_et_recevoir_dans_un_notificateur(tmp_path):
    """« Émettre depuis une file » : ce qu'on dépose part en arrière-plan, dans l'ordre, une ligne par
    élément ; la file fermée et vide, l'émission finit. « Recevoir dans un notificateur » : la dernière ligne
    reçue remplace la précédente."""
    nodes = suite(
        K("e", ""), node("q", "sync.queue_obtain"),
        K("c", "cat"), node("p", "link.process_start"),
        node("se", "link.send_from_queue"),
        K("a", "alpha"), node("d1", "sync.queue_put"), K("b", "bêta"), node("d2", "sync.queue_put"),
        K("k", 5000), node("r1", "link.read_line"), node("r2", "link.read_line"),
        node("fq", "sync.queue_close"),
        node("bw", "link.background_wait", which="send"),
        # La suite de la conversation, reçue dans un notificateur.
        node("no", "sync.notifier_obtain"), node("rn", "link.receive_to_notifier"),
        K("g", "gamma"), node("w3", "link.write_line"),
        node("nw", "sync.notifier_wait"),
        node("bs", "link.background_stop"), node("b2", "link.background_wait"),
        node("fi", "link.finish"), node("r3", "link.read_line"), node("pw", "link.process_wait"), node("cl", "link.close"),
    )
    ecritures = [vers(1, ("r1", "line")), vers(2, ("r2", "line")), vers(3, ("bw", "timedout")), vers(4, ("nw", "value")),
                 vers(5, ("b2", "timedout")), vers(6, ("r3", "closed")), vers(7, ("pw", "code"))]
    links = [
        (("e", "out"), ("q", "element")), (("c", "out"), ("p", "command")),
        (("p", "out"), ("se", "link")), (("q", "out"), ("se", "queue")),
        (("q", "out"), ("d1", "queue")), (("a", "out"), ("d1", "value")), (("d1", "out"), ("d2", "queue")), (("b", "out"), ("d2", "value")),
        (("se", "out"), ("r1", "link")), (("k", "out"), ("r1", "timeout")), (("r1", "out"), ("r2", "link")), (("k", "out"), ("r2", "timeout")),
        (("d2", "out"), ("fq", "queue")),
        (("r2", "out"), ("bw", "link")), (("k", "out"), ("bw", "timeout")),
        (("e", "out"), ("no", "element")), (("bw", "out"), ("rn", "link")), (("no", "out"), ("rn", "notifier")),
        (("rn", "out"), ("w3", "link")), (("g", "out"), ("w3", "line")),
        (("no", "out"), ("nw", "notifier")), (("k", "out"), ("nw", "timeout")),
        (("w3", "out"), ("bs", "link")), (("bs", "out"), ("b2", "link")), (("k", "out"), ("b2", "timeout")),
        (("b2", "out"), ("fi", "link")), (("fi", "out"), ("r3", "link")), (("k", "out"), ("r3", "timeout")),
        (("r3", "out"), ("pw", "link")), (("pw", "out"), ("cl", "link")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links,
               sorties("première", "deuxième", "émission en cours", "notifiée", "réception en cours", "fini", "code"))
    lignes, out = lance(d)
    assert lignes == ["première = alpha", "deuxième = bêta", "émission en cours = false", "notifiée = gamma", "réception en cours = false",
                      "fini = true", "code = 0"], out
    strict(d)


# --- pipes nommés -----------------------------------------------------------------------------------------

def test_pipe_nomme(tmp_path):
    """Un pipe nommé : le VI le crée, une tâche y attend un client et lui répond, le VI l'ouvre comme client.
    Le nom simple désigne /tmp/<nom> (\\\\.\\pipe\\<nom> sous Windows) ; l'écoute fermée, il n'en reste rien."""
    nom = f"filaire-essai-{os.getpid()}"
    serveur = task("s1", 0, 0, 760, 200, [
        const("s2", "i32", 5000, 20, 90), node("s3", "link.accept", 110, 40), node("s4", "link.read_line", 280, 40),
        node("s5", "str.upper", 440, 100), node("s6", "link.write_line", 540, 40), node("s7", "link.close", 680, 40),
    ], [
        wire("s1", ("s1", "t1"), ("s3", "listener")), wire("s2", ("s2", "out"), ("s3", "timeout")),
        wire("s3", ("s3", "client"), ("s4", "link")), wire("s4", ("s4", "line"), ("s5", "s")),
        wire("s5", ("s4", "out"), ("s6", "link")), wire("s6", ("s5", "out"), ("s6", "line")), wire("s7", ("s6", "out"), ("s7", "link")),
    ], tunnels=[("t1", "in", 50), ("t2", "out", 120)])
    serveur["frames"][0]["wires"].append(wire("s8", ("s3", "timedout"), ("s1", "t2")))
    nodes = suite(
        K("n", nom), node("ec", "link.pipe_listen"), serveur,
        node("op", "link.pipe_open"), K("m", "par le pipe"), node("qu", "link.query"), node("in", "link.info"), node("cl", "link.close"),
    )
    nodes[2]["y"] = 300
    # L'écoute se ferme quand la tâche a fini (sa sortie t2 se lit après elle).
    fin = struct("fin", "sequence", 2000, 40, 300, 120, tunnels=[("t1", "in", 30), ("t2", "in", 70)], frames=[(
        [node("lc", "link.listener_close", 100, 30)], [wire("f1", ("fin", "t1"), ("lc", "listener"))])])
    ecritures = [vers(1, ("op", "timedout")), vers(2, ("qu", "answer")), vers(3, ("in", "kind"))]
    links = [
        (("n", "out"), ("ec", "name")), (("ec", "out"), ("s1", "t1")),
        (("n", "out"), ("op", "name")), (("op", "out"), ("qu", "link")), (("m", "out"), ("qu", "question")),
        (("qu", "out"), ("in", "link")), (("in", "out"), ("cl", "link")),
        (("ec", "out"), ("fin", "t1")), (("s1", "t2"), ("fin", "t2")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [fin] + [n for n, _ in ecritures], links, sorties("trop tard", "réponse", "nature"))
    lignes, out = lance(d)
    assert lignes == ["trop tard = false", "réponse = PAR LE PIPE", "nature = pipe nommé"], out
    if os.name != "nt":
        assert not os.path.exists("/tmp/" + nom)
    strict(d)


# --- UDP --------------------------------------------------------------------------------------------------

def test_udp(tmp_path):
    """Deux sockets UDP sur l'interface locale : un datagramme envoyé arrive entier, avec l'adresse et le port
    de qui l'a envoyé ; quand rien n'arrive, « délai dépassé ? » le dit."""
    nodes = suite(
        K("a", "127.0.0.1"), node("re", "link.udp_open"), node("em", "link.udp_open"),
        K("d", "mesure=12.5"), node("se", "link.udp_send"),
        K("k", 3000), node("r1", "link.udp_receive"),
        node("eq", "cmp.eq"),
        K("k1", 100), node("r2", "link.udp_receive"),
        node("c1", "link.udp_close"), node("c2", "link.udp_close"),
    )
    ecritures = [vers(1, ("r1", "data")), vers(2, ("r1", "host")), vers(3, ("eq", "out")), vers(4, ("r1", "timedout")), vers(5, ("r2", "timedout"))]
    links = [
        (("a", "out"), ("re", "address")), (("a", "out"), ("em", "address")),
        (("em", "out"), ("se", "socket")), (("d", "out"), ("se", "data")), (("re", "actual"), ("se", "port")),
        (("re", "out"), ("r1", "socket")), (("k", "out"), ("r1", "timeout")),
        (("r1", "port"), ("eq", "x")), (("em", "actual"), ("eq", "y")),
        (("r1", "out"), ("r2", "socket")), (("k1", "out"), ("r2", "timeout")),
        (("r2", "out"), ("c1", "socket")), (("se", "out"), ("c2", "socket")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links, sorties("reçu", "de", "de son port", "trop tard", "plus rien"))
    lignes, out = lance(d)
    assert lignes == ["reçu = mesure=12.5", "de = 127.0.0.1", "de son port = true", "trop tard = false", "plus rien = true"], out
    assert 'flrt::link_udp_open(0, std::string("127.0.0.1"), false, false, 1, ' in generated(d)
    strict(d)


# --- port série -------------------------------------------------------------------------------------------

@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="pseudo-terminaux de Linux")
def test_port_serie_par_un_pseudo_terminal(tmp_path):
    """Un port série : celui d'un pseudo-terminal, dont l'essai tient l'autre bout. « Ouvrir un port série »,
    le port dans ses propriétés ; puis « Port série (réglages câblés) », le port venu de la ligne de
    commande. Les réglages demandés sont ceux du port."""
    master, slave = pty.openpty()
    tty.setraw(master)
    port = os.ttyname(slave)
    recues = []
    reglages = []

    def appareil():
        tampon = b""
        fin = time.time() + 30
        while time.time() < fin and len(recues) < 2:
            pret, _, _ = select.select([master], [], [], 0.2)
            if not pret:
                continue
            try:
                tampon += os.read(master, 1024)
            except OSError:
                return
            while b"\n" in tampon:
                ligne, tampon = tampon.split(b"\n", 1)
                recues.append(ligne)
                attributs = termios.tcgetattr(slave)
                reglages.append((attributs[5], bool(attributs[2] & termios.CSTOPB)))
                os.write(master, b"FY6900\r\n" if ligne == b"UMO\r" else b"12.5\n")

    nodes = suite(
        node("o1", "link.serial_open", preset=port, baud=57600, stop=2), K("q1", "UMO"), node("d1", "link.query", eol="crlf"),
        node("i1", "link.info"), node("f1", "link.close"),
        rd("po", "vp", 0, 0), K("b", 19200), node("o2", "link.serial_open_dynamic"), K("q2", "MESURE?"), node("d2", "link.query"),
        node("f2", "link.close"), node("ps", "link.serial_ports"), node("np", "arr.size"),
    )
    ecritures = [vers(1, ("d1", "answer")), vers(2, ("i1", "kind")), vers(3, ("d2", "answer")), vers(4, ("d2", "timedout"))]
    links = [
        (("o1", "out"), ("d1", "link")), (("q1", "out"), ("d1", "question")), (("d1", "out"), ("i1", "link")), (("i1", "out"), ("f1", "link")),
        (("po", "out"), ("o2", "port")), (("b", "out"), ("o2", "baud")), (("o2", "out"), ("d2", "link")), (("q2", "out"), ("d2", "question")),
        (("d2", "out"), ("f2", "link")), (("ps", "out"), ("np", "a")),
    ] + [w for _, w in ecritures]
    variables = sorties("réponse", "nature", "mesure", "trop tard") + [var("vp", "port", "string", "in", "")]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links, variables)
    t = threading.Thread(target=appareil, daemon=True)
    t.start()
    try:
        code, out = cli("run", d, "--", "--port=" + port)
    finally:
        t.join(10)
        os.close(slave)
        os.close(master)
    assert code == 0, out
    assert program_output(out) == ["réponse = FY6900", "nature = port série", "mesure = 12.5", "trop tard = false"], out
    assert recues == [b"UMO\r", b"MESURE?"]
    assert reglages == [(termios.B57600, True), (termios.B19200, False)]
    strict(d)


# --- octets -----------------------------------------------------------------------------------------------

def test_octets(tmp_path):
    """Une trame Modbus : ses octets écrits en hexadécimal, sa somme de contrôle, la trame complète relue en
    hexadécimal ; des extraits ; des nombres en octets, et retour."""
    nodes = suite(
        K("h", "01 03 00 00 00 0A"), node("fh", "bytes.from_hex"), node("cs", "bytes.checksum"),
        node("ca", "str.concat"), node("th", "bytes.to_hex"),
        K("k6", 6), node("sl", "bytes.slice"), node("t2", "bytes.to_hex", separator="", upper=False),
        K("k1", 1), node("at", "bytes.at"),
        node("tn", "instrument.bytes_to_numbers", format="u16", big=True),
        node("fn", "bytes.from_numbers", format="u16", big=True), node("t3", "bytes.to_hex"),
        node("ta", "str.bytes"),
    )
    ecritures = [vers(1, ("cs", "value")), vers(2, ("th", "out")), vers(3, ("t2", "out")), vers(4, ("at", "out")), vers(5, ("tn", "out")),
                 vers(6, ("t3", "out")), vers(7, ("ta", "out"))]
    links = [
        (("h", "out"), ("fh", "text")), (("fh", "out"), ("cs", "bytes")), (("fh", "out"), ("ca", "a")), (("cs", "encoded"), ("ca", "b")),
        (("ca", "out"), ("th", "bytes")), (("ca", "out"), ("sl", "bytes")), (("k6", "out"), ("sl", "start")), (("sl", "out"), ("t2", "bytes")),
        (("ca", "out"), ("at", "bytes")), (("k1", "out"), ("at", "index")),
        (("fh", "out"), ("tn", "bytes")), (("tn", "out"), ("fn", "numbers")), (("fn", "out"), ("t3", "bytes")), (("ca", "out"), ("ta", "s")),
    ] + [w for _, w in ecritures]
    d = projet(tmp_path, nodes + [n for n, _ in ecritures], links,
               sorties("somme", "trame", "fin de trame", "fonction", "mots", "retour", "taille"))
    lignes, out = lance(d)
    assert lignes == ["somme = 52677", "trame = 01 03 00 00 00 0A C5 CD", "fin de trame = c5cd", "fonction = 3", "mots = [259, 0, 10]",
                      "retour = 01 03 00 00 00 0A", "taille = 8"], out
    # Les octets ne demandent pas les liaisons.
    assert "fl_link.h" not in generated(d) and not os.path.exists(os.path.join(d, "build", "gen", "link_transport.cpp"))
    strict(d)


# --- erreurs ----------------------------------------------------------------------------------------------

def essai(k, x, nodes, wires, tunnels=()):
    """Une « Gestion d'erreur » dont le cadre « En cas d'erreur » affiche le code et le message."""
    handler = frame([show(f"e{k}c", 120, 40), show(f"e{k}m", 120, 90)],
                    [wire(f"e{k}1", (f"e{k}", "code"), (f"e{k}c", "x")), wire(f"e{k}2", (f"e{k}", "message"), (f"e{k}m", "x"))])
    return attempt(f"e{k}", x, 40, 600, 240, frame(nodes, wires), handler, tunnels=tunnels)


@posix
def test_erreurs(tmp_path):
    """Chaque erreur de liaison a le code −10 et dit ce qui s'est passé, sur quelle liaison ; une valeur
    refusée, le code −4."""
    e1 = essai(1, 40, [rd("a1", "vl", 20, 40), const("a2", "string", "x", 20, 100), node("a3", "link.write", 200, 40)],
               [wire("a1", ("a1", "out"), ("a3", "link")), wire("a2", ("a2", "out"), ("a3", "data"))])
    e2 = essai(2, 700, [const("b1", "i32", 1, 20, 40), const("b2", "i32", 500, 20, 100), node("b3", "link.tcp_connect", 200, 40),
                        node("b4", "link.close", 400, 40)],
               [wire("b1", ("b1", "out"), ("b3", "port")), wire("b2", ("b2", "out"), ("b3", "timeout")), wire("b3", ("b3", "out"), ("b4", "link"))])
    e3 = essai(3, 1400, [const("c1", "string", "cat", 20, 40), node("c2", "link.process_start", 120, 40), node("c3", "link.close", 300, 100),
                         node("c4", "link.read_line", 420, 40)],
               [wire("c1", ("c1", "out"), ("c2", "command")), wire("c2", ("c2", "out"), ("c3", "link")), wire("c3", ("c2", "out"), ("c4", "link"))])
    e4 = essai(4, 2100, [const("d1", "string", "cat", 20, 40), node("d2", "link.process_start", 120, 40), const("d0", "string", "", 20, 120),
                         node("d3", "sync.queue_obtain", 120, 120), node("d4", "link.receive_to_queue", 300, 40), node("d5", "link.read_line", 440, 40)],
               [wire("d1", ("d1", "out"), ("d2", "command")), wire("d0", ("d0", "out"), ("d3", "element")), wire("d2", ("d2", "out"), ("d4", "link")),
                wire("d3", ("d3", "out"), ("d4", "queue")), wire("d4", ("d4", "out"), ("d5", "link"))])
    e5 = essai(5, 2800, [const("f1", "string", "0G", 20, 40), node("f2", "bytes.from_hex", 120, 40), show("f3", 300, 40)],
               [wire("f1", ("f1", "out"), ("f2", "text")), wire("f2", ("f2", "out"), ("f3", "x"))])
    e6 = essai(6, 3500, [const("g1", "string", "cat", 20, 40), node("g2", "link.process_start", 120, 40), node("g3", "link.serial_break", 300, 40)],
               [wire("g1", ("g1", "out"), ("g2", "command")), wire("g2", ("g2", "out"), ("g3", "link"))])
    e7 = essai(7, 4200, [const("h1", "string", "filaire-essai-qui-n-existe-pas", 20, 40), const("h2", "i32", 150, 20, 100),
                         node("h3", "link.pipe_open", 200, 40), node("h4", "link.is_open", 380, 40), show("h5", 520, 20), show("h6", 520, 80),
                         node("h7", "link.read_line", 520, 140)],
               [wire("h1", ("h1", "out"), ("h3", "name")), wire("h2", ("h2", "out"), ("h3", "timeout")), wire("h3", ("h3", "out"), ("h4", "link")),
                wire("h4", ("h3", "timedout"), ("h5", "x")), wire("h5", ("h4", "open"), ("h6", "x")), wire("h6", ("h4", "out"), ("h7", "link"))])
    e8 = essai(8, 4900, [const("i1", "string", "/dev/filaire-pas-de-port", 20, 40), node("i2", "link.serial_open", 200, 40), node("i3", "link.close", 400, 40)],
               [wire("i1", ("i1", "out"), ("i2", "port")), wire("i2", ("i2", "out"), ("i3", "link"))])
    d = make_project(str(tmp_path), {"Main": ([e1, e2, e3, e4, e5, e6, e7, e8], [], [var("vl", "banc", "link")])})
    lignes, out = lance(d)
    attendu = [
        ("-10", "liaison jamais ouverte : câblez la sortie d'un bloc qui en ouvre une"),
        ("-10", "connexion impossible : "),
        ("-10", "liaison (le programme « cat ») : fermée"),
        ("-10", "liaison (le programme « cat ») : sa réception se fait en arrière-plan : ce qui arrive se lit dans la file, ou le notificateur"),
        ("-4", "hexadécimal illisible : caractère inattendu « G », le 2e du texte"),
        ("-10", "liaison (le programme « cat ») : ce bloc demande un port série"),
    ]
    for k, (code_, debut) in enumerate(attendu):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2])
    # Le pipe qui n'existe pas : un délai dépassé, pas une erreur ; la liaison n'est pas ouverte, et s'en servir en est une.
    assert lignes[12:16] == ["true", "false", "-10", "liaison jamais ouverte : câblez la sortie d'un bloc qui en ouvre une (« Ouvrir un port série », « Se connecter »…)"]
    assert lignes[16] == "-10" and lignes[17].startswith("ouverture du port série impossible : ") and "/dev/filaire-pas-de-port" in lignes[17], lignes[16:]
    assert len(lignes) == 18
    strict(d)


def test_une_erreur_non_attrapee_arrete_le_programme(tmp_path):
    nodes = suite(K("p", 1), K("k", 500), node("c", "link.tcp_connect"), node("f", "link.close"))
    d = projet(tmp_path, nodes, [(("p", "out"), ("c", "port")), (("k", "out"), ("c", "timeout")), (("c", "out"), ("f", "link"))])
    code, out = cli("run", d)
    assert code != 0 and "Erreur -10" in out and "connexion impossible : " in out and "VI « Main », bloc c" in out, out


# --- types, analyse, format -----------------------------------------------------------------------------------

def test_types_et_broches(tmp_path):
    """Une chaîne ne va pas sur une liaison ; une liaison ne va pas sur un bloc générique ; une écoute n'est
    pas une liaison ; une liaison ne se donne pas en constante."""
    code, out = check(tmp_path, {"Main": ([const("s", "string", "COM3", 0, 0), node("f", "link.close", 150, 0)],
                                          [wire(1, ("s", "out"), ("f", "link"))])})
    assert code == 1 and "liaison" in out and "chaîne" in out, out
    code, out = check(tmp_path, {"Main": ([node("o", "link.tcp_connect", 0, 0), show("p", 200, 0)], [wire(1, ("o", "out"), ("p", "x"))])}, name="G")
    assert code == 1 and "« Afficher » ne prend pas de liaison : seuls les blocs de la famille Liaisons s'en servent." in out, out
    code, out = check(tmp_path, {"Main": ([node("o", "link.tcp_listen", 0, 0), node("f", "link.close", 200, 0)],
                                          [wire(1, ("o", "out"), ("f", "link"))])}, name="E")
    assert code == 1 and "écoute" in out and "liaison" in out, out
    code, out = check(tmp_path, {"Main": ([node("o", "link.udp_open", 0, 0), node("b", "arr.build", 200, 0)], [wire(1, ("o", "out"), ("b", "e"))])},
                      name="U")
    assert code == 1 and "ne prend pas de socket UDP" in out, out
    d = make_project(str(tmp_path), {"Main": ([], [])}, name="C", globals=[{"id": "g", "name": "banc", "type": "link", "const": True}])
    code, out = cli("check", d)
    assert code == 1 and ("La variable globale « banc » ne peut pas être une constante : une liaison s'ouvre pendant l'exécution, par un bloc "
                          "de la famille Liaisons.") in out, out


@posix
def test_sous_vi_variable_et_globale_de_type_liaison(tmp_path):
    """Une liaison passe en entrée et en sortie d'un sous-VI, dans une variable locale et dans une variable
    globale : ce sont des copies de la même poignée."""
    child = ([rd("in", "s", 0, 0), rd("qu", "q", 0, 80), node("d", "link.query", 200, 0), wr("so", "o", 420, 0), wr("ro", "r", 420, 100)],
             [wire(0, ("in", "out"), ("d", "link")), wire(1, ("qu", "out"), ("d", "question")), wire(2, ("d", "out"), ("so", "in")),
              wire(3, ("d", "answer"), ("ro", "in"))],
             [var("s", "Liaison", "link", "in"), var("q", "Question", "string", "in", ""), var("o", "Liaison suivante", "link", "out"),
              var("r", "Réponse", "string", "out")])
    nodes = suite(K("c", "cat"), node("p", "link.process_start"), wr("g1", "gs", 0, 0), rd("g2", "gs", 0, 0), K("m", "par le sous-VI"),
                  node("call", "subvi", vi="Echange"), wr("l1", "vl", 0, 0), rd("l2", "vl", 0, 0), node("f", "link.close"), rd("g3", "gs", 0, 0),
                  node("o", "link.is_open"))
    ecritures = [vers(1, ("call", "r")), vers(2, ("o", "open"))]
    links = [(("c", "out"), ("p", "command")), (("p", "out"), ("g1", "in")), (("g2", "out"), ("call", "s")), (("m", "out"), ("call", "q")),
             (("call", "o"), ("l1", "in")), (("l2", "out"), ("f", "link")), (("g3", "out"), ("o", "link"))] + [w for _, w in ecritures]
    main = (nodes + [n for n, _ in ecritures], fils(*links), sorties("réponse", "ouverte après") + [var("vl", "courante", "link")])
    d = make_project(str(tmp_path), {"Main": main, "Echange": child}, globals=[{"id": "gs", "name": "banc", "type": "link"}])
    lignes, out = lance(d)
    assert lignes == ["réponse = par le sous-VI", "ouverte après = false"], out
    header = generated(d, "vi_Echange.h")
    assert "namespace flrt { class Link; " in header.replace("struct", "class") or "flrt::Link" in header, header
    assert '#include "fl_link.h"' not in header and "const flrt::Link& " in header
    assert "flrt::Link banc;" in generated(d, "fl_globals.cpp")
    strict(d)


def test_format_22(tmp_path):
    """Une variable de type liaison, écoute ou socket UDP fait un VI au format 22 ; sans elle, le format reste
    celui d'avant, que les blocs de la famille ne changent pas."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        for typ in ("link", "listener", "udp"):
            data = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}, "variables": [var("v1", "banc", typ)]}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                assert json.load(f)["format"] == 22, typ
        data = {"format": 18, "description": "", "diagram": {"nodes": [node("n1", "link.tcp_listen", 0, 0), node("n2", "link.listener_close", 200, 0)],
                                                             "wires": [wire(1, ("n1", "out"), ("n2", "listener"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] < 22
    code, out = cli("run", d)
    assert code == 0, out
    # Un fichier d'une version à venir n'est pas lu.
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- deux tâches, une liaison ---------------------------------------------------------------------------------

@posix
def test_deux_taches_une_liaison(tmp_path):
    """Deux tâches posent chacune vingt questions à la même liaison (« cat », qui répète) : « Demander » tient
    la liaison de la question à la réponse, et chacune reçoit ses réponses, jamais celles de l'autre."""
    def demandeuse(nid, y, question):
        boucle = struct(nid + "b", "for", 120, 30, 420, 150, tunnels=[("t1", "in", 40), ("t2", "in", 80), ("t3", "out", 110, "index")], frames=[([
            node(nid + "q", "link.query", 140, 40),
        ], [
            wire(nid + "1", (nid + "b", "t1"), (nid + "q", "link")), wire(nid + "2", (nid + "b", "t2"), (nid + "q", "question")),
            wire(nid + "3", (nid + "q", "answer"), (nid + "b", "t3")),
        ])])
        return task(nid, 400, y, 640, 220, [const(nid + "n", "i32", 20, 20, 150), const(nid + "m", "string", question, 20, 90), boucle], [
            wire(nid + "4", (nid, "t1"), (nid + "b", "t1")), wire(nid + "5", (nid + "m", "out"), (nid + "b", "t2")),
            wire(nid + "6", (nid + "n", "out"), (nid + "b", "n")), wire(nid + "7", (nid + "b", "t3"), (nid, "t2")),
        ], tunnels=[("t1", "in", 40), ("t2", "out", 110)])

    nodes = [const("c", "string", "cat", 20, 40), node("p", "link.process_start", 160, 40), demandeuse("a", 20, "A"), demandeuse("z", 280, "Z"),
             wr("o1", "v1", 1200, 60), wr("o2", "v2", 1200, 320),
             struct("fin", "sequence", 1300, 40, 300, 160, tunnels=[("t1", "in", 30), ("t2", "in", 70), ("t3", "in", 110)], frames=[(
                 [node("f", "link.close", 100, 30)], [wire("f1", ("fin", "t1"), ("f", "link"))])])]
    links = [(("c", "out"), ("p", "command")), (("p", "out"), ("a", "t1")), (("p", "out"), ("z", "t1")), (("a", "t2"), ("o1", "in")),
             (("z", "t2"), ("o2", "in")), (("p", "out"), ("fin", "t1")), (("a", "t2"), ("fin", "t2")), (("z", "t2"), ("fin", "t3"))]
    d = projet(tmp_path, nodes, links, sorties("réponses de A", "réponses de Z"))
    lignes, out = lance(d)
    assert lignes == ["réponses de A = [" + ", ".join(['"A"'] * 20) + "]", "réponses de Z = [" + ", ".join(['"Z"'] * 20) + "]"], out
    exe = os.path.join(d, "build", "bin", "P")
    for _ in range(20):
        r = subprocess.run([exe], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and r.stdout.splitlines() == lignes, r.stdout + r.stderr


# --- tous les blocs de la famille -------------------------------------------------------------------------------

def test_chaque_bloc_de_la_famille_se_compile(tmp_path):
    """Le code de chaque bloc de la famille Liaisons, tel que le catalogue l'écrit, se compile sans le moindre
    avertissement avec g++ et clang++ : un VI qui les contient tous, câblés au plus simple, et que l'on
    n'exécute pas."""
    famille = [b for b in CATALOGUE.values() if b.get("category") == "Liaisons"]
    assert len(famille) == 53   # « Lancer avec des arguments » (0.36), et les six blocs du groupe SSH (0.37)
    sources = {"link": ("lv", "vl"), "listener": ("ev", "ve"), "udp": ("uv", "vu")}
    nodes = [rd("lv", "vl", 0, 0), rd("ev", "ve", 0, 60), rd("uv", "vu", 0, 120), rd("sv", "vs", 0, 400), const("ks", "string", "x", 0, 180),
             node("kq", "sync.queue_obtain", 120, 180), node("kn", "sync.notifier_obtain", 120, 260), node("ka", "const.f64_array", 0, 340, value=[1, 2])]
    links = [(("ks", "out"), ("kq", "element")), (("ks", "out"), ("kn", "element"))]
    for i, b in enumerate(famille):
        nid = f"b{i}"
        nodes.append(node(nid, b["id"], 300 + 140 * (i % 8), 40 + 120 * (i // 8)))
        for p in b.get("inputs", []):
            if "default" in p:
                continue
            source = {"link": ("lv", "out"), "listener": ("ev", "out"), "udp": ("uv", "out"), "ssh": ("sv", "out"), "string": ("ks", "out"),
                      "queue<string>": ("kq", "out"), "notifier<string>": ("kn", "out"), "f64[]": ("ka", "out")}[p["type"]]
            links.append((source, (nid, p["id"])))
    assert sources
    variables = [var("vl", "liaison", "link"), var("ve", "écoute", "listener"), var("vu", "socket", "udp"), var("vs", "connexion", "ssh")]
    d = projet(tmp_path, nodes, links, variables)
    code, out = cli("gen", d)
    assert code == 0, out
    cpp = generated(d)
    for b in famille:
        appel = (b.get("expr") or " ".join(b.get("code", []))).split("(")[0].split()[-1]
        assert appel.startswith("flrt::") and appel + "(" in cpp, (b["id"], appel)
    strict(d)
