"""Les options d'un projet (src/options.h) : ce que « standard », « cstandard » et « build » de project.json changent à sa
compilation. Ce qu'ils disent se lit, s'écrit et se corrige sans rien perdre ; les choix des deux modes deviennent les bons
drapeaux ; les dossiers et les bibliothèques d'ailleurs servent, et comptent dans ce qui est à refaire ; les étapes tournent
avant et après ; ce qui est produit prend son nom, se copie, et « Nettoyer » ne retire que lui ; un projet en 32 bits trouve son
compilateur.
Ce que « Exécuter » lance, et le programme cible d'une DLL : tests/test_programme_cible.py. L'icône et la version, sous Windows :
tests/test_windows.py.

    python3 -m pytest tests/test_options_projet.py
"""
import json
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import Server, ecrit
from test_bibliotheque import EXEMPLE, banc_msvc
from test_code import code
from test_core import cli, make_project


def programme(root, texte='std::puts("bonjour");', nom="P", codes=None, **manifeste):
    """Un projet dont le VI principal est un seul nœud de code C++. codes : les fichiers de code/, par leur nom."""
    d = make_project(str(root), {"Main": ([code("c", 0, 0, "#include <cstdio>\n" + texte)], [])}, name=nom)
    for fichier, contenu in (codes or {}).items():
        os.makedirs(os.path.dirname(os.path.join(d, "code", fichier)), exist_ok=True)
        ecrit(os.path.join(d, "code", fichier), contenu)
    if manifeste:
        regle(d, **manifeste)
    return d


def lu(d):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def regle(d, **cles):
    data = lu(d)
    data.update(cles)
    ecrit(os.path.join(d, "project.json"), data)


def lignes(d, *options):
    """Ce que la compilation demande au compilateur : la ligne du VI principal, puis celle de l'édition de liens."""
    code_, out = cli("build", d, "--rebuild", *options)
    assert code_ == 0, out
    commandes = [x.split() for x in out.splitlines() if x.startswith("  ") and "g++" in x.split()[0]]
    return next(c for c in commandes if "gen/vi_Main.cpp" in c), commandes[-1], out


# --- lire et écrire ------------------------------------------------------------------------------------------------------------

def test_ecrire_et_relire(tmp_path):
    """Une option s'écrit dans project.json à sa place, une valeur vide ou d'office l'en retire, et ce que Filaire ne connaît pas
    y reste. Le format ne monte à 3 que pour un projet qui a des options."""
    with Server() as srv:
        d = programme(srv.workspace, nom="Reglages")
        regle(d, notes={"a": 1})
        avant = lu(d)

        def pose(attendu=200, **changements):
            st, r = srv.post("/api/project/options", {"project": "Reglages", "set": {k.replace("__", "."): v for k, v in changements.items()}})
            assert st == attendu, r
            return r

        def options():
            return next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "Reglages")["options"]
        assert options() == {}
        pose(run__args="--gain 2", build__defines=["-DBANC=1", " BANC=1 ", "", "SIMULE"], build__debug__optimize="g", build__includes=['"vendor\\include\\"'])
        assert lu(d) == {**avant, "format": 3, "build": {"defines": ["BANC=1", "SIMULE"], "includes": ["vendor/include"], "debug": {"optimize": "g"}},
                         "run": {"args": "--gain 2"}}
        assert list(lu(d)["build"]) == ["defines", "includes", "debug"] and options() == {"build": lu(d)["build"], "run": {"args": "--gain 2"}}
        # Dans un seul mode, ce qui vaut d'office se dit : « non » y contredit le « oui » des deux.
        pose(build__werror=True, build__debug__werror=False, build__warnings="default")
        assert lu(d)["build"]["werror"] is True and lu(d)["build"]["debug"] == {"optimize": "g", "werror": False} or lu(d)["build"]["debug"] == {"werror": False, "optimize": "g"}
        assert "warnings" not in lu(d)["build"]
        # Une clé inconnue, une valeur qui ne va pas : rien ne change, et la raison est dite.
        reste = lu(d)
        for cle, valeur, dit in (("build.optimise", "2", "optimise"), ("build.optimize", "9", "« 9 »"), ("build.version.number", "1.x", "1.2.0"), ("build.version.number", "1.70000", "1.2.0"),
                                 ("build.name", "a/b", "build.name"), ("build.name", "banc.EXE", "extension"), ("build.name", "libm.dll", "extension"),
                                 ("run.env", {"A=B": "1"}, "A=B"), ("build.defines", ["9X"], "9X"), ("build.libs", "user32", "liste"), ("run.args", "a\nb", "ligne"),
                                 ("cstandard", "c12", "c12"), ("build", {}, "build")):
            r = pose(400, **{"build.window": True, cle: valeur})
            assert dit in r["error"], (cle, r)
            assert lu(d) == reste, cle
        pose(build__werror=False, build__debug__werror=None, build__debug__optimize="", build__defines=[], build__includes=None, run__args="  ")
        assert lu(d) == avant and options() == {}


def test_ce_qui_reste_quand_on_change_une_option(tmp_path):
    """Une étape peut revenir deux fois, une bibliothèque non. Ce que cette version ne connaît pas, ou ne comprend pas, reste dans
    project.json quand on y change autre chose. Le C++23 demande lui aussi le format 3 : la 0.62 ne le connaît pas."""
    with Server() as srv:
        d = programme(srv.workspace, nom="Reste")
        format_ = lu(d)["format"]

        def pose(route="options", **corps):
            st, r = srv.post("/api/project/" + route, {"project": "Reste", **corps})
            assert st == 200, r
        pose(set={"build.before": ["echo a", "echo b", "echo a"], "build.libs": ["m", "pthread", "-lm"]})
        assert lu(d)["build"] == {"libs": ["m", "pthread"], "before": ["echo a", "echo b", "echo a"]}
        regle(d, build={"warnings": "demain", "futur": [1], "debug": {"nuage": True}}, run="demain")
        pose(set={"build.werror": True})
        assert lu(d)["build"] == {"warnings": "demain", "werror": True, "debug": {"nuage": True}, "futur": [1]} and lu(d)["run"] == "demain"
        manifeste = lu(d)
        for cle in ("build", "run"):
            del manifeste[cle]
        ecrit(os.path.join(d, "project.json"), manifeste)
        for norme, attendu in (("c++23", 3), ("c++20", format_), ("c++17", format_)):
            pose("standard", standard=norme)
            assert lu(d)["format"] == attendu, (norme, lu(d))


def test_ce_qui_ne_va_pas_se_dit(tmp_path):
    """Un project.json écrit à la main : une clé inconnue, une valeur fausse sont écartées, et le disent ; le reste vaut."""
    d = programme(tmp_path, build={"warnings": "beaucoup", "optimize": "3", "optimise": "2", "defines": "X", "debug": {"symbols": "plein"}}, run={"argument": "x"}, cstandard="c12")
    code_, out = cli("check", d)
    assert code_ == 0, out
    for dit in ("beaucoup", "optimise", "defines", "plein", "argument", "c12"):
        assert re.search(r"avertissement.*project\.json.*" + dit, out), (dit, out)
    assert "-O3" in lignes(d)[0]


