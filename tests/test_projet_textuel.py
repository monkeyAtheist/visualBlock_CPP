"""Un projet purement textuel (« kind » : « text ») : du C et du C++ écrits à la main, dans code/ et ses sous-dossiers, avec leur
propre main. Le créer, le compiler, l'exécuter ; ce que le compilateur et l'éditeur de liens reprochent, rendu à sa ligne ; les
dossiers ; les sources laissées hors du programme. L'exécutable de Windows, sous Wine : tests/test_windows.py.

    python3 -m pytest tests/test_projet_textuel.py
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import ROOT, Server, ecrit
from test_core import cli


def pose(d, fichiers, **manifeste):
    """Un projet textuel sur le disque : {« capteurs/sonde.cpp » : texte}, et ce que dit son project.json."""
    os.makedirs(d, exist_ok=True)
    ecrit(os.path.join(d, "project.json"), {"format": 3, "name": os.path.basename(d), "kind": "text", "type": "exe", **manifeste})
    for nom, texte in fichiers.items():
        chemin = os.path.join(d, "code", nom)
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        ecrit(chemin, texte)
    return d


def manifeste(d):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture()
def srv(tmp_path):
    """Un serveur dont le workspace n'a qu'un projet, à diagrammes : les exemples n'y sont pas."""
    ws = tmp_path / "ws"
    os.makedirs(ws / "Diagramme")
    ecrit(str(ws / "Diagramme" / "project.json"), {"format": 1, "name": "Diagramme", "type": "exe", "main": "Main"})
    ecrit(str(ws / "Diagramme" / "Main.vi.json"), {"format": 1, "description": "", "diagram": {"nodes": [], "wires": []}})
    with Server(workspace=str(ws)) as s:
        yield s


def etat(srv, projet):
    return next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == projet)


def noms(srv, projet):
    return [f["name"] for f in etat(srv, projet)["files"]]


def execute(srv, projet, run=True, **corps):
    code, r = srv.post("/api/build", {"project": projet, "run": run, "args": [], **corps})
    assert code == 200 and "job" in r, r
    return srv.wait_job()


def sortie(entrees):
    return "".join(e["t"] for e in entrees if e["k"] == "out")


# --- créer, compiler, exécuter ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sorte, fichier", [("cpp", "main.cpp"), ("c", "main.c")])
def test_creer_et_executer(srv, sorte, fichier):
    """Un projet neuf a son main, et s'exécute tel quel ; un second lancement ne recompile rien ; rien d'un VI n'y est."""
    assert srv.post("/api/project/create", {"name": "Neuf", "kind": sorte})[0] == 200
    d = os.path.join(srv.workspace, "Neuf")
    assert {k: manifeste(d)[k] for k in ("format", "name", "kind", "type")} == {"format": 3, "name": "Neuf", "kind": "text", "type": "exe"}
    assert os.listdir(os.path.join(d, "code")) == [fichier] and not [n for n in os.listdir(d) if n.endswith(".vi.json")]
    e = etat(srv, "Neuf")
    assert (e["kind"], e["vis"], e["main"], noms(srv, "Neuf")) == ("text", [], "", [fichier])
    assert e["files"][0]["entry"] == 4
    assert "kind" not in etat(srv, "Diagramme")
    assert srv.get("/api/state")[1]["active"] == "Neuf"
    fin, entrees = execute(srv, "Neuf")
    assert fin["ok"] and sortie(entrees) == "Bonjour !\n", entrees
    assert any("Déjà compilé" in x["t"] for x in execute(srv, "Neuf")[1])
    assert srv.post("/api/check", {"project": "Neuf"})[1]["diagnostics"] == []
    # Ce qui ne vaut que pour un diagramme est refusé, et le dit.
    code, r = srv.post("/api/vi/create", {"project": "Neuf", "vi": "Main"})
    assert code == 400 and "projet textuel" in r["error"]
    code, r = srv.post("/api/face/run", {"project": "Neuf", "vi": "Main"})
    assert code == 400 and "projet textuel" in r["error"]


