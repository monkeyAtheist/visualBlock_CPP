"""La sortie d'un projet en bibliothèque : une DLL (ici, un .so) ou une bibliothèque statique, que des programmes écrits hors de
Filaire appellent. Chaque VI exporté est une fonction C, déclarée dans un en-tête posé à côté de la bibliothèque.

L'exemple livré, appelé par son programme C++ ; tous les types qui s'exportent, appelés d'un programme en C strict, puis sous
ASan et UBSan ; les erreurs, qui deviennent des codes de retour ; l'ordre des paramètres, que la feuille ne change pas ; ce
que la vérification refuse ; la recompilation ; l'API ; les lignes de commande de MSVC, qui n'est pas là pour les exécuter.
Sous Windows (MinGW et Wine) : tests/test_windows.py, « test_bibliotheque_windows ».

    python3 -m pytest tests/test_bibliotheque.py
"""
import json
import os
import re
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_face_avant import projet
from test_variables import const, rd, var, wr

EXEMPLE = os.path.join(ROOT, "examples", "DemoBibliotheque")
ATTENDU = ["corrigees : 10.5 10.75 10.25 11", "moyenne = 10.625, maximum = 11", "U_alim = 10.62 V",
           "serie vide : 1, erreur 10, la série de mesures est vide (VI « Statistiques », bloc l)"]
ETATS = [{"id": "t1", "kind": "enum", "name": "État", "values": [{"id": "v1", "name": "Arrêt"}, {"id": "v2", "name": "Marche", "value": 5}]}]


def manifeste(d, **cles):
    chemin = os.path.join(d, "project.json")
    with open(chemin, encoding="utf-8") as f:
        data = json.load(f)
    data.update(cles)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def lu(d):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def bibliotheque(root, vis, exports, sortie="dll", types=None, nom="Lib"):
    d = projet(root, vis, types=types, main="", nom=nom)
    manifeste(d, type=sortie, exports=exports)
    return d


def construit(d, *options):
    code, out = cli("build", d, *options)
    assert code == 0, out
    return out


def entete(d, nom="Lib"):
    with open(os.path.join(d, "build", "bin", nom + ".h"), encoding="utf-8") as f:
        return f.read()