def test_une_macro_qui_abimerait_le_code(tmp_path):
    """Une macro des options se remplace aussi dans le code généré : un nom en minuscules, « T », « FL_… » s'annoncent ; une macro
    en capitales, non. Une variable du diagramme ne peut pas porter le nom de l'une d'elles."""
    d = programme(tmp_path, build={"defines": ["BANC=1", "tampon=2"], "debug": {"defines": ["FL_TRACE", "T"]}})
    code_, out = cli("check", d)
    assert code_ == 0 and "« BANC »" not in out, out
    for nom in ("tampon", "FL_TRACE", "T"):
        assert f"la macro « {nom} » peut remplacer un nom du code généré" in out, out


# --- les drapeaux --------------------------------------------------------------------------------------------------------------

def test_drapeaux_des_deux_modes(tmp_path):
    """Avertissements, optimisation, symboles, définitions, options à la main : ce que chaque mode demande à g++. Un choix d'un seul
    mode remplace celui des deux ; une liste s'y ajoute. Sans option, les lignes sont celles de toujours."""
    d = programme(tmp_path)
    base = [x for x in lignes(d)[0] if x.startswith("-") and x not in ("-I", "-c", "-o")]
    assert base == ["-std=c++17", "-fwrapv", "-O2"]
    assert [x for x in lignes(d, "--debug")[0] if x.startswith("-") and x not in ("-I", "-c", "-o")] == ["-std=c++17", "-fwrapv", "-pthread", "-g", "-O0", "-DFL_DEBUG"]
    regle(d, build={"warnings": "extra", "optimize": "3", "defines": ["BANC=1"], "cxxflags": ["-fno-rtti"], "ldflags": ["-Wl,-z,now"],
                    "debug": {"optimize": "g", "symbols": "full", "warnings": "strict", "defines": ["TRACE"]}, "release": {"symbols": "none", "werror": True}})
    vite, lien, _ = lignes(d)
    assert all(x in vite for x in ("-O3", "-DBANC=1", "-Wall", "-Wextra", "-Werror", "-fno-rtti")) and "-DTRACE" not in vite and "-Wshadow" not in vite
    assert "-s" in lien and "-Wl,-z,now" in lien
    lent, lien, _ = lignes(d, "--debug")
    assert all(x in lent for x in ("-Og", "-g3", "-DBANC=1", "-DTRACE", "-DFL_DEBUG", "-Wshadow", "-Wpedantic")) and "-Werror" not in lent and "-O3" not in lent
    assert "-s" not in lien
    if shutil.which("clang++"):
        code_, out = cli("build", d, "--toolchain", "clang")
        assert code_ == 0 and "-Wextra" in out, out


def test_a_chaque_fichier_ses_avertissements(tmp_path, monkeypatch):
    """Les avertissements demandés vont au code du projet, jamais au runtime de Filaire, où l'utilisateur ne peut rien ; -Wconversion,
    aux seuls fichiers écrits à la main. Rien n'est compilé : un faux g++ prend les lignes de commande."""
    d = programme(tmp_path, '#include "fl_sound.h"', codes={"aide.cpp": "int aide() { return 1; }\n"},
                  build={"warnings": "strict", "optimize": "fast", "release": {"werror": True}})
    faux = str(tmp_path / "outils" / "g++")
    os.makedirs(os.path.dirname(faux))
    ecrit(faux, """#!/bin/bash
case "$1" in --version|-dump*) exec %s "$@";; esac
for a in "$@"; do case "$avant" in -o) : > "$a"; chmod +x "$a";; -MF) echo "x:" > "$a";; esac; avant="$a"; done
""" % shutil.which("g++"))
    os.chmod(faux, 0o755)
    monkeypatch.setenv("PATH", os.path.dirname(faux) + os.pathsep + os.environ["PATH"])
    out = lignes(d)[2]
    drapeaux = {source: {x for x in ligne.split() if x[:2] in ("-O", "-W", "-f")} - {"-fwrapv"}
                for ligne in out.splitlines() for source in re.findall(r"(\S+\.cpp)", ligne) if ligne.startswith("  ")}
    tous = {"-O3", "-ffast-math", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror"}
    assert drapeaux["gen/vi_Main.cpp"] == drapeaux["gen/main.cpp"] == tous and drapeaux["../code/aide.cpp"] == tous | {"-Wconversion"}, drapeaux
    assert drapeaux["gen/sound_codecs.cpp"] == drapeaux["gen/sound_transport.cpp"] == {"-O3", "-ffast-math"}, drapeaux


def test_lignes_de_windows(tmp_path):
    """Ce que Filaire demanderait à cl, puis à MinGW, sous Windows, pour un projet qui a des options : l'icône et la version par rc ou
    windres, et la même chose dite sans windres. MSVC n'est pas ici : ses lignes n'ont jamais été exécutées."""
    outils = str(tmp_path / "outils")
    os.makedirs(outils)
    ecrit(os.path.join(outils, "windres.exe"), "")
    dit = subprocess.run([banc_msvc(tmp_path), outils], capture_output=True, text=True, check=True).stdout.splitlines()
    msvc = [x[5:] for x in dit if x.startswith("msvc|")]
    choix = ('/std:c++latest /std:c17 /EHsc /utf-8 /O1 /Zi /W4 /permissive- /WX /D"BANC=1" /D"NOM=\\"un\\"" /I"gen" /I"..\\vendor\\include" /bigobj')
    lien = ' /link{} /LIBPATH:"..\\vendor\\lib" "user32.lib" "..\\vendor\\lib\\calcul.lib" /STACK:8000000'
    assert msvc[0] == ('call "C:\\VS\\vcvars64.bat" >nul 2>&1 && rc /nologo /fo"obj\\ressources.res" "gen\\ressources.rc" && cl /nologo /MP ' + choix +
                       ' /Fo"obj\\\\" /Fd"obj\\\\" /Fe"bin\\banc.exe" "gen\\main.cpp" "gen\\vi_Main.cpp" "..\\code\\calcul.c" "obj\\ressources.res"' +
                       lien.format(" /SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup"))
    assert msvc[1] == ('call "C:\\VS\\vcvars64.bat" >nul 2>&1' + "".join(
        f' && cl /nologo {choix} /c{plus} /Fo"obj\\{objet}.obj" /Fd"obj\\\\" "{source}"' for source, objet, plus in
        (("gen\\main.cpp", "main", " /GR-"), ("gen\\vi_Main.cpp", "vi_Main", " /GR-"), ("..\\code\\calcul.c", "code_calcul", ""))) +
        ' && cl /nologo /Zi /Fe"bin\\banc.exe" "obj\\main.obj" "obj\\vi_Main.obj" "obj\\code_calcul.obj"' + lien.format(""))
    sources = [x.split("|")[1:] for x in dit if x.startswith("source|")]
    assert len(sources) == 7 and sources[3] == [outils + "/windres.exe --include-dir gen -O coff gen/ressources.rc obj/release/ressources.o", "gen/icone.ico"], sources
    assert all(x in sources[2][0] for x in ("-std=gnu17", "-Wconversion", "-fno-common", "-x c")) and "-fno-rtti" not in sources[2][0]
    assert all(x in sources[1][0] for x in ("-std=c++20", "-Os", "-g", "-Werror", "-fno-common", "-fno-rtti")) and "-Wconversion" not in sources[1][0]
    liaisons = [x[8:] for x in dit if x.startswith("liaison|")]
    assert "obj/release/ressources.o -luser32 ../vendor/lib/calcul.lib -L ../vendor/lib -static -mwindows" in liaisons[0] and liaisons[0].endswith("-Wl,--stack,8000000"), liaisons[0]
    assert "ressources" not in liaisons[1] and dit[-1].startswith("note|L'icône et la version ne sont pas posées"), dit


def test_normes(tmp_path):
    """Le C++23 pour le diagramme et ses fichiers, la norme du C pour les fichiers C."""
    d = programme(tmp_path, 'std::printf("%ld %s\\n", __cplusplus / 100L, norme_c());', codes={
        "norme.c": '#include "norme.h"\n#include <stdio.h>\nconst char* norme_c(void) { static char t[20]; sprintf(t, "%ld", __STDC_VERSION__ / 100L); return t; }\n',
        "norme.h": "#pragma once\n#ifdef __cplusplus\nextern \"C\"\n#endif\nconst char* norme_c(void);\n"})
    vi = json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))
    vi["diagram"]["nodes"][0]["props"]["text"] = '#include "norme.h"\n' + vi["diagram"]["nodes"][0]["props"]["text"]
    ecrit(os.path.join(d, "Main.vi.json"), vi)
    for norme, c, dit in (("c++17", None, "2017 2011"), ("c++20", "c99", "2020 1999"), ("c++23", "c17", None)):
        regle(d, standard=norme, **({"cstandard": c} if c else {}))
        code_, out = cli("run", d)
        assert code_ == 0, out
        if dit:
            assert out.splitlines()[-1] == dit, out
        else:
            assert re.fullmatch(r"202[1-3] 2017", out.splitlines()[-1]), out   # g++ 13 dit 202100 pour le C++23
    code_, out = cli("build", d, "--rebuild")
    assert "-std=gnu17" in out and re.search(r"-std=c\+\+2[3b]", out), out