def test_ce_qui_n_est_pas_un_projet(srv):
    for corps in ({"kind": "rust"}, {"kind": "cpp", "output": "sys"}, {"name": "a/b", "kind": "c"}):
        code, r = srv.post("/api/project/create", {"name": "X", **corps})
        assert code == 400, r
    assert not os.path.exists(os.path.join(srv.workspace, "X"))


def test_en_ligne_de_commande(tmp_path):
    d = pose(str(tmp_path / "P"), {"main.cpp": '#include <iostream>\nint main(int argc, char** argv) { std::cout << argc << " " << argv[1] << "\\n"; return 3; }\n'})
    assert cli("check", d) == (0, "Projet textuel « P » : 1 source à compiler.\n")
    code, r = cli("run", d, "--", "été")
    assert code == 3 and r.endswith("2 été\n"), r
    assert "n'a pas de code à générer" in cli("gen", d)[1]
    for refus in (("run", d, "--face", "Main"), ("run", d, "--sortie", "dll"), ("diagnose", d, "/dev/null")):
        code, r = cli(*refus)
        assert code == 1 and r.startswith("Erreur : "), r


def test_l_exemple(tmp_path):
    """DemoTextuel : du C++ et du C, quatre dossiers. Ce que son code calcule de son fichier est refait ici ; chaque source
    passe sans un avertissement, par le compilateur de Linux et par MinGW-w64 quand il est là."""
    d = str(tmp_path / "DemoTextuel")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoTextuel"), d)
    code, out = cli("run", d, "--", "code/donnees/temperatures.csv", "10")
    assert code == 0, out[-1500:]
    with open(os.path.join(d, "code", "donnees", "temperatures.csv"), encoding="utf-8") as f:
        releves = [ligne.split(";") for ligne in f.read().splitlines() if re.match(r"\d", ligne)]
    valeurs = [float(v) for _, v in releves]
    moyenne = sum(valeurs) / len(valeurs)
    ecart = (sum((v - moyenne) ** 2 for v in valeurs) / len(valeurs)) ** 0.5
    assert f"\n{len(valeurs)} relevés lus dans code/donnees/temperatures.csv\n" in out
    for nom, valeur, heure in (("minimum", min(valeurs), releves[valeurs.index(min(valeurs))][0]), ("maximum", max(valeurs), releves[valeurs.index(max(valeurs))][0]),
                               ("moyenne", moyenne, ""), ("écart type", ecart, "")):
        assert re.search(rf"^  {nom} +{valeur:.1f} °C{' à ' + heure if heure else ''}$", out, re.M), (nom, valeur, heure, out[-900:])
    barres = re.findall(r"^ *(\d+\.\d) à +(\d+\.\d) \|(#*) *(\d+)$", out, re.M)
    assert len(barres) == 10 and sum(int(n) for *_, n in barres) == len(valeurs), out[-900:]
    assert (float(barres[0][0]), float(barres[-1][1])) == (min(valeurs), max(valeurs))
    assert cli("run", d, "--", "absent.csv")[0] == 1

    include = [a for dossier, _, noms in os.walk(os.path.join(d, "code")) if any(n.endswith(".h") for n in noms) for a in ("-I", dossier)]
    for gxx, gcc in (("g++", "gcc"), ("x86_64-w64-mingw32-g++", "x86_64-w64-mingw32-gcc")):
        if not shutil.which(gxx):
            continue
        for dossier, _, noms_ in os.walk(os.path.join(d, "code")):
            for n in noms_:
                if n.endswith((".c", ".cpp")):
                    compilateur = [gcc, "-std=gnu11"] if n.endswith(".c") else [gxx, "-std=c++17"]
                    r = subprocess.run([*compilateur, "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror", "-O2", *include, "-c", os.path.join(dossier, n), "-o", str(tmp_path / "essai.o")],
                                       capture_output=True, text=True)
                    assert r.returncode == 0 and not r.stderr, (n, r.stderr[:2000])


def test_les_options_de_sa_compilation(tmp_path):
    """Ses sources se compilent comme partout : ni -fwrapv, ni FL_DEBUG, ni le runtime de Filaire."""
    d = pose(str(tmp_path / "P"), {"main.cpp": "#ifdef FL_DEBUG\n#error non\n#endif\nint main() {}\n"})
    code, r = cli("build", d, "--debug")
    assert code == 0 and "-fwrapv" not in r and "FL_DEBUG" not in r and "-g -O0" in r and "-I gen" not in r, r
    assert sorted(os.listdir(os.path.join(d, "build", "gen"))) == ["fl_console.cpp"]