def compile_et_lance(commande, exe):
    r = subprocess.run([*commande, "-o", exe], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([exe], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
    return r.stdout.splitlines()


def recopie(vid, typ, y, nom=None):
    """Une entrée et une sortie de ce type, l'une recopiée dans l'autre : ses variables, ses nœuds, son fil."""
    nom = nom or vid
    return ([var("e_" + vid, nom, typ, "in"), var("s_" + vid, nom + " rendu", typ, "out")],
            [rd("r_" + vid, "e_" + vid, 40, y), wr("w_" + vid, "s_" + vid, 300, y)],
            {"id": "f_" + vid, "from": ["r_" + vid, "out"], "to": ["w_" + vid, "in"]})


def vi_de_recopies(*types):
    morceaux = [recopie(vid, typ, 40 + 40 * k) for k, (vid, typ) in enumerate(types)]
    return ([n for m in morceaux for n in m[1]], [m[2] for m in morceaux], [v for m in morceaux for v in m[0]])


# --- l'exemple livré ---------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path):
    """DemoBibliotheque : la DLL, puis la bibliothèque statique, du même projet ; programme/appel.cpp, compilé sans Filaire par
    g++ et par clang++, appelle l'une et l'autre. Le projet reste un programme quand on le demande."""
    d = str(tmp_path / "DemoBibliotheque")
    shutil.copytree(EXEMPLE, d)
    bin_ = os.path.join(d, "build", "bin")
    source = [os.path.join(d, "programme", "appel.cpp"), "-I", bin_, "-Wall", "-Wextra", "-Wpedantic", "-Werror"]
    out = construit(d)
    assert "Bibliothèque : " in out and "En-tête : " in out and "Exécutable" not in out, out
    premier = entete(d, "DemoBibliotheque")
    construit(d, "--sortie", "lib")
    assert entete(d, "DemoBibliotheque") == premier                    # le même en-tête pour les deux
    assert {"libDemoBibliotheque.so", "libDemoBibliotheque.a", "DemoBibliotheque.h"} <= set(os.listdir(bin_))
    for compilateur in [c for c in ("g++", "clang++") if shutil.which(c)]:
        assert compile_et_lance([compilateur, *source, "-L", bin_, "-lDemoBibliotheque", "-Wl,-rpath," + bin_], str(tmp_path / "avec_so")) == ATTENDU
        assert compile_et_lance([compilateur, *source, os.path.join(bin_, "libDemoBibliotheque.a")], str(tmp_path / "avec_a")) == ATTENDU
    # Rien du projet n'est visible que les fonctions exportées.
    r = subprocess.run(["nm", "-D", "--defined-only", os.path.join(bin_, "libDemoBibliotheque.so")], capture_output=True, text=True, check=True)
    assert sorted(re.findall(r" T (\w+)", r.stdout)) == ["DemoBibliotheque_" + f for f in ("Corriger", "Libelle", "Statistiques", "free", "last_error", "last_error_code")]
    code, out = cli("run", d, "--sortie", "exe")
    assert code == 0 and out.splitlines()[-1] == "texte = U_alim = 10.62 V", out
    code, out = cli("run", d)
    assert code == 1 and "une bibliothèque, qui ne s'exécute pas seule" in out, out
    code, out = cli("run", d, "--face", "Statistiques")
    assert code == 0 and "moyenne = 5.0625" in out, out


# --- les types ---------------------------------------------------------------------------------------------------------------

NOMBRES = {"i8": -8, "u8": 200, "i16": -3000, "u16": 60000, "i32": -70000, "u32": 4000000000, "i64": -5000000000, "u64": 5000000000, "f32": 1.5, "f64": 2.25}
C = {"i8": "int8_t", "u8": "uint8_t", "i16": "int16_t", "u16": "uint16_t", "i32": "int32_t", "u32": "uint32_t", "i64": "int64_t", "u64": "uint64_t",
     "f32": "float", "f64": "double"}

PROGRAMME_C = r"""
#include <stdio.h>
#include <string.h>
#include "Lib.h"
#define EXIGE(c) do { if (!(c)) { printf("ligne %d : %s [%s]\n", __LINE__, #c, Lib_last_error()); return 1; } } while (0)

int main(void)
{
    /* les nombres, dans leur type */
@NOMBRES@
    /* booléen, énumération, chaîne, tableaux */
    {
        const int32_t oui_non[] = {1, 0, 7};
        const uint8_t octets[] = {0, 255};
        int32_t b = -1, e = -1, *bs = NULL;
        uint8_t* os = NULL;
        size_t nb = 9, no = 9;
        char* t = NULL;
        EXIGE(Lib_Autres(3, 5, "caf\xc3\xa9", oui_non, 3, octets, 2, 4, &b, &e, &t, &bs, &nb, &os, &no, NULL) == LIB_OK);
        EXIGE(b == 1 && e == 5 && strcmp(t, "caf\xc3\xa9") == 0);
        EXIGE(nb == 3 && bs[0] == 1 && bs[1] == 0 && bs[2] == 1);
        EXIGE(no == 2 && os[0] == 0 && os[1] == 255);
        Lib_free(t); Lib_free(bs); Lib_free(os);
        /* toutes les sorties à NULL, des tableaux vides */
        EXIGE(Lib_Autres(0, 0, "", NULL, 0, NULL, 0, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL) == LIB_OK);
        EXIGE(Lib_Autres(0, 0, "", NULL, 0, NULL, 0, 0, NULL, NULL, &t, &bs, &nb, NULL, &no, NULL) == LIB_OK);
        EXIGE(t && !*t && bs && nb == 0 && no == 0);
        Lib_free(t); Lib_free(bs);
        /* des arguments refusés : le VI ne s'exécute pas, les sorties sont remises à zéro */
        EXIGE(Lib_Autres(0, 3, "", NULL, 0, NULL, 0, 0, &b, &e, &t, NULL, NULL, NULL, NULL, NULL) == LIB_ARGUMENT);
        EXIGE(strstr(Lib_last_error(), "énumération") && b == 0 && e == 0 && t == NULL);
        EXIGE(Lib_Autres(0, 0, NULL, NULL, 0, NULL, 0, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL) == LIB_ARGUMENT);
        EXIGE(Lib_Autres(0, 0, "", NULL, 2, NULL, 0, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL) == LIB_ARGUMENT);
        Lib_free(NULL);
    }
    /* entrée et sortie : un nombre par un seul pointeur, un tableau par une entrée et une sortie */
    {
        const double x[] = {1, 2};
        double n = 10, *y = NULL;
        size_t ny = 0;
        EXIGE(Lib_Avance(&n, x, 2, &y, &ny) == LIB_OK && n == 11 && ny == 3 && y[0] == 1 && y[2] == 10);
        EXIGE(Lib_last_error()[0] == 0 && Lib_last_error_code() == 0);
        Lib_free(y);
        EXIGE(Lib_Avance(NULL, x, 2, NULL, NULL) == LIB_ARGUMENT);
    }
    /* une erreur levée par un bloc, un message plus long que ce qu'on en garde ; puis un appel réussi l'efface */
    {
        char long_[3001];
        size_t k;
        for (k = 0; k < 1500; ++k) { long_[2 * k] = '\xc3'; long_[2 * k + 1] = '\xa9'; }
        long_[3000] = 0;
        EXIGE(Lib_Echoue(42, long_) == LIB_ERROR && Lib_last_error_code() == 42);
        k = strlen(Lib_last_error());
        EXIGE(k > 1000 && k < 1024 && k % 2 == 0);
        EXIGE(Lib_Rien() == LIB_OK && Lib_last_error()[0] == 0);
    }
    puts("tout va bien");
    return 0;
}
"""


def projet_des_types(root, sortie):
    autres = vi_de_recopies(("b", "bool"), ("e", "État"), ("t", "string"), ("bs", "bool[]"), ("os", "u8[]"), ("restrict", "i32"))
    ordre = [v for scope in ("in", "out") for v in autres[2] if v["scope"] == scope]
    # « n » avance de un ; « x » reçoit n à sa fin.
    avance = ([rd("r1", "n", 40, 40), node("i", "num.inc", 160, 40), wr("w1", "n", 300, 40), rd("r2", "x", 40, 120), node("a", "arr.append", 200, 120), wr("w2", "x", 400, 120)],
              [wire(1, ("r1", "out"), ("i", "x")), wire(2, ("i", "out"), ("w1", "in")), wire(3, ("r2", "out"), ("a", "a")), wire(4, ("r1", "out"), ("a", "x")),
               wire(5, ("a", "out"), ("w2", "in"))],
              [var("n", "n", "f64", "inout", 0), var("x", "x", "f64[]", "inout")])
    echoue = ([rd("r1", "c", 40, 40), rd("r2", "m", 40, 100), node("l", "err.raise", 200, 40)], [wire(1, ("r1", "out"), ("l", "code")), wire(2, ("r2", "out"), ("l", "message"))],
              [var("c", "code", "i32", "in"), var("m", "message", "string", "in")])
    nombres = vi_de_recopies(*[(t, t) for t in NOMBRES])
    return bibliotheque(root, {"Nombres": nombres, "Autres": (autres[0], autres[1], ordre), "Avance": avance, "Échoue": echoue, "Rien": ([], [], [])},
                        ["Nombres", "Autres", "Avance", "Échoue", "Rien"], sortie, ETATS)


def programme_c(d):
    lignes = ["    {"]
    lignes += [f"        {C[t]} {t} = 0;" for t in NOMBRES]
    # Chaque entrée est suivie de sa sortie dans le tableau du VI : les paramètres, eux, ont les entrées d'abord.
    valeurs = [f"({C[t]}){v}{'LL' if abs(v) > 2**31 - 1 else ''}" for t, v in NOMBRES.items()]
    lignes += [f"        EXIGE(Lib_Nombres({', '.join(valeurs)}, {', '.join('&' + t for t in NOMBRES)}) == LIB_OK);"]
    lignes += [f"        EXIGE({t} == {v});" for t, v in zip(NOMBRES, valeurs)]
    source = os.path.join(d, "appel.c")
    with open(source, "w", encoding="utf-8") as f:
        f.write(PROGRAMME_C.replace("@NOMBRES@", "\n".join(lignes + ["    }"])))
    return source


@pytest.mark.parametrize("sortie", ["dll", "lib"])
def test_tous_les_types_en_c(tmp_path, sortie):
    """Chaque type qui s'exporte, dans les deux sens, d'un programme en C99 strict. Le code généré passe sans avertissement."""
    d = projet_des_types(tmp_path, sortie)
    construit(d)
    if sortie == "dll":
        strict(d)
    bin_ = os.path.join(d, "build", "bin")
    objet = str(tmp_path / "appel.o")
    subprocess.run(["gcc", "-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-I", bin_, "-c", programme_c(d), "-o", objet], check=True, timeout=60)
    lien = ["-L", bin_, "-lLib", "-Wl,-rpath," + bin_] if sortie == "dll" else [os.path.join(bin_, "libLib.a")]
    assert compile_et_lance(["g++", objet, *lien], str(tmp_path / "appel")) == ["tout va bien"]
    # Un mot du C qui n'en est pas un du C++, évité ; deux noms qui se suivent, pas de collision.
    assert re.search(r"int32_t restrict_2, ", entete(d)), entete(d)


def test_sans_fuite_ni_debordement(tmp_path):
    """Les mêmes appels, la bibliothèque et le programme compilés avec ASan et UBSan : rien ne fuit, erreurs comprises."""
    d = projet_des_types(tmp_path, "lib")
    assert cli("gen", d)[0] == 0
    gen = os.path.join(d, "build", "gen")
    sources = [os.path.join(gen, f) for f in sorted(os.listdir(gen)) if f.endswith(".cpp")]
    surveille = ["-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
    objet = str(tmp_path / "appel.o")
    subprocess.run(["gcc", "-std=c99", *surveille, "-I", os.path.join(d, "build", "bin"), "-I", gen, "-c", programme_c(d), "-o", objet], check=True, timeout=60)
    exe = str(tmp_path / "appel")
    r = subprocess.run(["g++", "-std=c++17", "-fwrapv", *surveille, "-I", gen, objet, *sources, "-o", exe], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([exe], capture_output=True, text=True, timeout=60, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=1"})
    assert (r.returncode, r.stdout) == (0, "tout va bien\n"), r.stdout + r.stderr


def test_l_ordre_des_parametres(tmp_path):
    """Les paramètres suivent le tableau des variables : déplacer un bloc sur la feuille change la fonction du VI, pas celle
    que d'autres programmes appellent."""
    vi = vi_de_recopies(("a", "f64"), ("b", "f64"))
    d = bibliotheque(tmp_path, {"Deux": vi}, ["Deux"])
    construit(d)
    avant = entete(d)
    assert re.search(r"double a, .*\n\s+double b, .*\n\s+double\* a_rendu, .*\n\s+double\* b_rendu ", avant), avant
    interne = os.path.join(d, "build", "gen", "vi_Deux.h")
    with open(interne, encoding="utf-8") as f:
        premier = f.read()
    for n in vi[0]:
        n["y"] = 200 - n["y"]
    bibliotheque(tmp_path, {"Deux": vi}, ["Deux"])
    construit(d)
    with open(interne, encoding="utf-8") as f:
        assert f.read() != premier
    assert entete(d) == avant
    source = str(tmp_path / "appel.cpp")
    with open(source, "w", encoding="utf-8") as f:
        f.write('#include <cstdio>\n#include "Lib.h"\nint main() { double a = 0, b = 0; const int r = Lib_Deux(1, 2, &a, &b); std::printf("%d %g %g\\n", r, a, b); }\n')
    bin_ = os.path.join(d, "build", "bin")
    assert compile_et_lance(["g++", source, "-I", bin_, "-L", bin_, "-lLib", "-Wl,-rpath," + bin_], str(tmp_path / "appel")) == ["0 1 2"]


def test_un_nom_qui_commence_par_un_chiffre(tmp_path):
    """« 3 voies » : la fonction C ne peut pas commencer par un chiffre."""
    d = bibliotheque(tmp_path, {"Rien": ([], [], [])}, ["Rien"], nom="3 voies")
    construit(d)
    texte = entete(d, "3_voies")
    assert "bib3_voies_Rien(void);" in texte and "#define BIB3_VOIES_OK 0" in texte
    source = str(tmp_path / "a.c")
    with open(source, "w", encoding="utf-8") as f:
        f.write('#include "3_voies.h"\nint main(void) { return bib3_voies_Rien(); }\n')
    subprocess.run(["gcc", "-Wall", "-Werror", "-I", os.path.join(d, "build", "bin"), "-c", source, "-o", os.devnull], check=True, timeout=60)


# --- ce qui ne s'exporte pas -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("vis,exports,message", [
    ({"A": ([], [], [])}, [], "n'exporte aucun VI"),
    ({"A": ([], [], [])}, ["B"], "Le VI « B », à exporter, n'existe pas"),
    ({"A": vi_de_recopies(("m", "mat"))}, ["A"], "« A » ne s'exporte pas : « m » est de type matrice"),
    ({"A": vi_de_recopies(("t", "string[]"))}, ["A"], "« A » ne s'exporte pas : « t » est de type tableau de chaînes"),
    ({"A": vi_de_recopies(("t", "f64[][]"))}, ["A"], "« A » ne s'exporte pas : « t »"),
    ({"A": vi_de_recopies(("g", "any"))}, ["A"], "« A » est un VI générique"),
    ({"free": ([], [], [])}, ["free"], "prendrait le nom d'une fonction de la bibliothèque, « Lib_free »"),
])
def test_refus(tmp_path, vis, exports, message):
    """La vérification dit pourquoi, et rien n'est généré."""
    d = bibliotheque(tmp_path, vis, exports)
    code, out = cli("check", d)
    assert code == 1 and message in out, out
    code, out = cli("build", d)
    assert code == 1 and message in out and not os.path.exists(os.path.join(d, "build", "bin")), out
    # Le même projet en programme ne parle pas d'export.
    manifeste(d, type="exe", main=next(iter(vis)))
    assert message not in cli("check", d)[1]


def test_ssh_refuse(tmp_path):
    """SSH relance le programme pour donner le mot de passe : une bibliothèque n'est pas chez elle."""
    d = str(tmp_path / "DemoSsh")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSsh"), d)
    manifeste(d, type="dll", exports=["Main"])
    code, out = cli("gen", d)
    assert code == 1 and "Une bibliothèque ne peut pas se servir de SSH" in out, out


def test_sortie_inconnue(tmp_path):
    """Un project.json dont la sortie n'est pas connue : un avertissement, et un programme, comme avant."""
    d = projet(tmp_path, {"Main": ([], [], [])})
    manifeste(d, type="sys")
    code, out = cli("run", d)
    assert code == 0 and "la sortie « sys » n'est pas connue" in out and "Exécutable : " in out, out
    code, out = cli("build", d, "--sortie", "sys")
    assert code == 2 and "sortie inconnue « sys »" in out


# --- la compilation ----------------------------------------------------------------------------------------------------------

def test_recompiler(tmp_path):
    """Rien n'a changé : rien n'est refait, chaque sortie ayant sa marque. Un VI qui n'est plus exporté quitte l'archive."""
    d = bibliotheque(tmp_path, {"A": vi_de_recopies(("a", "f64")), "B": vi_de_recopies(("b", "f64"))}, ["A", "B"], "lib")
    construit(d)
    construit(d, "--sortie", "dll")
    assert "Déjà compilé" in construit(d) and "Déjà compilé" in construit(d, "--sortie", "dll")

    def objets():
        return set(subprocess.run(["ar", "t", os.path.join(d, "build", "bin", "libLib.a")], capture_output=True, text=True, check=True).stdout.split())
    assert objets() == {"bib_Lib.o", "vi_A.o", "vi_B.o"}
    manifeste(d, exports=["A"])
    out = construit(d)
    assert objets() == {"bib_Lib.o", "vi_A.o"} and "-c gen/vi_A.cpp" not in out, out
    assert "Lib_B" not in entete(d)


def test_cmake(tmp_path):
    """Le CMakeLists.txt généré produit la même bibliothèque, sans Filaire."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    d = str(tmp_path / "DemoBibliotheque")
    shutil.copytree(EXEMPLE, d)
    for sortie, fichier in (("dll", "libDemoBibliotheque.so"), ("lib", "libDemoBibliotheque.a")):
        assert cli("gen", d, "--sortie", sortie)[0] == 0
        fait = str(tmp_path / sortie)
        for commande in (["cmake", "-S", os.path.join(d, "build", "gen"), "-B", fait], ["cmake", "--build", fait]):
            r = subprocess.run(commande, capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
        lien = [os.path.join(fait, fichier), "-Wl,-rpath," + fait]
        assert compile_et_lance(["g++", os.path.join(d, "programme", "appel.cpp"), "-I", os.path.join(d, "build", "bin"), *lien], str(tmp_path / ("a_" + sortie))) == ATTENDU


def banc_msvc(tmp_path):
    exe = str(tmp_path / "banc")
    src = os.path.join(ROOT, "src")
    r = subprocess.run(["g++", "-std=c++17", "-DFL_FAKE_WINDOWS", "-I", os.path.join(ROOT, "tests", "winstub"), "-I", src, os.path.join(ROOT, "tests", "banc_sortie_msvc.cpp"),
                        *[os.path.join(src, source) for source in ("toolchain.cpp", "options.cpp", "json.cpp", "util.cpp", "tiers.cpp")],
                        "-Wl,--unresolved-symbols=ignore-all", "-o", exe], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return exe


def test_lignes_de_msvc(tmp_path):
    """Ce que Filaire demanderait à cl et à lib. MSVC n'est pas ici : ces lignes n'ont jamais été exécutées."""
    lignes = [x.split("|") for x in subprocess.run([banc_msvc(tmp_path)], capture_output=True, text=True, check=True).stdout.splitlines()]
    debut = 'call "C:\\VS\\vcvars64.bat" >nul 2>&1 && cl /nologo /MP /std:c++17 /EHsc /utf-8'
    sources = ' "gen\\bib_Mesures.cpp" "gen\\vi_Moyenne.cpp" "..\\blocs\\filtre.cpp"'
    objets = ' /I"gen" /Fo"obj\\\\" /Fd"obj\\\\"'
    archive = ' && lib /nologo /OUT:"bin\\Mesures.lib" "obj\\bib_Mesures.obj" "obj\\vi_Moyenne.obj" "obj\\filtre.obj"'
    rapide, lent = " /O2", " /Od /Zi /DFL_DEBUG"
    assert lignes == [
        ["exe", "Mesures.exe", debut + rapide + objets + ' /Fe"bin\\Mesures.exe"' + sources],
        ["exe", "Mesures.exe", debut + lent + objets + ' /Fe"bin\\Mesures.exe"' + sources],
        ["dll", "Mesures.dll", debut + rapide + " /LD" + objets + ' /Fe"bin\\Mesures.dll"' + sources + ' /link /IMPLIB:"bin\\Mesures.dll.lib"'],
        ["dll", "Mesures.dll", debut + lent + " /LD" + objets + ' /Fe"bin\\Mesures.dll"' + sources + ' /link /IMPLIB:"bin\\Mesures.dll.lib"'],
        ["lib", "Mesures.lib", debut + rapide + " /c /MD" + objets + sources + archive],
        ["lib", "Mesures.lib", debut + lent + " /c /MDd" + objets + sources + archive],
    ]


# --- l'éditeur, par son API --------------------------------------------------------------------------------------------------

def test_api():
    """Le type de sortie et les VI exportés : écrits dans project.json, rendus par l'état ; un VI renommé reste exporté, un VI
    supprimé ne l'est plus. « Exécuter » compile la bibliothèque et le dit."""
    with Server() as srv:
        d = bibliotheque(srv.workspace, {"Main": ([], [], []), "A": vi_de_recopies(("a", "f64")), "M": vi_de_recopies(("m", "mat"))}, [], "exe")
        manifeste(d, main="Main")

        def etat():
            return next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "Lib")

        def poste(route, attendu=200, **corps):
            code, res = srv.post("/api/project/" + route, {"project": "Lib", **corps})
            assert code == attendu, res
            return res
        assert (etat()["type"], etat()["exports"]) == ("exe", [])
        assert "sys" in poste("output", 400, type="sys")["error"]
        poste("output", type="dll")
        poste("export", vi="A")
        poste("export", vi="A")
        assert "introuvable" in poste("export", 400, vi="Absent")["error"]
        assert (lu(d)["type"], lu(d)["exports"], etat()["type"], etat()["exports"]) == ("dll", ["A"], "dll", ["A"])
        code, analyse = srv.post("/api/check", {"project": "Lib"})
        assert code == 200, analyse
        exportables = analyse["exportable"]
        assert exportables["A"] == {"name": "Lib_A"} and "matrice" in exportables["M"]["why"]
        code, res = srv.post("/api/build", {"project": "Lib", "run": True})
        assert code == 200 and "job" in res, res
        fin, entrees = srv.wait_job()
        dit = "".join(e["t"] + "\n" for e in entrees)
        assert fin["ok"] and "Lib.h" in dit and "ne s'exécute pas seule" in dit and "Exécution de" not in dit, dit
        code, res = srv.post("/api/vi/rename", {"project": "Lib", "vi": "A", "newName": "Mesure"})
        assert code == 200 and lu(d)["exports"] == ["Mesure"], res
        code, res = srv.post("/api/vi/delete", {"project": "Lib", "vi": "Mesure"})
        assert code == 200 and "exports" not in lu(d), res
        poste("export", vi="Main")
        poste("export", vi="Main", exported=False)
        poste("output", type="exe")
        assert lu(d) == {"format": 1, "name": "Lib", "type": "exe", "main": "Main"}