# --- les dossiers et les bibliothèques d'ailleurs --------------------------------------------------------------------------------

def bibliotheque(d, facteur=2, partagee=False):
    """Une bibliothèque C dans vendor/ : son en-tête, son archive ou son .so."""
    for dossier in ("include", "lib", "src"):
        os.makedirs(os.path.join(d, "vendor", dossier), exist_ok=True)
    ecrit(os.path.join(d, "vendor", "include", "calcul.h"), '#pragma once\n#define CALCUL_VERSION 1\n#ifdef __cplusplus\nextern "C"\n#endif\nint calcul(int x);\n')
    source, objet = os.path.join(d, "vendor", "src", "calcul.c"), os.path.join(d, "vendor", "src", "calcul.o")
    ecrit(source, f"int calcul(int x) {{ return {facteur} * x; }}\n")
    if partagee:
        subprocess.run(["gcc", "-shared", "-fPIC", source, "-o", os.path.join(d, "vendor", "lib", "libcalcul.so")], check=True)
    else:
        subprocess.run(["gcc", "-c", source, "-o", objet], check=True)
        subprocess.run(["ar", "rcs", os.path.join(d, "vendor", "lib", "libcalcul.a"), objet], check=True)


def test_une_bibliotheque_d_ailleurs(tmp_path):
    """Un dossier d'en-têtes, un dossier de bibliothèques, une bibliothèque nommée ; puis la même par son fichier ; puis un .so, que
    le programme retrouve à son lancement. Un en-tête ou une bibliothèque qui change fait refaire ce qu'il faut, et pas plus."""
    d = programme(tmp_path, '#include "calcul.h"\nstd::printf("%d\\n", calcul(21) + CALCUL_VERSION);')
    bibliotheque(d)
    regle(d, build={"includes": ["vendor/include"], "libdirs": ["vendor/lib"], "libs": ["calcul"]})

    def joue(attendu):
        code_, out = cli("run", d)
        assert code_ == 0 and out.splitlines()[-1] == str(attendu), out
        return out
    joue(43)
    assert "Déjà compilé" in joue(43)
    bibliotheque(d, 3)                                    # la bibliothèque change : seule l'édition de liens est refaite
    assert "seule l'édition de liens est refaite" in joue(64)
    entete = os.path.join(d, "vendor", "include", "calcul.h")
    ecrit(entete, open(entete, encoding="utf-8").read().replace("VERSION 1", "VERSION 5"))
    out = joue(68)                                        # l'en-tête change : le VI qui le lit, et lui seul
    assert "1 fichier à compiler" in out and "gen/vi_Main.cpp" in out and "gen/main.cpp" not in out, out
    regle(d, build={"includes": ["vendor/include"], "libs": ["vendor/lib/libcalcul.a"]})
    joue(68)
    bibliotheque(d, 4, partagee=True)
    regle(d, build={"includes": ["vendor/include"], "libs": ["vendor/lib/libcalcul.so"]})
    joue(85)                                              # son en-tête a été récrit : CALCUL_VERSION vaut 1 de nouveau
    os.remove(os.path.join(d, "vendor", "lib", "libcalcul.a"))
    regle(d, build={"includes": ["vendor/include"], "libdirs": ["vendor/lib"], "libs": ["calcul"]})
    joue(85)                                              # par son nom : c'est le dossier de la liaison qui la fait retrouver
    # Une bibliothèque du système, par son nom ; et ce qui n'existe pas se dit avant l'erreur de l'éditeur de liens.
    regle(d, build={"includes": ["vendor/include", "absent"], "libs": ["m", "vendor/lib/libcalcul.so", "vendor/lib/nulle.a"]})
    code_, out = cli("build", d)
    assert code_ == 1 and "Attention : Le dossier d'en-têtes « absent » n'existe pas." in out and "La bibliothèque « vendor/lib/nulle.a » n'existe pas." in out, out


def test_une_variable_d_environnement(tmp_path, monkeypatch):
    """%NOM% et ${NOM} dans un chemin : la variable d'environnement de ce nom ; une qui n'existe pas se dit."""
    d = programme(tmp_path / "projet", '#include "calcul.h"\nstd::printf("%d\\n", calcul(21));')
    sdk = str(tmp_path / "le sdk")
    os.makedirs(sdk)
    bibliotheque(sdk)
    monkeypatch.setenv("SDK_CALCUL", os.path.join(sdk, "vendor"))
    regle(d, build={"includes": ["%SDK_CALCUL%/include"], "libs": ["${SDK_CALCUL}/lib/libcalcul.a"], "defines": ["PAS_UNE_VARIABLE=%d%"]})
    code_, out = cli("run", d)
    assert code_ == 0 and out.splitlines()[-1] == "42", out
    regle(d, build={"includes": ["%SDK_ABSENT%/include"]})
    code_, out = cli("build", d)
    assert code_ == 1 and "Attention : La variable d'environnement « SDK_ABSENT » n'existe pas." in out, out