def test_des_dossiers(tmp_path):
    """Des sources de même nom dans deux dossiers, en C et en C++ ; un en-tête trouvé où qu'il soit, ou par son chemin."""
    d = pose(str(tmp_path / "P"), {
        "main.cpp": '#include <iostream>\n#include "sonde.h"\n#include "calcul/outils.h"\n#include "reseau/outils.h"\n'
                    'int main() { std::cout << lire() << " " << calcul::f() << " " << reseau::f() << "\\n"; }\n',
        "capteurs/usb/sonde.h": '#pragma once\n#ifdef __cplusplus\nextern "C"\n#endif\nint lire(void);\n',
        "capteurs/usb/sonde.c": '#include "sonde.h"\nint lire(void) { int class = 7; return class; }\n',
        "calcul/outils.h": "#pragma once\nnamespace calcul { int f(); }\n",
        "calcul/outils.cpp": '#include "outils.h"\nint calcul::f() { return 8; }\n',
        "reseau/outils.h": "#pragma once\nnamespace reseau { int f(); }\n",
        "reseau/outils.cpp": '#include "outils.h"\nint reseau::f() { return 9; }\n',
        ".git/config.h": "#error non\n", "calcul/notes.txt": "à faire\n"})
    code, r = cli("run", d)
    assert code == 0 and r.endswith("7 8 9\n"), r
    assert "-I ../code -I ../code/calcul -I ../code/capteurs/usb -I ../code/reseau" in r and ".git" not in r, r
    # Un en-tête changé ne recompile que ceux qui le lisent.
    ecrit(os.path.join(d, "code", "reseau", "outils.h"), "#pragma once\nnamespace reseau { int f(); }\n// changé\n")
    r = cli("run", d)[1]
    assert "-c ../code/reseau/outils.cpp" in r and "-c ../code/main.cpp" in r and "-c ../code/calcul/outils.cpp" not in r, r


def test_la_sortie_part_aussitot(srv):
    """Une question posée par printf s'affiche avant la réponse, et ce qui est écrit avant une faute n'est pas perdu."""
    pose(os.path.join(srv.workspace, "Question"), {"main.c": '#include <stdio.h>\n#include <stdlib.h>\nint main(void)\n{\n    int n = 0;\n    printf("Nombre ? ");\n'
                                                             '    if (scanf("%d", &n) != 1) return 1;\n    printf("double : %d", 2 * n);\n    abort();\n}\n'})
    assert srv.post("/api/build", {"project": "Question", "run": True, "args": []})[0] == 200
    lu, depuis, limite = "", 0, time.time() + 30
    while "Nombre ? " not in lu and time.time() < limite:
        j = srv.get(f"/api/job?since={depuis}")[1]
        lu, depuis = lu + sortie(j["entries"]), j["next"]
        time.sleep(0.02)
    assert lu == "Nombre ? "
    assert srv.post("/api/job/input", {"text": "21\n"})[0] == 200
    fin, entrees = srv.wait_job()
    assert not fin["ok"] and sortie(entrees).endswith("double : 42"), entrees


def test_une_dll_et_une_bibliotheque(srv, tmp_path):
    """Le projet neuf qui produit une DLL ou une bibliothèque statique se compile ; ses fonctions s'appellent."""
    for sorte, sortie_, nom in (("cpp", "dll", "Ma Mesure"), ("c", "lib", "Math")):
        assert srv.post("/api/project/create", {"name": nom, "kind": sorte, "output": sortie_})[0] == 200
        fin, entrees = execute(srv, nom)
        assert fin["ok"] and any("ne s'exécute pas seule" in e["t"] for e in entrees), entrees
    so = os.path.join(srv.workspace, "Ma Mesure", "build", "bin", "libMa_Mesure.so")
    assert ctypes.CDLL(so).ma_mesure_additionner(2, 3) == 5
    code = os.path.join(srv.workspace, "Math", "code")
    assert sorted(os.listdir(code)) == ["math_lib.c", "math_lib.h"]      # « math.h » masquerait celui du C
    ecrit(str(tmp_path / "a.cpp"), '#include "math_lib.h"\nint main() { return math_lib_additionner(2, 3); }\n')
    exe = str(tmp_path / "a")
    subprocess.run(["g++", "-I", code, str(tmp_path / "a.cpp"), os.path.join(srv.workspace, "Math", "build", "bin", "libMath.a"), "-o", exe], check=True)
    assert subprocess.run([exe]).returncode == 5


