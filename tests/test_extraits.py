"""Les extraits de code : ceux de l'outil (web/js/snippets.js), tous compilés, avec les modèles d'un fichier neuf
(web/js/skeletons.js), et ceux que l'utilisateur garde (src/snippets.cpp), dans le fichier « extraits.json » voisin de ses
préférences. Leur texte et leur insertion : tests/code.test.mjs ; leurs écrans : tests/test_ui_aides.py.

    python3 -m pytest tests/test_extraits.py
"""
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server

STRICT = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror", "-fsyntax-only"]


@pytest.fixture(scope="module")
def extraits(tmp_path_factory):
    """Un fichier par extrait et par langue ; un en-tête a la source qui l'inclut deux fois."""
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/extraits.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    dossier = tmp_path_factory.mktemp("extraits")
    liste = json.loads(r.stdout)
    for e in liste:
        for nom, texte in [(e["fichier"], e["texte"]), *e.get("avec", [])]:
            (dossier / nom).write_text(texte, encoding="utf-8")
        e["source"] = e["fichier"]
        if e["fichier"].endswith(".h"):
            e["source"] = f"{e['fichier'][:-2]}.{e['langue']}"
            (dossier / e["source"]).write_text(f'#include "{e["fichier"]}"\n#include "{e["fichier"]}"\nint lire(int voie) {{ return voie; }}\n', encoding="utf-8")
    return dossier, liste


def compile_tout(dossier, liste, gcc, gxx):
    """Un seul passage par langue : les messages disent le fichier en faute."""
    for langue, exe, norme in (("c", gcc, "-std=gnu11"), ("cpp", gxx, "-std=c++17")):
        sources = [e["source"] for e in liste if e["langue"] == langue]
        assert len(sources) > 10
        r = subprocess.run([exe, norme, *STRICT, *sources], cwd=dossier, capture_output=True, text=True, timeout=300)
        assert r.returncode == 0 and not r.stderr, r.stderr


def test_ils_se_compilent(extraits):
    """Sous Linux, en C et en C++, sans un avertissement ; ceux qui demandent Windows sont à l'essai suivant."""
    dossier, liste = extraits
    assert {e["nom"] for e in liste if e["windows"]} == {"WinMain", "DllMain", "Ouvrir un port série (Windows)", "modèle winmain", "modèle dllmain"}
    assert [e["nom"] for e in liste if e.get("avec")] == ["modèle module", "modèle module", "modèle class"]
    compile_tout(dossier, [e for e in liste if not e["windows"]], "gcc", "g++")


def test_ils_se_compilent_pour_windows(extraits):
    if not shutil.which("x86_64-w64-mingw32-g++"):
        pytest.skip("MinGW-w64 absent")
    compile_tout(*extraits, "x86_64-w64-mingw32-gcc", "x86_64-w64-mingw32-g++")


# --- ceux de l'utilisateur ------------------------------------------------------------------------------------

def fichier(srv):
    return os.path.join(os.path.dirname(srv.config), "extraits.json")


def lu(srv):
    code, rep = srv.get("/api/snippets")
    assert code == 200, rep
    return rep


def garde(srv, extrait, ancien=""):
    return srv.post("/api/snippets/save", {"snippet": extrait, "was": ancien})


def noms(rep):
    return sorted(e["name"] for e in rep["snippets"])


def test_garder_corriger_retirer():
    """Un extrait gardé est là au lancement suivant ; il se renomme ; deux n'ont pas le même nom, à la casse près."""
    with Server() as srv:
        vide = lu(srv)
        assert (vide["snippets"], vide["values"], vide["file"]) == ([], {}, fichier(srv))
        assert not os.path.exists(fichier(srv))                       # rien n'est écrit tant qu'on ne garde rien
        journal = {"name": "Journal", "what": "Une ligne au journal", "code": 'log("{{message=départ}}");\n'}
        assert garde(srv, journal)[1]["snippets"] == [journal]
        garde(srv, {"name": "Attente", "code": "wait();\n"})
        for nom in ("Journal", "journal"):
            code, rep = garde(srv, {"name": nom, "code": "x"})
            assert code == 400 and "vous avez déjà un extrait « Journal »" in rep["error"]
        # Un autre lancement de l'outil, sur les mêmes préférences.
        srv.proc.terminate()
        srv.proc.wait(timeout=5)
        srv.start()
        assert noms(lu(srv)) == ["Attente", "Journal"]
        assert noms(garde(srv, {**journal, "name": "Trace"}, "Journal")[1]) == ["Attente", "Trace"]
        code, rep = garde(srv, journal, "Journal")
        assert code == 400 and "n'est plus dans vos extraits" in rep["error"]
        assert noms(srv.post("/api/snippets/delete", {"name": "Attente"})[1]) == ["Trace"]
        with open(fichier(srv), encoding="utf-8") as f:
            ecrit = json.load(f)
        assert ecrit["format"] == "filaire-snippets" and noms(ecrit) == ["Trace"]


def test_ce_que_retiennent_les_champs():
    """La société et l'auteur d'un en-tête de fichier : retenus d'une session à l'autre, effacés quand on les vide."""
    with Server() as srv:
        srv.post("/api/snippets/values", {"values": {"societe": "Essais & Cie\n12 rue du Port", "auteur": "Dupont"}})
        srv.proc.terminate()
        srv.proc.wait(timeout=5)
        srv.start()
        assert lu(srv)["values"] == {"societe": "Essais & Cie\n12 rue du Port", "auteur": "Dupont"}
        assert srv.post("/api/snippets/values", {"values": {"auteur": ""}})[1]["values"] == {"societe": "Essais & Cie\n12 rue du Port"}


def test_ce_qui_est_refuse():
    refus = [{"name": "", "code": "x"}, {"name": "Vide", "code": " \n"}, {"name": "x" * 201, "code": "x"}, {"name": "Sur\ndeux", "code": "x"},
             {"name": "Trop long", "code": "x" * 600000}, "pas un extrait"]
    with Server() as srv:
        for extrait in refus:
            code, rep = garde(srv, extrait)
            assert code == 400 and rep["error"], str(extrait)[:60]
        assert lu(srv)["snippets"] == []


def test_un_fichier_illisible_n_est_pas_ecrase():
    """« extraits.json » abîmé à la main : l'outil le dit, et n'y écrit rien."""
    with Server() as srv:
        os.makedirs(os.path.dirname(fichier(srv)), exist_ok=True)
        abime = '{ "format": "filaire-snippets", "snippets": [ { "name": "Précieux", '
        with open(fichier(srv), "w", encoding="utf-8") as f:
            f.write(abime)
        rep = lu(srv)
        assert rep["snippets"] == [] and "extraits.json" in rep["error"]
        assert garde(srv, {"name": "Autre", "code": "x"})[0] == 400
        assert srv.post("/api/snippets/values", {"values": {"auteur": "Dupont"}})[0] == 400
        with open(fichier(srv), encoding="utf-8") as f:
            assert f.read() == abime