def test_deux_fichiers_du_meme_nom(tmp_path):
    """code/un/calcul.c et code/deux/calcul.c : chacun a son objet."""
    d = programme(tmp_path, 'std::printf("%d\\n", un() * 10 + deux());', codes={
        "un/calcul.c": "int un(void) { return 1; }\n", "deux/calcul.c": "int deux(void) { return 2; }\n",
        "calculs.h": '#pragma once\nextern "C" int un(void);\nextern "C" int deux(void);\n'})
    vi = json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))
    vi["diagram"]["nodes"][0]["props"]["text"] = '#include "calculs.h"\n' + vi["diagram"]["nodes"][0]["props"]["text"]
    ecrit(os.path.join(d, "Main.vi.json"), vi)
    code_, out = cli("run", d)
    assert code_ == 0 and out.splitlines()[-1] == "12", out


# --- ce qui est produit -----------------------------------------------------------------------------------------------------------

def test_nom_copie_et_fichiers_a_cote(tmp_path):
    """Le nom du fichier produit, les fichiers copiés à côté (un fichier, un motif, un dossier entier), le dossier où tout se copie.
    Rien n'est recopié si rien n'a changé ; une copie effacée revient."""
    d = programme(tmp_path, build={"name": "banc-de-test", "files": ["donnees/a.txt", "donnees/*.csv", "notices"], "copy": "../livraison"})
    for chemin in ("donnees/a.txt", "donnees/b.csv", "donnees/c.CSV", "donnees/d.log", "notices/fr/lisez-moi.txt"):
        os.makedirs(os.path.dirname(os.path.join(d, chemin)), exist_ok=True)
        ecrit(os.path.join(d, chemin), chemin)
    code_, out = cli("build", d)
    assert code_ == 0, out
    attendus = ["a.txt", "b.csv", "banc-de-test", "c.CSV", "notices/fr/lisez-moi.txt"]
    livre = str(tmp_path / "livraison")

    def contenu(racine):
        return sorted(os.path.relpath(os.path.join(r, f), racine) for r, _, fs in os.walk(racine) for f in fs)
    assert contenu(os.path.join(d, "build", "bin")) == attendus and contenu(livre) == attendus
    assert "Copié dans " + livre in out
    code_, out = cli("build", d)
    assert code_ == 0 and "Déjà compilé" in out and "Copié dans" not in out, out
    os.remove(os.path.join(livre, "b.csv"))
    code_, out = cli("build", d)
    assert code_ == 0 and re.search(r"Copié dans .* : b\.csv\n", out), out
    r = subprocess.run([os.path.join(livre, "banc-de-test")], capture_output=True, text=True)
    assert r.stdout == "bonjour\n"
    regle(d, build={"files": ["absent.txt"]})
    code_, out = cli("build", d)
    assert code_ == 0 and "À copier à côté du programme, mais introuvable" in out, out
    # Une bibliothèque statique se livre avec son en-tête : elle ne sert à rien sans lui.
    d = os.path.join(str(tmp_path), "DemoBibliotheque")
    shutil.copytree(EXEMPLE, d)
    regle(d, type="lib", build={"copy": "livre"})
    code_, out = cli("build", d)
    assert code_ == 0 and contenu(os.path.join(d, "livre")) == ["DemoBibliotheque.h", "libDemoBibliotheque.a"], out


def test_un_dossier_a_copier(tmp_path):
    """Un dossier à copier à côté du programme garde son nom, qu'il soit écrit avec ou sans barre à la fin : « notices/ » ne part pas
    à la racine du disque. Celui du projet se copie sans ce que la compilation écrit, qui y grossirait à chaque fois. Un disque
    entier, ou le dossier du programme, se refuse. « Nettoyer » retrouve ces copies, celle que nomme une variable de Filaire
    comprise, et laisse un fichier que l'on a posé soi-même à côté du programme, même s'il est nommé dans les options.
    Un fichier du nom de ce que le projet produit ne prend sa place ni à côté, ni là où le résultat se livre."""
    d = programme(tmp_path, nom="Dossiers", build={"name": "banc", "files": ["notices/", ".", "%FILAIRE_PROJET%/notices/a.txt"], "copy": "livraison"})
    os.makedirs(os.path.join(d, "notices", "fr"))
    ecrit(os.path.join(d, "notices", "fr", "lisez-moi.txt"), "à lire")

    def contenu(*racine):
        racine = os.path.join(d, *racine)
        return sorted(os.path.relpath(os.path.join(r, f), racine) for r, _, fs in os.walk(racine) for f in fs)
    notices = ["notices/a.txt", "notices/fr/lisez-moi.txt"]
    for tour in range(3):
        ecrit(os.path.join(d, "notices", "a.txt"), "a" * (tour + 1))       # quelque chose change : il y a de quoi recopier
        code_, out = cli("build", d)
        assert code_ == 0 and "À copier" not in out, out
        attendus = sorted(["a.txt", "banc", *notices, *("Dossiers/" + f for f in ["Main.vi.json", "project.json", *notices])])
        assert contenu("build", "bin") == attendus and contenu("livraison") == attendus, tour
    code_, out = cli("clean", d)
    assert code_ == 0 and not os.path.exists(os.path.join(d, "build")), out

    regle(d, build={"files": ["/", "build/bin/", "build/bin/reglages.ini"]})
    os.makedirs(os.path.join(d, "build", "bin"))
    ecrit(os.path.join(d, "build", "bin", "reglages.ini"), "à moi")
    code_, out = cli("build", d)
    dits = [x for x in out.splitlines() if "À copier" in x]
    assert code_ == 0 and len(dits) == 2 and "mais c'est un disque entier : /" in dits[0] and "mais c'est là que la compilation écrit : " + os.path.join(d, "build", "bin") in dits[1], out
    assert contenu("build", "bin") == ["Dossiers", "reglages.ini"]
    code_, out = cli("clean", d)
    assert code_ == 0 and contenu("build") == ["bin/reglages.ini"], out

    regle(d, build={"name": "banc", "files": ["ancien/*"], "copy": "livre"})
    os.makedirs(os.path.join(d, "ancien"))
    ecrit(os.path.join(d, "ancien", "banc"), "une ancienne version")
    ecrit(os.path.join(d, "ancien", "cal.txt"), "1")
    for attendu in ("Pas copié à côté du programme : « banc » est le nom de ce que le projet produit.", "Déjà compilé"):
        code_, out = cli("build", d)
        assert code_ == 0 and attendu in out, out
        assert contenu("livre") == ["banc", "cal.txt"]
        for racine in ("build/bin", "livre"):
            assert subprocess.run([os.path.join(d, racine, "banc")], capture_output=True, text=True).stdout == "bonjour\n"