# --- ce qui est signalé -------------------------------------------------------------------------------------------------

def fautes(srv, projet, **corps):
    return execute(srv, projet, run=False, **corps)[0]["diagnostics"]


def test_les_erreurs_a_leur_ligne(srv):
    """Chaque source en faute dit les siennes, dans un sous-dossier comme ailleurs, et dans un en-tête pris par « .. »."""
    pose(os.path.join(srv.workspace, "Fautes"), {
        "main.cpp": "int main()\n{\n    return absent;\n}\n",
        "a/b/x.cpp": '#include "../y.h"\nint x() { return 1; }\n',
        "a/y.h": "#pragma once\n\nint y( { return 2; }\n"})
    lignes = {(d["file"], d["line"]) for d in fautes(srv, "Fautes") if d["severity"] == "error"}
    assert {("main.cpp", 3), ("a/y.h", 3)} <= lignes, lignes


@pytest.mark.parametrize("debogage", [False, True])
def test_l_edition_de_liens(srv, debogage):
    """Une fonction que personne ne définit : la ligne où elle est appelée ; deux fois définie : la source de trop."""
    pose(os.path.join(srv.workspace, "Liens"), {
        "main.cpp": "int fantome(int);\n\nint main()\n{\n    return fantome(1);\n}\n",
        "un/a.cpp": "\nint jumelle() { return 1; }\n", "deux/b.cpp": "\n\nint jumelle() { return 2; }\n"})
    vu = [(d["file"], d["line"], d["message"]) for d in fautes(srv, "Liens", debug=debogage)]
    assert any(f == "main.cpp" and n == 5 and "fantome(int)" in m for f, n, m in vu), vu
    assert any(f == "un/a.cpp" and n == 2 and "multiple definition" in m for f, n, m in vu), vu


def test_pas_de_main(srv):
    d = pose(os.path.join(srv.workspace, "Sans"), {"a.cpp": '// int main() {}\n#if 0\nint main() {}\n#endif\nconst char* s = "int main() {}";\nint main(int, char**);\nstruct S { int main() { return 1; } };\n'})
    avis = srv.post("/api/check", {"project": "Sans"})[1]["diagnostics"]
    assert [(x["severity"], x["message"]) for x in avis] == [("warning", "Aucune source du projet ne définit main : c'est par elle qu'un programme commence.")]
    assert [x["message"] for x in fautes(srv, "Sans")] == ["Aucune source du projet ne définit main : c'est par elle qu'un programme commence."]
    # Une bibliothèque n'en a pas besoin ; un main écrit autrement compte.
    assert srv.post("/api/project/output", {"project": "Sans", "type": "lib"})[0] == 200
    assert srv.post("/api/check", {"project": "Sans"})[1]["diagnostics"] == []
    assert srv.post("/api/project/output", {"project": "Sans", "type": "exe"})[0] == 200
    for texte in ("auto main() -> int { return 0; }\n", 'extern "C" {\nint main(void)\n{ return 0; }\n}\n', "int main() try { return 0; } catch (...) { return 1; }\n"):
        ecrit(os.path.join(d, "code", "a.cpp"), texte)
        assert srv.post("/api/check", {"project": "Sans"})[1]["diagnostics"] == [], texte


