"""Compiler chaque source à part, à plusieurs à la fois, et ne refaire que ce qui a changé (0.35).

Avec g++ ou clang++, chaque source du projet (main.cpp, le code de chaque VI, les blocs C++, le runtime
compilé à part) donne un objet dans build/obj/release ou build/obj/debug ; l'édition de liens les réunit.
Un objet a sa marque, <objet>.filaire : l'empreinte de ce que sa compilation lit (le compilateur, sa ligne
de commande, le source, et les fichiers du projet qu'il inclut, de proche en proche). Tant qu'elle est la
même, l'objet est repris tel quel, avec ce que le compilateur en avait dit.

Le compilateur est un g++ de façade, qui note chacun de ses appels : on compte, on ne devine pas.

    python3 -m pytest tests/test_compilation_par_objets.py
"""
import json
import os
import shutil
import stat
import time

from harness import ROOT, Server
from test_code import code, diagnostics
from test_core import make_project, node, program_output, wire
from test_deja_compile import Outil
from test_variables import const, rd, show, var, wr


def appels(outil, depuis=0):
    """Les sources compilés depuis la ligne « depuis » du journal, dans l'ordre : ["gen/main.cpp", …] ; et le
    nombre d'éditions de liens."""
    lignes = outil.journal.read_text(encoding="utf-8").splitlines()[depuis:]
    sources = []
    liens = 0
    for ligne in lignes:
        mots = ligne.split()
        if "-c" in mots:
            sources.append(mots[mots.index("-c") + 1])
        elif any(m.startswith("bin/") for m in mots):
            liens += 1
    return sorted(sources), liens


def repere(outil):
    return len(outil.journal.read_text(encoding="utf-8").splitlines())


def double(valeur=2):
    """Un sous-VI : y = x × valeur."""
    return ([rd("n1", "v1", 20, 40), const("n2", "f64", valeur, 20, 100), node("n3", "num.mul", 160, 60), wr("n4", "v2", 300, 60)],
            [wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "in"))],
            [var("v1", "x", "f64", scope="in", default=0), var("v2", "y", scope="out")])


def plus(valeur=1, deux_sorties=False):
    """Un autre sous-VI : y = x + valeur ; avec deux_sorties, une sortie de plus, donc une autre signature."""
    variables = [var("v1", "x", "f64", scope="in", default=0), var("v2", "y", scope="out")]
    nodes = [rd("n1", "v1", 20, 40), const("n2", "f64", valeur, 20, 100), node("n3", "num.add", 160, 60), wr("n4", "v2", 300, 60)]
    wires = [wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "in"))]
    if deux_sorties:
        variables.append(var("v3", "z", scope="out"))
        nodes.append(wr("n5", "v3", 300, 120))
        wires.append(wire(4, ("n2", "out"), ("n5", "in")))
    return nodes, wires, variables