def test_nettoyer(tmp_path):
    """« Nettoyer » retire ce que les compilations ont mis dans build/, l'ancien nom compris, et rien d'autre."""
    with Server() as srv:
        d = programme(srv.workspace, nom="Propre", build={"name": "premier", "files": ["cal.txt"]})
        ecrit(os.path.join(d, "cal.txt"), "1")
        assert cli("build", d)[0] == 0 and cli("run", d, "--face", "Main")[0] == 0
        # Il change de nom deux fois, et une compilation échoue entre les deux : les anciens restent connus.
        regle(d, build={"name": "second", "files": ["cal.txt"]})
        assert cli("build", d)[0] == 0
        regle(d, build={"name": "autre", "files": ["cal.txt"], "cxxflags": ["-fpas-une-option"]})
        assert cli("build", d)[0] == 1
        regle(d, build={"name": "autre", "files": ["cal.txt"]})
        assert cli("build", d, "--debug")[0] == 0
        assert {"premier", "second", "autre"} <= set(os.listdir(os.path.join(d, "build", "bin")))
        ecrit(os.path.join(d, "build", "bin", "resultats.csv"), "1;2")
        ecrit(os.path.join(d, "build", "notes.txt"), "à moi")
        st, r = srv.post("/api/project/clean", {"project": "Propre"})
        assert st == 200 and r["kept"] == ["resultats.csv"] and r["removed"] > 10, r
        reste = sorted(os.path.relpath(os.path.join(r_, f), d) for r_, _, fs in os.walk(os.path.join(d, "build")) for f in fs)
        assert reste == ["build/bin/resultats.csv", "build/notes.txt"]
        os.remove(os.path.join(d, "build", "bin", "resultats.csv"))
        os.remove(os.path.join(d, "build", "notes.txt"))
        code_, out = cli("clean", d)
        assert code_ == 0 and "0 fichier retiré" in out and not os.path.exists(os.path.join(d, "build")), out
        assert cli("run", d)[1].splitlines()[-1] == "bonjour"


# --- 32 ou 64 bits ---------------------------------------------------------------------------------------------------------------

def faux_gxx(dossier, cible="i686-linux-gnu", version="12.1.0", nom="g++", m32=""):
    """Un g++ qui se dit de cette version et de cette cible. m32 : la bibliothèque du C++ qu'il a pour l'autre architecture (« -m32 »,
    « -m64 ») : « » : aucune ; « même » : celle de toujours, par un autre chemin (ainsi répond le g++ de WinLibs, sous Windows) ;
    « autre » : la sienne. Pour compiler, il passe la main au vrai, sans ce qui ne vaut que pour une architecture : le poste n'en a
    peut-être pas les bibliothèques."""
    os.makedirs(os.path.join(dossier, "32"), exist_ok=True)
    for lib in ("libstdc++.a", "32/libstdc++.a"):
        ecrit(os.path.join(dossier, lib), lib)
    etroite = {"": "libstdc++.a", "même": dossier + "/32/../libstdc++.a", "autre": dossier + "/32/libstdc++.a"}[m32]
    exe = os.path.join(dossier, nom)
    ecrit(exe, f"""#!/bin/sh
lib="{dossier}/libstdc++.a"
n=$#
while [ $n -gt 0 ]; do
  case "$1" in -m32|-m64) lib="{etroite}";; -msse2|-mfpmath=sse) ;; *) set -- "$@" "$1";; esac
  shift
  n=$((n - 1))
done
case "$*" in
  *-dumpfullversion*) echo {version};;
  *-dumpmachine*) echo {cible};;
  *-print-file-name=*) echo "$lib";;
  *) PATH=/usr/bin:/bin exec /usr/bin/g++ "$@";;
esac
""")
    os.chmod(exe, 0o755)
    return exe


@pytest.fixture()
def poste(tmp_path, monkeypatch):
    """Un poste dont le seul compilateur est un g++ 64 bits, dans outils/mingw64/bin : le dossier outils, où en ajouter."""
    outils = str(tmp_path / "outils")
    monkeypatch.setenv("FILAIRE_GXX", faux_gxx(outils + "/mingw64/bin", "x86_64-linux-gnu", "13.2.0", m32="même"))
    monkeypatch.delenv("FILAIRE_GXX32", raising=False)
    os.makedirs(outils + "/dans le PATH")
    monkeypatch.setenv("PATH", outils + "/dans le PATH")
    return outils


def test_le_compilateur_32_bits(tmp_path, poste, monkeypatch):
    """Celui d'un projet en 32 bits se cherche : le compilateur choisi, s'il en a les bibliothèques ; à défaut le plus récent de ceux
    qui sont à côté de lui ou dans le PATH ; FILAIRE_GXX32 l'impose. De même pour le 64 bits, là où le compilateur est en 32."""
    def trouve(bits=32):
        fin_ = cli("toolchains")[1].splitlines()[-1]
        assert fin_.startswith(f"Pour un projet en {bits} bits : "), fin_
        return fin_.split(" : ")[1].replace(poste, "…")
    assert trouve() == "aucun compilateur trouvé."
    faux_gxx(poste + "/mingw32/bin")
    assert trouve() == "g++ 12.1.0, 32 bits, …/mingw32/bin/g++"
    faux_gxx(poste + "/mingw32 neuf/bin", "x86_64-linux-gnu", "16.1.0")                 # en 64 bits, malgré son dossier
    faux_gxx(poste + "/dans le PATH", version="14.9.0", nom="i686-linux-gnu-g++")
    assert trouve() == "g++ 14.9.0, 32 bits, …/dans le PATH/i686-linux-gnu-g++"
    faux_gxx(poste + "/winlibs i686/mingw32/bin", version="14.10.0")                   # une archive dépliée dans son propre dossier
    assert trouve() == "g++ 14.10.0, 32 bits, …/winlibs i686/mingw32/bin/g++"
    monkeypatch.setenv("FILAIRE_GXX32", poste + "/mingw32/bin/g++")
    assert trouve() == "g++ 12.1.0, 32 bits, …/mingw32/bin/g++"
    monkeypatch.setenv("FILAIRE_GXX32", poste + "/mingw64/bin/g++")
    assert trouve() == "aucun compilateur trouvé."
    code_, out = cli("build", programme(tmp_path), "--bits", "32")
    assert code_ == 1 and f"Erreur : La variable d'environnement FILAIRE_GXX32 nomme « {poste}/mingw64/bin/g++ », qui n'est pas un compilateur 32 bits." in out, out
    monkeypatch.delenv("FILAIRE_GXX32")
    faux_gxx(poste + "/mingw64/bin", "x86_64-linux-gnu", "13.2.0", m32="autre")
    assert trouve() == "g++ 13.2.0, 32 bits, …/mingw64/bin/g++"
    monkeypatch.setenv("FILAIRE_GXX", poste + "/mingw32/bin/g++")
    assert trouve(64) == "g++ 16.1.0, …/mingw32 neuf/bin/g++"
    faux_gxx(poste + "/mingw32/bin", m32="autre")
    assert trouve(64) == "g++ 12.1.0, …/mingw32/bin/g++"