def test_deux_main_et_ce_qu_on_exclut(srv):
    """Deux main sont signalés à leur ligne ; la source en trop se laisse hors du programme, seule ou avec son dossier ; un
    fichier renommé, déplacé ou supprimé emporte ce réglage."""
    d = pose(os.path.join(srv.workspace, "Deux"), {"main.cpp": "int main() { return 0; }\n", "essais/vieux.cpp": "#include <cstdio>\n\nint main() { return 1; }\n",
                                                    "outil.cpp": "#ifdef ESSAI\nint main() { return 2; }\n#endif\n"})
    avis = srv.post("/api/check", {"project": "Deux"})[1]["diagnostics"]
    assert [(x["file"], x["line"]) for x in avis] == [("main.cpp", 1)] and "essais/vieux.cpp" in avis[0]["message"], avis
    assert srv.post("/api/code/exclude", {"project": "Deux", "name": "essais/vieux.cpp"})[0] == 200
    assert manifeste(d)["exclude"] == ["essais/vieux.cpp"]
    assert [f["name"] for f in etat(srv, "Deux")["files"] if f.get("excluded")] == ["essais/vieux.cpp"]
    assert srv.post("/api/check", {"project": "Deux"})[1]["diagnostics"] == []
    fin, entrees = execute(srv, "Deux")
    assert fin["ok"] and not any("vieux" in e["t"] for e in entrees), entrees
    assert srv.post("/api/code/exclude", {"project": "Deux", "name": "outil.cpp"})[0] == 200         # un autre, qui ne bouge pas
    for renomme, attendu in ((("essais/vieux.cpp", "essais/ancien.cpp", False), ["essais/ancien.cpp", "outil.cpp"]),
                             (("essais", "archives/2026", True), ["archives/2026/ancien.cpp", "outil.cpp"])):
        nom, nouveau, dossier = renomme
        assert srv.post("/api/code/rename", {"project": "Deux", "name": nom, "newName": nouveau, "folder": dossier})[0] == 200
        assert manifeste(d)["exclude"] == attendu
    assert srv.post("/api/code/exclude", {"project": "Deux", "name": "outil.cpp", "excluded": False})[0] == 200
    # Le dossier entier, puis un de ses fichiers, qui ne peut pas y revenir seul.
    assert srv.post("/api/code/exclude", {"project": "Deux", "name": "archives"})[0] == 200
    assert manifeste(d)["exclude"] == ["archives"]
    code, r = srv.post("/api/code/exclude", {"project": "Deux", "name": "archives/2026/ancien.cpp", "excluded": False})
    assert code == 400 and "« archives »" in r["error"]
    assert srv.post("/api/code/delete", {"project": "Deux", "name": "archives", "folder": True})[0] == 200
    assert "exclude" not in manifeste(d)
    code, r = srv.post("/api/code/exclude", {"project": "Deux", "name": "absent.cpp"})
    assert code == 400 and "n'a pas de « code/absent.cpp »" in r["error"]


def test_un_dossier_exclu_ne_donne_pas_ses_en_tetes(srv):
    """Une ancienne version gardée à côté, hors du programme : son en-tête ne passe plus devant celui du même nom, et le
    programme se recompile. Il reste à qui le nomme avec son dossier."""
    d = pose(os.path.join(srv.workspace, "Versions"), {
        "main.cpp": '#include <cstdio>\n#include "sonde.h"\n\nint main() { std::printf("%d\\n", VERSION); return 0; }\n',
        "ancien/sonde.h": "#pragma once\n#define VERSION 1\n", "capteurs/sonde.h": "#pragma once\n#define VERSION 2\n"})
    assert sortie(execute(srv, "Versions")[1]) == "1\n"
    assert srv.post("/api/code/exclude", {"project": "Versions", "name": "ancien"})[0] == 200
    assert sortie(execute(srv, "Versions")[1]) == "2\n"
    ecrit(os.path.join(d, "code", "main.cpp"), '#include <cstdio>\n#include "ancien/sonde.h"\n\nint main() { std::printf("%d\\n", VERSION); return 0; }\n')
    assert sortie(execute(srv, "Versions")[1]) == "1\n"


def test_sans_source(srv):
    pose(os.path.join(srv.workspace, "Vide"), {"seul.h": "#pragma once\n"})
    assert [x["severity"] for x in srv.post("/api/check", {"project": "Vide"})[1]["diagnostics"]] == ["error"]
    code, r = srv.post("/api/build", {"project": "Vide", "run": True, "args": []})
    assert code == 200 and not r["ok"] and "aucune source à compiler" in r["error"]


# --- les fichiers et les dossiers ---------------------------------------------------------------------------------------

