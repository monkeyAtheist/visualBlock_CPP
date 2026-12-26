"""« Qui attend quoi » (0.34) : un programme qui se bloque le dit, au lieu d'attendre pour toujours. Deux
tâches qui s'attendent l'une l'autre par leurs verrous, c'est un interblocage ; quand plus aucun fil
d'exécution ne peut en réveiller un autre, c'est un blocage complet. Dans les deux cas, les attentes en cause
lèvent une erreur de code −9, dont le message dit qui attend quoi, et où.

    python3 -m pytest tests/test_interblocages.py
"""
import os
import subprocess

from test_arrays import run_exe, strict
from test_core import cli, make_project, node, program_output, wire
from test_structures import generated, struct
from test_synchro import producteur_consommateur, section, sequence, task
from test_time_errors import attempt, frame
from test_variables import const, show, var, wr

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(os.path.dirname(HERE), "resources")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]


def compile_bench(tmp_path, source, name, *flags):
    exe = str(tmp_path / name)
    r = subprocess.run(["g++", "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, os.path.join(HERE, source)], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


# --- le runtime seul --------------------------------------------------------------------------------

def test_banc_du_runtime(tmp_path):
    """fl_runtime.h et fl_sync.h seuls, avec et sans FLRT_TASKS, sans le moindre avertissement : chaque garantie
    de la 0.34 tenue. Le banc dit lui-même ce qu'il vérifie."""
    for tasks in (False, True):
        flags = ["-O1", "-g", *WARNINGS] + (["-DFLRT_TASKS", "-pthread"] if tasks else [])
        exe = compile_bench(tmp_path, "banc_attentes.cpp", "banc_taches" if tasks else "banc", *flags)
        for _ in range(3 if tasks else 1):
            r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
            assert r.returncode == 0 and r.stdout.endswith("banc : tout est bon\n"), (tasks, r.stdout, r.stderr)
    # clang++ n'y trouve rien à redire non plus.
    r = subprocess.run(["clang++", "-std=c++17", "-O1", *WARNINGS, "-DFLRT_TASKS", "-pthread", "-I", RESOURCES, "-fsyntax-only",
                        os.path.join(HERE, "banc_attentes.cpp")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:4000]


def test_aucun_faux_blocage(tmp_path):
    """Une chaîne de tâches où, à chaque instant, presque tout le monde attend : le contrôle du blocage complet
    ne s'y trompe jamais. Quarante exécutions, dont chacune fait passer trois mille éléments par quatre étages."""
    exe = compile_bench(tmp_path, "chaine_de_taches.cpp", "chaine", "-O2", *WARNINGS, "-DFLRT_TASKS", "-pthread")
    for k in range(40):
        r = subprocess.run([exe, "3000"], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and r.stdout == "stress : tout est bon\n", (k, r.stdout, r.stderr)


def test_aucun_faux_blocage_quand_un_seul_avance(tmp_path):
    """Le cas extrême : à chaque instant un seul fil d'exécution peut avancer, tous les autres attendent sans
    délai (un jeton qui passe de file en file, des sémaphores, des notificateurs, une barrière, une file d'une
    place et un verrou lecteurs-écrivain qui se répondent). Aucun faux blocage, aucun réveil perdu."""
    exe = compile_bench(tmp_path, "va_et_vient.cpp", "va_et_vient", "-O2", *WARNINGS, "-DFLRT_TASKS", "-pthread")
    for k, args in enumerate([[], ["500", "2"], ["3000", "3"], ["1500", "12"]] * 10):
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and r.stdout == "va-et-vient : tout est bon\n", (k, args, r.stdout, r.stderr)


def test_sans_course_de_donnees(tmp_path):
    """ThreadSanitizer sur le banc, sur la chaîne de tâches et sur le va-et-vient : aucun rapport."""
    for source, args in (("banc_attentes.cpp", []), ("chaine_de_taches.cpp", ["1500"]), ("va_et_vient.cpp", ["400", "5"])):
        exe = compile_bench(tmp_path, source, source[:-4] + "_tsan", "-O1", "-g", "-fsanitize=thread", "-DFLRT_TASKS", "-pthread")
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (source, r.stdout[-500:], r.stderr[:3000])


# --- deux verrous pris dans des ordres contraires ------------------------------------------------------

def deux_verrous(attrapee=False):
    """Deux tâches, deux verrous « A » et « B ». Chacune entre dans une section sous son premier verrou, attend
    l'autre à une barrière, puis demande le second : la première tient A et veut B, la seconde l'inverse."""
    def tache(nid, y, premier, second, nom):
        dedans = struct(nid + "s2", "exclusive", 220, 30, 200, 90, frames=[(
            [const(nid + "c", "string", "passé", 10, 30), node(nid + "p", "console.print", 100, 30)], [wire(nid + "9", (nid + "c", "out"), (nid + "p", "x"))])])
        dehors = struct(nid + "s1", "exclusive", 40, 30, 460, 160, tunnels=[("b1", "in", 60), ("m2", "in", 110)], frames=[([
            node(nid + "b", "sync.barrier_wait", 30, 40), dedans,
        ], [wire(nid + "1", (nid + "s1", "b1"), (nid + "b", "barrier")), wire(nid + "2", (nid + "s1", "m2"), (nid + "s2", "lock"))])])
        inner_wires = [wire(nid + "3", (nid, premier), (nid + "s1", "lock")), wire(nid + "4", (nid, "b1"), (nid + "s1", "b1")),
                       wire(nid + "5", (nid, second), (nid + "s1", "m2"))]
        tunnels = [("ma", "in", 30), ("mb", "in", 70), ("b1", "in", 110)]
        if not attrapee:
            t = task(nid, 300, y, 560, 240, [dehors], inner_wires, tunnels=tunnels)
        else:
            # La même chose dans une gestion d'erreur : elle attrape l'interblocage, affiche son code, et la tâche finit.
            dehors["x"], dehors["y"] = 30, 30
            essai = attempt(nid + "t", 20, 20, 520, 220, frame([dehors], [
                wire(nid + "3", (nid + "t", "ma"), (nid + "s1", "lock")), wire(nid + "4", (nid + "t", "b1"), (nid + "s1", "b1")),
                wire(nid + "5", (nid + "t", "mb"), (nid + "s1", "m2"))]),
                frame([show(nid + "h", 80, 60)], [wire(nid + "6", (nid + "t", "code"), (nid + "h", "x"))]),
                tunnels=[("ma", "in", 30), ("mb", "in", 70), ("b1", "in", 110)])
            t = task(nid, 300, y, 600, 280, [essai], [wire(nid + "7", (nid, premier), (nid + "t", "ma")), wire(nid + "8", (nid, "b1"), (nid + "t", "b1")),
                                                     wire(nid + "0", (nid, second), (nid + "t", "mb"))], tunnels=tunnels)
        t["props"] = {"name": nom}
        return t

    nodes = [const("na", "string", "A", 0, 20), node("A", "sync.mutex_obtain", 60, 40), const("nb", "string", "B", 0, 100), node("B", "sync.mutex_obtain", 60, 120),
             node("R", "sync.barrier_obtain", 60, 220), tache("T1", 20, "ma", "mb", "une"), tache("T2", 320, "mb", "ma", "deux")]
    wires = [wire(1, ("na", "out"), ("A", "name")), wire(2, ("nb", "out"), ("B", "name"))]
    for t in ("T1", "T2"):
        wires += [wire(t + "a", ("A", "out"), (t, "ma")), wire(t + "b", ("B", "out"), (t, "mb")), wire(t + "r", ("R", "out"), (t, "b1"))]
    return (nodes, wires)


def test_deux_verrous_en_ordres_contraires(tmp_path):
    """Les deux tâches reçoivent l'erreur ; la première attendue la rend au diagramme. Le message nomme les
    tâches, les verrous, et dit où chacune attend."""
    d = make_project(str(tmp_path), {"Main": deux_verrous()})
    code, out = cli("check", d)
    assert code == 0, out
    assert cli("build", d)[0] == 0
    for _ in range(5):
        code, out, err = run_exe(d)
        assert code == 1 and out == "", (out, err)
        assert err == ("Erreur -9 : interblocage : la tâche « une » attend le verrou « B » (VI « Main », section exclusive T1s2), que tient la tâche "
                       "« deux » ; la tâche « deux » attend le verrou « A » (VI « Main », section exclusive T2s2), que tient la tâche « une »\n"), err
    strict(d)


def test_l_interblocage_s_attrape(tmp_path):
    """Une gestion d'erreur dans chaque tâche attrape l'erreur −9 : les sections ont rendu leurs verrous, les
    tâches finissent, et le programme aussi."""
    d = make_project(str(tmp_path), {"Main": deux_verrous(True)})
    assert cli("build", d)[0] == 0
    for _ in range(3):
        code, out, err = run_exe(d)
        assert code == 0 and out == "-9\n-9\n", (out, err)
    strict(d)


# --- plus rien ne peut réveiller personne -------------------------------------------------------------

def file_jamais_fermee(nommee=True):
    """Une tâche retire les éléments d'une file jusqu'à sa fermeture ; rien ne la ferme : à la fin du diagramme,
    qui attend sa tâche, plus personne ne peut la réveiller."""
    boucle = struct("c2", "while", 40, 30, 320, 160, tunnels=[("t1", "in", 40)], frames=[([node("c3", "sync.queue_take", 100, 40)], [
        wire("c10", ("c2", "t1"), ("c3", "queue")), wire("c14", ("c3", "closed"), ("c2", "stop"))])])
    cons = task("c1", 300, 20, 460, 240, [boucle], [wire("c15", ("c1", "t1"), ("c2", "t1"))], tunnels=[("t1", "in", 40)])
    if nommee:
        cons["props"] = {"name": "Traitement"}
    return ([const("m1", "f64", 0, 10, 20), const("m2", "string", "mesures", 10, 100), node("m3", "sync.queue_obtain", 100, 20),
             const("m4", "f64", 1.5, 100, 160), node("m5", "sync.queue_put", 180, 140), cons],
            [wire(1, ("m1", "out"), ("m3", "element")), wire(2, ("m2", "out"), ("m3", "name")), wire(3, ("m3", "out"), ("m5", "queue")),
             wire(4, ("m4", "out"), ("m5", "value")), wire(5, ("m5", "out"), ("c1", "t1"))])


def test_file_que_personne_ne_ferme(tmp_path):
    d = make_project(str(tmp_path / "nommee"), {"Main": file_jamais_fermee()})
    assert cli("build", d)[0] == 0
    for _ in range(3):
        code, out, err = run_exe(d)
        assert code == 1 and out == "", (out, err)
        assert err == ("Erreur -9 : le programme est bloqué, plus rien ne peut réveiller ses fils d'exécution : le diagramme principal attend la "
                       "fin de la tâche « Traitement » ; la tâche « Traitement » attend un élément de la file d'attente « mesures » "
                       "(VI « Main », bloc c3)\n"), err
    strict(d)

    # Une tâche sans nom se désigne par son repère sur le diagramme.
    d = make_project(str(tmp_path / "anonyme"), {"Main": file_jamais_fermee(False)})
    assert cli("build", d)[0] == 0
    code, out, err = run_exe(d)
    assert code == 1 and "le diagramme principal attend la fin de la tâche c1 du VI « Main » ; la tâche c1 du VI « Main » attend un élément" in err, err

    # Par la ligne de commande de l'outil : le message arrive tel quel, et le code de sortie est celui du programme.
    code, out = cli("run", d)
    assert code == 1 and "Erreur -9 : le programme est bloqué" in out, out


def test_rien_quand_tout_avance(tmp_path):
    """Un producteur et un consommateur qui s'attendent tour à tour deux mille fois, par une file d'une place :
    à chaque échange l'un des deux attend, jamais les deux sans que l'autre arrive."""
    d = make_project(str(tmp_path), {"Main": producteur_consommateur(2000, 1)})
    assert cli("build", d)[0] == 0
    for _ in range(10):
        code, out, err = run_exe(d)
        assert code == 0 and out == "somme = 1999000\n" and err == "", (out, err)


def test_section_tenue_pendant_qu_on_attend_la_tache(tmp_path):
    """Un sous-VI lance une tâche qui écrit une variable globale partagée ; appelé depuis une section exclusive,
    il attend sa tâche en tenant le verrou qu'elle demande. Le diagramme attend la tâche : c'est elle qui reçoit
    l'erreur, et le message suit la chaîne."""
    lanceur = ([task("t1", 40, 20, 300, 120, [const("k1", "i32", 1, 20, 40), wr("w1", "g1", 120, 40)], [wire(1, ("k1", "out"), ("w1", "in"))])], [])
    lanceur[0][0]["props"] = {"name": "Écriture"}
    main = ([section("s1", 40, 20, 300, 120, [node("c1", "subvi", 60, 30, vi="Lanceur")], [])], [])
    d = make_project(str(tmp_path), {"Main": main, "Lanceur": lanceur}, globals=[{"id": "g1", "name": "état", "type": "i32", "default": 0}])
    code, out = cli("check", d)
    assert code == 0, out   # l'analyse ne suit pas les appels : c'est à l'exécution que cela se voit
    assert cli("build", d)[0] == 0
    code, out, err = run_exe(d)
    assert code == 1, (out, err)
    assert err == ("Erreur -9 : interblocage : le diagramme principal attend la fin de la tâche « Écriture » ; la tâche « Écriture » attend le "
                   "verrou des variables partagées, que tient le diagramme principal\n"), err
    cpp = generated(d)
    assert 'const flrt::Guard section_s1(flrt::Lock::Shared, "VI « Main », section exclusive s1");' in cpp
    strict(d)