def test_un_projet_en_32_bits(tmp_path, poste):
    """« build.bits » : le compilateur est celui de cette architecture, et calcule comme en 64 bits (SSE2). Ses objets ont leur
    dossier : passer d'une architecture à l'autre, et retour, ne recompile rien. Sans compilateur, ce qu'il faut installer."""
    d = programme(tmp_path, "std::puts(\"bonjour\");  // il n'a pas besoin d'être vraiment en 32 bits")
    regle(d, build={"bits": 32})                                                       # un nombre, écrit à la main
    code_, out = cli("build", d)
    assert code_ == 1 and "Erreur : Ce poste n'a pas de compilateur 32 bits. Installez g++-multilib." in out, out
    faux_gxx(poste + "/mingw32/bin")
    main, lien, out = lignes(d)
    assert "Compilation avec g++ 12.1.0, 32 bits" in out and "avertissement" not in out, out
    for ligne in (main, lien):
        assert ligne[:3] == [poste + "/mingw32/bin/g++", "-msse2", "-mfpmath=sse"], ligne
    assert main[-1] == "obj/release-32/vi_Main.o" and "obj/release-32/vi_Main.o" in lien
    # Le compilateur choisi qui fait les deux est appelé avec -m32.
    faux_gxx(poste + "/mingw64/bin", "x86_64-linux-gnu", "13.2.0", m32="autre")
    main, lien, out = lignes(d)
    assert "Compilation avec g++ 13.2.0, 32 bits" in out and main[1:4] == lien[1:4] == ["-m32", "-msse2", "-mfpmath=sse"], out
    for bits, dossier in (("64", "release"), ("32", "release-32")):
        regle(d, build={"bits": bits})
        code_, out = cli("run", d)
        assert code_ == 0 and out.splitlines()[-1] == "bonjour" and ("32 bits" in out) == (bits == "32"), out
        assert ("seule l'édition de liens est refaite" in out) == (bits == "32"), out
        assert os.path.exists(os.path.join(d, "build", "obj", dossier, "vi_Main.o"))
    # La ligne de commande passe avant le projet, et une étape n'y change rien.
    regle(d, build={"before": ["/bin/true"]})
    assert "Compilation avec g++ 13.2.0, 32 bits" in cli("build", d, "--bits", "32")[1]
    with open(os.path.join(d, "build", "gen", "CMakeLists.txt"), encoding="utf-8") as f:
        assert "# Le projet est en 32 bits" in f.read()
    assert "Compilation avec g++ 13.2.0\n" in cli("build", d)[1]
    code_, out = cli("build", d, "--bits", "16")
    assert code_ == 2 and "architecture inconnue « 16 » (32 ou 64)" in out, out
    assert cli("clean", d)[0] == 0 and not os.path.exists(os.path.join(d, "build"))


def test_ce_qui_ne_se_fait_qu_en_64_bits(tmp_path, poste):
    """L'en-tête d'une DLL en 32 bits le dit à l'éditeur de liens de Visual Studio. La fenêtre de bureau d'une vue n'existe qu'en
    64 bits : la compilation s'arrête, et le dit."""
    faux_gxx(poste + "/mingw32/bin")
    d = os.path.join(str(tmp_path), "DemoBibliotheque")
    shutil.copytree(EXEMPLE, d)
    for bits, machine in (("32", "x86"), ("64", "x64")):
        regle(d, build={"bits": bits})
        assert cli("build", d)[0] == 0
        with open(os.path.join(d, "build", "bin", "DemoBibliotheque.h"), encoding="utf-8") as f:
            assert "DemoBibliotheque.dll.lib /machine:" + machine + "\n" in f.read()
    d = os.path.join(str(tmp_path), "DemoVueBureau")
    shutil.copytree(os.path.join(os.path.dirname(EXEMPLE), "DemoVueBureau"), d)
    code_, out = cli("build", d, "--bits", "32")
    assert code_ == 1 and "La fenêtre de bureau d'une vue n'existe qu'en 64 bits." in out, out[-1500:]


MULTILIB = "/32/" in subprocess.run(["g++", "-m32", "-print-file-name=libstdc++.a"], capture_output=True, text=True).stdout
SEPARE = 'volatile double grand = 1e16, petit = 2.9999;\nstd::printf("%d %.17g\\n", int(8 * sizeof(void*)), grand + petit - grand);'


@pytest.mark.skipif(not MULTILIB, reason="g++-multilib absent : ce poste ne compile pas en 32 bits")
def test_un_vrai_programme_32_bits(tmp_path):
    """Compilé en 32 bits pour de bon, il donne les mêmes nombres qu'en 64, au dernier chiffre près."""
    d = programme(tmp_path, SEPARE)
    dits = [cli("run", d, "--bits", bits)[1].splitlines()[-1] for bits in ("32", "64")]
    assert dits == ["32 2", "64 2"]


@pytest.mark.skipif(not shutil.which("cmake"), reason="cmake absent")
def test_cmake_et_l_architecture(tmp_path, monkeypatch):
    """L'architecture se choisit en lançant CMake : CMakeLists.txt refuse celle qui n'est pas la sienne, et dit laquelle demander."""
    d = programme(tmp_path, SEPARE)

    def configure(bits, options=""):
        regle(d, build={"bits": bits})
        assert cli("gen", d)[0] == 0
        monkeypatch.setenv("CXXFLAGS", options)
        fait = str(tmp_path / f"cmake{bits}{options}")
        r = subprocess.run(["cmake", "-S", os.path.join(d, "build", "gen"), "-B", fait], capture_output=True, text=True, timeout=300)
        return r.returncode, " ".join(r.stderr.split()), fait
    rendu, erreurs, fait = configure("32")
    assert rendu != 0 and "Ce projet est en 32 bits, et ce compilateur non : -A Win32 avec Visual Studio, CXXFLAGS=-m32 ailleurs" in erreurs, erreurs
    for bits, options in [("64", "")] + ([("32", "-m32")] if MULTILIB else []):
        rendu, erreurs, fait = configure(bits, options)
        assert rendu == 0, erreurs
        assert subprocess.run(["cmake", "--build", fait], capture_output=True, timeout=300).returncode == 0
        assert subprocess.run([os.path.join(fait, "P")], capture_output=True, text=True).stdout == bits + " 2\n"


# --- ce que la page des options en montre ----------------------------------------------------------------------------------------

def rapport(srv, projet, **demande):
    st, r = srv.get("/api/project/options?project=" + projet + "".join(f"&{k}={v}" for k, v in demande.items()))
    assert st == 200, r
    return r