def test_les_dossiers_par_le_serveur(srv):
    """Créer, renommer, déplacer, supprimer un dossier ; un fichier créé dans un dossier qui n'existe pas encore ; les noms
    refusés ; un dossier vide se voit ; la corbeille garde tout."""
    d = pose(os.path.join(srv.workspace, "P"), {"main.cpp": "int main() {}\n"})

    def poste(route, **corps):
        return srv.post("/api/code/" + route, {"project": "P", **corps})
    assert poste("folder", name="capteurs")[0] == 200
    assert [f["name"] for f in etat(srv, "P")["folders"]] == ["capteurs"]
    for nom in ("capteurs", "Capteurs", "a b", "é", "../x", "a//b", "/a", "a/", "", "con", ".cache", "main.cpp"):
        assert poste("folder", name=nom)[0] == 400, nom
    assert poste("create", name="capteurs/usb/sonde.h")[0] == 200
    assert poste("create", name="capteurs/usb/sonde.cpp")[0] == 200
    lit = lambda nom: open(os.path.join(d, "code", nom), encoding="utf-8").read()
    assert lit("capteurs/usb/sonde.h") == "#pragma once\n\n" and lit("capteurs/usb/sonde.cpp") == '#include "sonde.h"\n\n'
    for nom in ("Capteurs/x.cpp", "capteurs/usb/SONDE.cpp", "main.cpp/x.cpp", "../x.cpp", "capteurs/../../x.cpp", "string.h", "sous/string.h", "x.exe", "capteurs/usb"):
        assert poste("create", name=nom)[0] == 400, nom
    # Dans un projet textuel, main.cpp, fl_x.h et les textes sont à l'utilisateur.
    for nom in ("fl_mien.h", "vi_mien.h", "LISEZMOI.md", "capteurs/donnees.csv", "2048.c", "outils.inl"):
        assert poste("create", name=nom)[0] == 200, nom
    sortes = {f["name"]: f["kind"] for f in etat(srv, "P")["files"]}
    assert (sortes["LISEZMOI.md"], sortes["capteurs/donnees.csv"], sortes["outils.inl"], sortes["2048.c"]) == ("text", "text", "header", "c")
    for nom, nouveau in (("capteurs", "capteurs/dedans"), ("capteurs", "Capteurs/dedans"), ("capteurs", "a b"), ("capteurs", "main.cpp"), ("absent", "ailleurs")):
        assert poste("rename", name=nom, newName=nouveau, folder=True)[0] == 400, (nom, nouveau)
    assert poste("delete", name="absent", folder=True)[0] == 400
    assert poste("rename", name="capteurs", newName="mesure/capteurs", folder=True)[0] == 200
    assert "mesure/capteurs/usb/sonde.h" in noms(srv, "P")
    assert poste("rename", name="mesure/capteurs/usb/sonde.h", newName="sonde.h")[0] == 200
    assert poste("rename", name="mesure", newName="Mesure", folder=True)[0] == 200    # la casse seule change
    assert poste("rename", name="sonde.h", newName="main.cpp")[0] == 400
    assert srv.get("/api/code?project=P&name=sonde.h")[1]["text"] == "#pragma once\n\n"
    assert srv.get("/api/code?project=P&name=../project.json")[0] == 400
    assert poste("delete", name="Mesure", folder=True)[0] == 200
    assert not [n for n in noms(srv, "P") if n.startswith("Mesure")]
    corbeille = os.path.join(srv.workspace, ".corbeille")
    garde = [os.path.join(r, f) for r, _, fs in os.walk(corbeille) for f in fs]
    assert any(p.endswith("sonde.cpp") for p in garde), garde


def test_les_textes_du_projet(srv):
    """Tous les textes d'un coup, pour la recherche ; ce que l'éditeur n'ouvre pas n'y est pas."""
    d = pose(os.path.join(srv.workspace, "P"), {"main.cpp": "int main() {}\n", "a/x.h": "#pragma once\r\nint x;\r\n"})
    with open(os.path.join(d, "code", "latin.c"), "wb") as f:
        f.write("/* été */".encode("latin-1"))
    code, r = srv.get("/api/code/texts?project=P")
    assert code == 200 and r["complete"]
    assert {f["name"]: f["text"] for f in r["files"]} == {"a/x.h": "#pragma once\nint x;\n", "main.cpp": "int main() {}\n"}
    un = next(f for f in r["files"] if f["name"] == "main.cpp")
    assert srv.post("/api/code/save", {"project": "P", "name": "main.cpp", "text": "int main() { return 0; }\n", "digest": un["digest"]})[0] == 200