def principal(depart=5):
    """Main : Plus(Double(départ))."""
    return ([const("n1", "f64", depart, 20, 40), node("n2", "subvi", 140, 40, vi="Double"), node("n3", "subvi", 300, 40, vi="Plus"),
             show("n4", 460, 40)],
            [wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n2", "v2"), ("n3", "v1")), wire(3, ("n3", "v2"), ("n4", "x"))])


def projet(tmp_path, **vis):
    base = {"Main": principal(), "Double": double(), "Plus": plus()}
    base.update(vis)
    return make_project(str(tmp_path), base)


def test_un_objet_par_source_et_seul_ce_qui_change_est_refait(tmp_path):
    outil = Outil(tmp_path)
    d = projet(tmp_path)
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["11"], out
    assert appels(outil) == (["gen/main.cpp", "gen/vi_Double.cpp", "gen/vi_Main.cpp", "gen/vi_Plus.cpp"], 1)
    objets = os.path.join(d, "build", "obj", "release")
    assert sorted(os.listdir(objets)) == sorted(n + s for n in ("main", "vi_Double", "vi_Main", "vi_Plus") for s in (".o", ".o.filaire"))
    marque = json.load(open(os.path.join(objets, "vi_Main.o.filaire"), encoding="utf-8"))
    assert marque["format"] == 1 and len(marque["fingerprint"]) == 32 and len(marque["object_digest"]) == 32 and marque["output"] == ""
    # Les commandes : un source vers son objet, puis les objets vers l'exécutable.
    assert " -c gen/vi_Plus.cpp -o obj/release/vi_Plus.o" in out
    assert " -o bin/P obj/release/main.o obj/release/vi_Double.o obj/release/vi_Plus.o obj/release/vi_Main.o" in out, out

    # Le calcul d'un sous-VI change : son source seul est recompilé, et l'exécutable refait.
    r = repere(outil)
    projet(tmp_path, Double=double(3))
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["16"], out
    assert appels(outil, r) == (["gen/vi_Double.cpp"], 1)
    assert "1 fichier à compiler sur 4 : les autres n'ont pas changé." in out

    # La signature d'un sous-VI change (une sortie de plus) : son en-tête aussi, et qui l'inclut est recompilé avec lui.
    r = repere(outil)
    projet(tmp_path, Double=double(3), Plus=plus(1, deux_sorties=True))
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["16"], out
    assert appels(outil, r) == (["gen/vi_Main.cpp", "gen/vi_Plus.cpp"], 1)
    assert "2 fichiers à compiler sur 4 : les autres n'ont pas changé." in out

    # Rien ne change : rien n'est lancé (0.34.1).
    r = repere(outil)
    code_, out = outil("run", d)
    assert code_ == 0 and "Déjà compilé" in out and appels(outil, r) == ([], 0)

    # L'exécutable a disparu : les objets sont repris, seule l'édition de liens est refaite.
    r = repere(outil)
    os.remove(os.path.join(d, "build", "bin", "P"))
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["16"] and appels(outil, r) == ([], 1), out
    assert "Aucun fichier n'a changé : seule l'édition de liens est refaite." in out

    # --rebuild : tout est refait.
    r = repere(outil)
    code_, out = outil("run", d, "--rebuild")
    assert code_ == 0 and program_output(out) == ["16"], out
    assert appels(outil, r) == (["gen/main.cpp", "gen/vi_Double.cpp", "gen/vi_Main.cpp", "gen/vi_Plus.cpp"], 1)

    # Un VI retiré du projet : son objet aussi.
    r = repere(outil)
    make_project(str(tmp_path), {"Main": ([const("n1", "f64", 1, 20, 40), node("n2", "subvi", 140, 40, vi="Double"), show("n4", 460, 40)],
                                          [wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n2", "v2"), ("n4", "x"))]),
                                 "Double": double(3)})
    os.remove(os.path.join(d, "Plus.vi.json"))
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["3"], out
    assert appels(outil, r) == (["gen/vi_Main.cpp"], 1)
    assert sorted(os.listdir(objets)) == sorted(n + s for n in ("main", "vi_Double", "vi_Main") for s in (".o", ".o.filaire"))


def test_debogage_et_release_ont_chacun_leurs_objets(tmp_path):
    """Passer en mode Débogage compile d'autres objets, dans un autre dossier ; en revenir reprend les premiers. Ce qui sert
    à déboguer n'est compilé qu'une fois par poste : le projet suivant le reprend."""
    outil = Outil(tmp_path)
    d = projet(tmp_path)
    assert outil("build", d)[0] == 0
    r = repere(outil)
    code_, out = outil("run", d, "--debug")
    assert code_ == 0 and program_output(out) == ["11"], out
    siens = ["gen/main.cpp", "gen/vi_Double.cpp", "gen/vi_Main.cpp", "gen/vi_Plus.cpp"]
    assert appels(outil, r) == (["gen/debug_transport.cpp", "gen/link_transport.cpp", *siens], 1)
    assert " -g -O0 -DFL_DEBUG " in out and "obj/debug/vi_Main.o" in out
    assert sorted(os.listdir(os.path.join(d, "build", "obj"))) == ["debug", "release"]
    r = repere(outil)
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["11"] and appels(outil, r) == ([], 1), out
    r = repere(outil)
    code_, out = outil("run", d, "--debug")
    assert code_ == 0 and appels(outil, r) == ([], 1), out
    r = repere(outil)
    (tmp_path / "suivant").mkdir()
    code_, out = outil("run", projet(tmp_path / "suivant"), "--debug")
    assert code_ == 0 and appels(outil, r) == (siens, 1), out


def test_objet_abime_ou_marque_perdue(tmp_path):
    """Un objet qui n'est plus celui que sa marque décrit (un dossier synchronisé à moitié), une marque
    disparue ou illisible : l'objet est refait, lui seul."""
    outil = Outil(tmp_path)
    d = projet(tmp_path)
    assert outil("build", d)[0] == 0
    objets = os.path.join(d, "build", "obj", "release")

    def relance():
        r = repere(outil)
        os.remove(os.path.join(d, "build", "bin", "P"))
        code_, out = outil("run", d)
        assert code_ == 0 and program_output(out) == ["11"], out
        return appels(outil, r)

    assert relance() == ([], 1)
    shutil.copy(os.path.join(objets, "vi_Plus.o"), os.path.join(objets, "vi_Double.o"))
    assert relance() == (["gen/vi_Double.cpp"], 1)
    os.remove(os.path.join(objets, "vi_Plus.o.filaire"))
    assert relance() == (["gen/vi_Plus.cpp"], 1)
    with open(os.path.join(objets, "main.o.filaire"), "w", encoding="utf-8") as f:
        f.write("{ pas du JSON")
    assert relance() == (["gen/main.cpp"], 1)
    os.remove(os.path.join(objets, "vi_Main.o"))
    assert relance() == (["gen/vi_Main.cpp"], 1)
    # Un fichier étranger dans le dossier des objets n'y reste pas.
    with open(os.path.join(objets, "vieux.o"), "w", encoding="utf-8") as f:
        f.write("x")
    assert relance() == ([], 1)
    assert "vieux.o" not in os.listdir(objets)


def test_une_erreur_n_empeche_pas_de_reprendre_le_reste(tmp_path):
    """Un source qui ne compile pas : l'erreur va à son bloc, l'édition de liens n'est pas tentée ; une fois
    corrigé, lui seul est recompilé."""
    outil = Outil(tmp_path)

    def avec(texte):
        return projet(tmp_path, Plus=(
            [rd("n1", "v1", 20, 40), code("n3", 160, 40, texte, inputs=[("x", "x", "f64")], outputs=[("y", "y", "f64")]), wr("n4", "v2", 460, 60)],
            [wire(1, ("n1", "out"), ("n3", "x")), wire(3, ("n3", "y"), ("n4", "in"))],
            [var("v1", "x", "f64", scope="in", default=0), var("v2", "y", scope="out")]))

    d = avec("y = x + 1;")
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["11"], out
    r = repere(outil)
    avec("y = x + inconnue;")
    code_, out = outil("run", d)
    assert code_ == 1 and "Échec de la compilation" in out, out
    erreurs = diagnostics(out)
    assert len(erreurs) == 1 and "Plus / n3" in erreurs[0][0] and "inconnue" in erreurs[0][1], out
    assert appels(outil, r) == (["gen/vi_Plus.cpp"], 0)
    assert not os.path.exists(os.path.join(d, "build", "obj", "release", "vi_Plus.o.filaire"))
    r = repere(outil)
    avec("y = x + 2;")
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["12"] and appels(outil, r) == (["gen/vi_Plus.cpp"], 1), out


def test_les_avertissements_d_un_objet_repris_restent(tmp_path):
    """Un avertissement du compilateur dans un source qui n'est pas recompilé reste signalé sur son bloc."""
    outil = Outil(tmp_path)

    def avec(depart):
        return projet(tmp_path, Main=principal(depart), Plus=(
            [rd("n1", "v1", 20, 40), code("n3", 160, 40, "#warning à revoir\ny = x + 1;", inputs=[("x", "x", "f64")], outputs=[("y", "y", "f64")]),
             wr("n4", "v2", 460, 60)],
            [wire(1, ("n1", "out"), ("n3", "x")), wire(3, ("n3", "y"), ("n4", "in"))],
            [var("v1", "x", "f64", scope="in", default=0), var("v2", "y", scope="out")]))

    d = avec(5)
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["11"], out
    premiers = diagnostics(out, "avertissement de compilation")
    assert len(premiers) == 1 and "Plus / n3" in premiers[0][0] and "revoir" in premiers[0][1], out
    marque = json.load(open(os.path.join(d, "build", "obj", "release", "vi_Plus.o.filaire"), encoding="utf-8"))
    assert "revoir" in marque["output"]
    # Main change, Plus non : son avertissement est rendu de même, sans que le compilateur le redise.
    r = repere(outil)
    avec(6)
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["13"], out
    assert appels(outil, r) == (["gen/vi_Main.cpp"], 1)
    assert diagnostics(out, "avertissement de compilation") == premiers
    assert "gen/vi_Plus.cpp:" not in out   # ce que le compilateur avait écrit n'est pas réaffiché, seul le diagnostic l'est


def test_blocs_cpp_du_projet_et_leurs_en_tetes(tmp_path):
    """Un bloc C++ du projet a son objet, blocs_<nom>.o. Son en-tête modifié fait recompiler ce qui l'inclut :
    le bloc et le VI qui s'en sert, pas le reste."""
    outil = Outil(tmp_path)
    d = shutil.copytree(os.path.join(ROOT, "examples", "DemoBlocsCpp"), tmp_path / "DemoBlocsCpp")
    code_, out = outil("run", str(d))
    assert code_ == 0, out
    sortie = program_output(out)
    assert appels(outil) == (["../blocs/geometrie.cpp", "gen/main.cpp", "gen/vi_Triangle.cpp"], 1)
    assert os.path.exists(d / "build" / "obj" / "release" / "blocs_geometrie.o")

    def apres(fichier):
        r = repere(outil)
        chemin = d / "blocs" / fichier
        chemin.write_text(chemin.read_text(encoding="utf-8") + "\n// une remarque de plus\n", encoding="utf-8")
        code_, out = outil("run", str(d))
        assert code_ == 0 and program_output(out) == sortie, out
        return appels(outil, r)

    assert apres("geometrie.cpp") == (["../blocs/geometrie.cpp"], 1)
    assert apres("geometrie.h") == (["../blocs/geometrie.cpp", "gen/vi_Triangle.cpp"], 1)
    # Un fichier que rien n'inclut : l'exécutable est refait (l'empreinte du projet a changé), aucun objet.
    (d / "blocs" / "notes.h").write_text("// rien\n", encoding="utf-8")
    r = repere(outil)
    code_, out = outil("run", str(d))
    assert code_ == 0 and appels(outil, r) == ([], 1), out


def facade_lente(tmp_path, pause):
    """Un g++ qui note le début et la fin de chacune de ses compilations, et s'attarde sur chacune."""
    d = tmp_path / "lente"
    d.mkdir()
    journal = d / "journal.txt"
    journal.touch()
    script = d / "g++"
    script.write_text(
        "#!/bin/sh\n"
        'case " $* " in\n'
        f'  *" -c "*) echo "debut $$" >> "{journal}"; sleep {pause}; {shutil.which("g++")} "$@"; code=$?; echo "fin $$" >> "{journal}"; exit $code;;\n'
        "esac\n"
        f'exec {shutil.which("g++")} "$@"\n', encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script), journal


def plus_a_la_fois(journal):
    """Le plus grand nombre de compilations en cours en même temps, d'après le journal."""
    en_cours = plus = 0
    for ligne in journal.read_text(encoding="utf-8").splitlines():
        en_cours += 1 if ligne.startswith("debut") else -1
        plus = max(plus, en_cours)
    return plus


def test_plusieurs_compilations_a_la_fois(tmp_path):
    """Les sources se compilent à plusieurs à la fois (FILAIRE_JOBS, ou le nombre de cœurs) ; ce que le
    compilateur en dit sort dans l'ordre des sources, quel que soit celui où elles finissent."""
    import subprocess
    from harness import BINARY, DEV_ARGS
    gxx, journal = facade_lente(tmp_path, 0.4)
    d = projet(tmp_path)

    def lance(jobs):
        journal.write_text("", encoding="utf-8")
        e = dict(os.environ, FILAIRE_GXX=gxx, FILAIRE_JOBS=str(jobs))
        t0 = time.time()
        r = subprocess.run([BINARY, "run", *DEV_ARGS, d, "--rebuild"], capture_output=True, text=True, timeout=180, env=e, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr, time.time() - t0

    code_, un, duree_un = lance(1)
    assert code_ == 0 and program_output(un) == ["11"], un
    assert plus_a_la_fois(journal) == 1
    code_, quatre, duree_quatre = lance(4)
    assert code_ == 0 and program_output(quatre) == ["11"], quatre
    assert plus_a_la_fois(journal) == 4
    assert duree_quatre < duree_un - 0.6, (duree_un, duree_quatre)   # quatre pauses de 0,4 s de front au lieu de se suivre
    # Les mêmes commandes, dans le même ordre.
    commandes = lambda texte: [l for l in texte.splitlines() if " -c " in l or " -o bin/" in l]
    assert commandes(un) == commandes(quatre) and len(commandes(un)) == 5


def test_arret_pendant_la_compilation(tmp_path, monkeypatch):
    """« Arrêter » pendant la compilation arrête les compilateurs en cours, et n'en lance pas d'autres."""
    gxx, journal = facade_lente(tmp_path, 30)
    projet(tmp_path / "ws")
    monkeypatch.setenv("FILAIRE_GXX", gxx)
    monkeypatch.setenv("FILAIRE_JOBS", "2")
    with Server(workspace=str(tmp_path / "ws")) as srv:
        code_, res = srv.post("/api/build", {"project": "P", "run": True})
        assert code_ == 200 and res["ok"], res
        for _ in range(200):
            if journal.read_text(encoding="utf-8").count("debut") >= 2:
                break
            time.sleep(0.05)
        assert journal.read_text(encoding="utf-8").count("debut") == 2
        t0 = time.time()
        srv.post("/api/job/stop", {})
        st, entries = srv.wait_job(timeout=20)
        assert time.time() - t0 < 5
        assert not st["ok"] and any(e["k"] == "err" and "Compilation arrêtée" in e["t"] for e in entries), entries
        time.sleep(0.3)
        assert journal.read_text(encoding="utf-8").count("debut") == 2   # les deux autres sources n'ont pas été lancés