def test_ou_en_est_le_projet(tmp_path):
    """La page des options demande où en est le projet : le fichier qu'il produit, ce qu'« Exécuter » lancerait, les lignes de
    commande de chaque mode, celles mêmes que lance une compilation. Demander n'écrit rien."""
    with Server() as srv:
        d = programme(srv.workspace, nom="Page", codes={"aide.c": "int aide(void) { return 1; }\n"}, build={"name": "banc", "optimize": "3", "debug": {"defines": ["ESSAI"]}},
                      run={"args": "--gain 2 \"un deux\""})
        r = rapport(srv, "Page")
        compilateur = r.pop("compiler")
        assert compilateur["name"].startswith("g++ ") and compilateur["bits"] == 64 and os.path.isfile(compilateur["path"]), compilateur
        bin_ = os.path.join(d, "build", "bin")
        assert r == {"output": {"path": os.path.join(bin_, "banc"), "name": "banc", "usual": "Page", "folder": bin_, "exists": False},
                     "run": {"line": 'build/bin/banc --gain 2 "un deux"', "dir": d}, "notes": []}
        # Les lignes de commande d'un mode : une de chaque sorte, dans l'ordre de la compilation ; l'édition de liens à la fin.
        modes = {mode: rapport(srv, "Page", debug=mode, commands=1)["commands"] for mode in (0, 1)}
        assert not os.path.exists(os.path.join(d, "build")), "demander où en est le projet n'écrit rien"
        for mode, dit in modes.items():
            assert dit["dir"] == os.path.join(d, "build") and [x["what"] for x in dit["lines"]] == ["gen/main.cpp", "../code/aide.c", "link"], dit
            code_, out = cli("build", d, "--rebuild", *(["--debug"] if mode else []))
            assert code_ == 0, out
            lancees = [x[2:] for x in out.splitlines() if x.startswith("  ")]
            for ligne in dit["lines"]:
                assert ligne["line"] in lancees, (ligne, out)
        assert "-DESSAI" in modes[1]["lines"][0]["line"] and "-DESSAI" not in modes[0]["lines"][0]["line"] and " -O3 " in modes[0]["lines"][0]["line"]
        # Compilé : sa taille, son heure.
        r = rapport(srv, "Page")["output"]
        fichier = os.stat(os.path.join(bin_, "banc"))
        assert r["exists"] is True and r["size"] == fichier.st_size and abs(r["time"] - fichier.st_mtime) <= 2, (r, fichier)
        assert srv.get("/api/project/options?project=Absent")[0] == 404


def test_ce_qui_manque_aux_options(tmp_path, monkeypatch):
    """Chaque chose qui manque se dit de son option et de sa place dans la liste, dans les deux modes à la fois, une seule fois."""
    monkeypatch.delenv("RIEN", raising=False)
    with Server() as srv:
        d = programme(srv.workspace, nom="Page")
        os.makedirs(os.path.join(d, "vendor", "include"))
        ecrit(os.path.join(d, "logo.ico"), "ceci n'est pas une image")
        regle(d, build={"icon": "logo.ico", "includes": ["vendor/include", "vendor/absent"], "copy": "%RIEN%/livraison", "files": ["a.txt"],
                        "debug": {"libs": ["m", "lib/nulle.a"]}, "release": {"libdirs": ["%RIEN%/lib"], "flags": ["-DX=${RIEN}"]}}, run={"args": "x %RIEN%", "env": {"A": "1", "B": "%RIEN%"}})
        attendu = {("build.includes", 1): "Le dossier d'en-têtes « vendor/absent » n'existe pas.",
                   ("build.debug.libs", 1): "La bibliothèque « lib/nulle.a » n'existe pas.",
                   ("build.release.libdirs", 0): "Le dossier de bibliothèques « %RIEN%/lib » n'existe pas.",
                   ("build.release.flags", 0): "La variable d'environnement « RIEN » n'existe pas.",
                   ("build.files", 0): "À copier à côté du programme, mais introuvable : ",
                   ("build.copy", None): "La variable d'environnement « RIEN » n'existe pas.",
                   ("run.args", None): "La variable d'environnement « RIEN » n'existe pas.",
                   ("run.env", 1): "La variable d'environnement « RIEN » n'existe pas.",
                   ("build.icon", None): "L'icône du projet, « logo.ico », "}
        for mode in (0, 1):
            notes = [(n["key"], n.get("index"), n["text"]) for n in rapport(srv, "Page", debug=mode)["notes"]]
            assert len(set(notes)) == len(notes), notes
            for (cle, rang), texte in attendu.items():
                assert any(n[:2] == (cle, rang) and n[2].startswith(texte) for n in notes), (cle, rang, notes)
            assert {n[:2] for n in notes} == set(attendu), notes
        # Un dossier de travail absent : rien ne serait lancé, et c'est cette option qui le dit.
        regle(d, build={}, run={"dir": "absent"})
        r = rapport(srv, "Page")
        assert "le dossier de travail n'existe pas" in r["run"]["error"] and [n["key"] for n in r["notes"]] == ["run.dir"], r


# --- les étapes ------------------------------------------------------------------------------------------------------------------

def test_etapes(tmp_path):
    """Avant la compilation : une commande écrit une source, que la compilation prend. Après : elle connaît le fichier produit, et ne
    tourne que si quelque chose a été compilé. Une variable s'y nomme comme ailleurs, %NOM% ou ${NOM}, et comme l'interpréteur du
    système le veut ; ce qui n'en nomme pas une reste. « # » en écarte une. Celle qui échoue arrête tout."""
    d = programme(tmp_path, 'std::printf("%d\\n", valeur());', build={
        "before": ["mkdir -p code", "printf '#pragma once\\ninline int valeur() { return 7; }\\n' > code/valeur.h", "# exit 9"],
        "after": ["cp \"%FILAIRE_SORTIE%\" \"$FILAIRE_PROJET/copie_${FILAIRE_MODE}\"", "echo x %Y%m ${INCONNUE}. >> apres.txt"]})
    vi = json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))
    vi["diagram"]["nodes"][0]["props"]["text"] = '#include "valeur.h"\n' + vi["diagram"]["nodes"][0]["props"]["text"]
    ecrit(os.path.join(d, "Main.vi.json"), vi)
    code_, out = cli("run", d)
    assert code_ == 0 and out.splitlines()[-1] == "7" and "exit 9" not in out, out
    assert os.path.exists(os.path.join(d, "copie_release"))
    cli("run", d)
    assert open(os.path.join(d, "apres.txt")).read() == "x %Y%m .\n"     # rien n'a changé : les étapes d'après n'ont pas tourné
    build = lu(d)["build"]
    regle(d, build={**build, "after": ["exit 3"]})
    code_, out = cli("run", d)
    assert code_ == 1 and "Une étape d'après la compilation a échoué (code 3)." in out, out
    code_, out = cli("run", d)
    assert code_ == 1 and "Déjà compilé" not in out, out                 # elle est à refaire tant qu'elle échoue
    regle(d, build={**build, "before": ["echo avant", "exit 4", "echo jamais > jamais.txt"]})
    code_, out = cli("build", d)
    assert code_ == 1 and "avant la compilation a échoué (code 4)" in out and "Compilation avec" not in out, out
    assert not os.path.exists(os.path.join(d, "jamais.txt"))