def test_dans_un_projet_a_diagrammes(srv):
    """Les sous-dossiers valent aussi pour les fichiers libres : la fonction d'un en-tête rangé devient un bloc, qui s'exécute."""
    d = os.path.join(srv.workspace, "Diagramme")
    for nom, texte in (("calcul/outils.h", "#pragma once\nint doubler(int n);\n"), ("calcul/outils.cpp", '#include "outils.h"\nint doubler(int n) { return 2 * n; }\n')):
        os.makedirs(os.path.join(d, "code", "calcul"), exist_ok=True)
        ecrit(os.path.join(d, "code", nom), texte)
    blocs = {b["id"]: b for b in srv.get("/api/blocks?project=Diagramme")[1]["blocks"]}
    b, b0 = blocs["fn.doubler"], blocs["const.i32"]["outputs"][0]["id"]
    assert b["includes"] == ['"calcul/outils.h"'] and b["group"] == "calcul/outils.h"
    vi = {"format": 1, "description": "", "diagram": {"nodes": [
        {"id": "n0", "type": "const.i32", "x": 0, "y": 0, "props": {"value": 21}},
        {"id": "n1", "type": "fn.doubler", "x": 200, "y": 0, "props": {}},
        {"id": "n2", "type": "console.print", "x": 400, "y": 0, "props": {}}],
        "wires": [{"id": "w1", "from": ["n0", b0], "to": ["n1", "n"]}, {"id": "w2", "from": ["n1", b["outputs"][0]["id"]], "to": ["n2", "x"]}]}}
    ecrit(os.path.join(d, "Main.vi.json"), vi)
    code, r = cli("check", d)
    assert code == 0, r
    code, r = cli("run", d)
    assert code == 0 and "42" in r, r
    assert srv.post("/api/code/create", {"project": "Diagramme", "name": "calcul/main.cpp"})[0] == 400
    assert srv.post("/api/code/create", {"project": "Diagramme", "name": "calcul/notes.txt"})[0] == 400
    # Chaque source y est du programme : on n'en laisse pas dehors.
    code, r = srv.post("/api/code/exclude", {"project": "Diagramme", "name": "calcul/outils.cpp"})
    assert code == 400 and "projet textuel" in r["error"]


# --- le manifeste -------------------------------------------------------------------------------------------------------

def test_le_manifeste(srv):
    """Copié, renommé, changé de sortie, un projet textuel le reste ; une sorte inconnue est dite ; ce qu'un projet textuel aurait
    d'un diagramme est laissé de côté, pas son IHM (tests/test_ihm_textuelle.py)."""
    pose(os.path.join(srv.workspace, "P"), {"main.cpp": "int main() {}\n"}, main="Main", exports=["A"], ihm={"kind": "web"})
    ecrit(os.path.join(srv.workspace, "P", "Main.vi.json"), {"format": 1, "diagram": {"nodes": [], "wires": []}})
    e = etat(srv, "P")
    assert (e["vis"], e["main"], e["exports"], e["ihm"]) == ([], "", [], "web")
    assert srv.post("/api/project/duplicate", {"project": "P", "newName": "Q"})[0] == 200
    assert srv.post("/api/project/rename", {"project": "Q", "newName": "R"})[0] == 200
    assert srv.post("/api/project/output", {"project": "R", "type": "dll"})[0] == 200
    m = manifeste(os.path.join(srv.workspace, "R"))
    assert (m["format"], m["kind"], m["name"], m["type"]) == (3, "text", "R", "dll")
    pose(os.path.join(srv.workspace, "S"), {}, kind="bizarre")
    assert any("« bizarre »" in x["message"] for x in srv.post("/api/check", {"project": "S"})[1]["diagnostics"])
    assert "kind" not in etat(srv, "S")