def test_etapes_dans_l_editeur(tmp_path):
    """Les mêmes, par la tâche de l'éditeur : ce qu'elles disent est dans la console, et « Arrêter » les arrête."""
    with Server() as srv:
        d = programme(srv.workspace, '#include "valeur.h"\nstd::printf("%d bonjours\\n", valeur());', nom="Pas", build={
            "before": ["echo début", "mkdir code", "printf '#pragma once\\ninline int valeur() { return 7; }\\n' > code/valeur.h"],
            "after": ["echo fin de $FILAIRE_MODE"]})
        st, r = srv.post("/api/build", {"project": "Pas", "run": True})
        assert st == 200 and "job" in r, r
        fin, entrees = srv.wait_job()
        dit = "".join(e["t"] + "\n" for e in entrees)
        assert fin["ok"], dit
        assert [dit.index(x) for x in ("Étapes d'avant", "début", "Compilation avec", "Étapes d'après", "fin de release", "Compilation réussie", "7 bonjours")] == \
            sorted(dit.index(x) for x in ("Étapes d'avant", "début", "Compilation avec", "Étapes d'après", "fin de release", "Compilation réussie", "7 bonjours")), dit
        regle(d, build={"before": ["sleep 30"]})
        debut = time.time()
        srv.post("/api/build", {"project": "Pas", "run": True})
        for _ in range(100):
            if any(e["t"] == "sleep 30" for e in srv.get("/api/job?since=0")[1]["entries"]):
                break
            time.sleep(0.05)
        assert srv.post("/api/project/clean", {"project": "Pas"})[0] == 409
        srv.post("/api/job/stop", {})
        fin, entrees = srv.wait_job()
        assert not fin["ok"] and entrees[-1]["t"] == "Compilation arrêtée." and time.time() - debut < 15, entrees


# --- pour qui compile sans Filaire ------------------------------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("cmake"), reason="cmake absent")
def test_cmake_dit_les_memes(tmp_path):
    """CMakeLists.txt porte les options : le programme qu'il construit est le même."""
    d = programme(tmp_path, '#include "calcul.h"\nstd::printf("%d %d\\n", calcul(BANC), TRACE);', standard="c++20")
    bibliotheque(d)
    ecrit(os.path.join(d, "a.txt"), "a")
    os.makedirs(os.path.join(d, "notices"))
    ecrit(os.path.join(d, "notices", "n.txt"), "n")
    regle(d, build={"name": "calculette", "warnings": "extra", "defines": ["BANC=4"], "includes": ["vendor/include"], "libdirs": ["vendor/lib"], "libs": ["calcul"],
                    "cxxflags": ["-fno-rtti"], "ldflags": ["-Wl,-z,now"], "copy": "livre", "files": ["a.txt", "notices/"], "before": ["true"],
                    "debug": {"defines": ["TRACE=1"], "optimize": "g"}, "release": {"defines": ["TRACE=0"], "libs": ["m"]}})
    assert cli("gen", d)[0] == 0
    for mode, dit in (("Debug", "8 1\n"), ("Release", "8 0\n")):
        fait = str(tmp_path / mode)
        for commande in (["cmake", "-S", os.path.join(d, "build", "gen"), "-B", fait, "-DCMAKE_BUILD_TYPE=" + mode, "-DCMAKE_VERBOSE_MAKEFILE=ON"], ["cmake", "--build", fait]):
            r = subprocess.run(commande, capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
        assert "-fno-rtti" in r.stdout and "-Wextra" in r.stdout and ("-Og" in r.stdout) == (mode == "Debug"), r.stdout
        assert subprocess.run([os.path.join(fait, "calculette")], capture_output=True, text=True).stdout == dit
        assert os.path.exists(os.path.join(fait, "a.txt")) and os.path.exists(os.path.join(fait, "notices", "n.txt"))
        assert subprocess.run([os.path.join(d, "livre", "calculette")], capture_output=True, text=True).stdout == dit


def test_les_ressources_de_windows(tmp_path):
    """gen/ressources.rc : l'icône et la version, écrites sur tous les systèmes, leurs textes en ASCII. Une image PNG devient une
    icône ; un fichier qui n'en est pas une se dit."""
    d = programme(tmp_path, nom="Été", build={"icon": "icone.png", "version": {"number": "2.1", "company": "Atelier « été »", "copyright": "© 2026"}})
    ecrit(os.path.join(d, "icone.png"), png(32))
    assert cli("gen", d)[0] == 0
    gen = os.path.join(d, "build", "gen")
    rc = b"\n".join(x for x in open(os.path.join(gen, "ressources.rc"), "rb").read().splitlines() if not x.startswith(b"//"))
    assert max(rc) < 128 and b"FILEVERSION 2,1,0,0" in rc and b"icone.ico" in rc and b"\\x00e9" in rc, rc
    ico = open(os.path.join(gen, "icone.ico"), "rb").read()
    assert ico[:6] == b"\0\0\1\0\1\0" and b"\x89PNG" in ico
    assert "ressources.rc" in open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8").read()
    for image, dit in ((b"pas une image", "n'est ni une icône (.ico) ni une image PNG"), (png(257), "fait 257 × 257 points : une icône en a 256 de côté au plus")):
        ecrit(os.path.join(d, "icone.png"), image)
        code_, out = cli("gen", d)
        assert code_ == 1 and "« icone.png », " + dit in out, out
    regle(d, build={"icon": "absente.ico"})
    code_, out = cli("gen", d)
    assert code_ == 1 and "L'icône du projet est introuvable" in out, out
    # « b » est aussi un chiffre hexadécimal : après « é », il s'écrit de même.
    regle(d, build={"version": {"number": "1", "product": "Débit \"d'air\" \\ é2"}})
    assert cli("gen", d)[0] == 0 and not os.path.exists(os.path.join(gen, "icone.ico"))
    assert b'L"D\\x00e9\\x0062it ""d\'air"" \\\\ \\x00e9\\x0032"' in open(os.path.join(gen, "ressources.rc"), "rb").read()
    regle(d, build={})
    assert cli("gen", d)[0] == 0 and not os.path.exists(os.path.join(gen, "ressources.rc"))
    # Windows distingue une DLL d'un programme ; une bibliothèque statique n'a pas de ressources.
    assert b"FILETYPE 0x1L" in rc
    d = os.path.join(str(tmp_path), "DemoBibliotheque")
    shutil.copytree(EXEMPLE, d)
    regle(d, build={"version": {"number": "1"}})
    ressources = os.path.join(d, "build", "gen", "ressources.rc")
    assert cli("gen", d)[0] == 0 and b"FILETYPE 0x2L" in open(ressources, "rb").read()
    regle(d, type="lib")
    assert cli("gen", d)[0] == 0 and not os.path.exists(ressources)


def png(cote):
    """Une image PNG grise, de ce côté."""
    import struct
    import zlib

    def bloc(nom, donnees):
        return struct.pack(">I", len(donnees)) + nom + donnees + struct.pack(">I", zlib.crc32(nom + donnees))
    return (b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", cote, cote, 8, 0, 0, 0, 0)) +
            bloc(b"IDAT", zlib.compress((b"\0" + b"\x80" * cote) * cote)) + bloc(b"IEND", b""))
