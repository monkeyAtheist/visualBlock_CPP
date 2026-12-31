"""Les fichiers C et C++ libres d'un projet (dossier code/) : compilés avec le code généré ; les fonctions de leurs en-têtes
deviennent des blocs ; ils appellent les VI par leur en-tête ; les erreurs du compilateur leur sont rendues ; leur lecture et
leur écriture par le serveur. L'exemple compilé en .exe par l'outil de Windows, sous Wine : tests/test_windows.py.

    python3 -m pytest tests/test_fichiers_code.py
"""
import ctypes
import json
import os
import shutil
import subprocess
from urllib.parse import quote

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, make_project, node
from test_web import Plan, lance, valeurs


def ecrit(dossier, **fichiers):
    """Écrit des fichiers dans code/ : outils_h="…" pour outils.h."""
    os.makedirs(os.path.join(dossier, "code"), exist_ok=True)
    for cle, texte in fichiers.items():
        nom = ".".join(cle.rsplit("_", 1))
        with open(os.path.join(dossier, "code", nom), "w", encoding="utf-8") as f:
            f.write(texte)


def projet(root, plan, **fichiers):
    d = make_project(str(root), {"Main": plan.vi()}, name="P")
    ecrit(d, **fichiers)
    return d


def blocs(srv, project):
    st, r = srv.get(f"/api/blocks?project={quote(project)}")
    assert st == 200, r
    return {b["id"]: b for b in r["blocks"] if b["id"].startswith("fn.")}


def fonctions(srv, project, fichier):
    st, etat = srv.get("/api/state")
    p = next(p for p in etat["projects"] if p["name"] == project)
    return next(x for x in p["files"] if x["name"] == fichier)["functions"]


# --- compiler, appeler --------------------------------------------------------------------------------------------------

def test_l_exemple(tmp_path):
    """DemoFichiers : un VI appelle du C++ et du C écrits à la main, et ce C++ appelle un VI. Sans avertissement strict."""
    d = str(tmp_path / "DemoFichiers")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoFichiers"), d)
    lignes, _ = lance(d)
    assert valeurs(lignes) == {"moyenne": "5", "normalisées": "[0, 3.33333333333333, 6.66666666666667, 10]", "énergie": "120",
                               "résumé": "Essai : 4 valeurs, moyenne 5", "contrôle": "44790"}
    strict(d)
    cmake = open(os.path.join(d, "build", "gen", "CMakeLists.txt"), encoding="utf-8").read()
    assert "LANGUAGES C CXX" in cmake and '"../../code/checksum.c"' in cmake and '"../../code/measurements.cpp"' in cmake
    out = str(tmp_path / "cmake")
    subprocess.run(["cmake", "-S", os.path.join(d, "build", "gen"), "-B", out], check=True, capture_output=True, timeout=120)
    subprocess.run(["cmake", "--build", out], check=True, capture_output=True, timeout=300)


def test_dans_une_bibliotheque(tmp_path):
    """Le même projet, sorti en bibliothèque : ses fichiers libres y entrent, et le VI exporté les appelle."""
    d = str(tmp_path / "DemoFichiers")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoFichiers"), d)
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "name": "DemoFichiers", "type": "dll", "main": "Main", "exports": ["Main"]}, f)
    code, out = cli("build", d)
    assert code == 0, out
    lib = ctypes.CDLL(os.path.join(d, "build", "bin", "libDemoFichiers.so"))
    moyenne, energie = ctypes.c_double(), ctypes.c_double()
    tableau, nombre, resume, controle = ctypes.c_void_p(), ctypes.c_size_t(), ctypes.c_void_p(), ctypes.c_uint32()
    rendu = lib.DemoFichiers_Main(*(ctypes.byref(x) for x in (moyenne, tableau, nombre, energie, resume, controle)))
    assert (rendu, moyenne.value, nombre.value, energie.value, controle.value) == (0, 5, 4, 120, 44790)
    lib.DemoFichiers_free(tableau)
    lib.DemoFichiers_free(resume)
    code, out = cli("build", d, "--sortie", "lib")
    assert code == 0 and "code_measurements.o" in out, out


def test_les_types(tmp_path):
    """Chaque type pris en charge, dans les deux sens ; une référence lue et écrite ; les valeurs par défaut ; une adresse
    nulle rendue pour un texte ; un paramètre nommé comme la sortie."""
    p = Plan()
    p.sortie("long", (p.bloc("fn.t.plus_long", x=5), "result"))
    p.sortie("taille", (p.bloc("fn.t.taille", n=7), "result"))
    p.sortie("octet", (p.bloc("fn.t.octet", x=250), "result"))
    p.sortie("simple", (p.bloc("fn.t.simple", x=1.5), "result"))
    p.sortie("oui", (p.bloc("fn.t.inverse"), "result"))
    p.sortie("texte", (p.bloc("fn.t.texte", s="été"), "result"))
    p.sortie("nul", (p.bloc("fn.t.nul"), "result"))
    p.sortie("défauts", (p.bloc("fn.t.defauts"), "result"))
    r = p.bloc("fn.t.double_le", x=4)
    p.sortie("doublé", (r, "x_out"))
    p.sortie("retour", (r, "result"))
    p.sortie("mots", (p.bloc("fn.t.ajoute"), "mots_out"))
    p.sortie("homonyme", (p.bloc("fn.t.homonyme", result=3), "result_"))
    d = projet(tmp_path, p, t_h="""#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>
namespace t {
long plus_long(long x);
std::size_t taille(std::size_t n);
std::uint8_t octet(unsigned char x);
float simple(float x);
bool inverse(bool x = false);
std::string texte(std::string_view s);
const char* nul();
std::string defauts(int a = -3, double b = 2.5, const std::string& c = "ok", bool d = true);
int double_le(double& x);
void ajoute(std::vector<std::string>& mots);
inline int homonyme(int result) { return result + 1; }
}
""", t_cpp="""#include "t.h"
namespace t {
long plus_long(long x) { return x * 2; }
std::size_t taille(std::size_t n) { return n + 1; }
std::uint8_t octet(unsigned char x) { return x; }
float simple(float x) { return x * 2; }
bool inverse(bool x) { return !x; }
std::string texte(std::string_view s) { return "<" + std::string(s) + ">"; }
const char* nul() { return nullptr; }
std::string defauts(int a, double b, const std::string& c, bool d) { return std::to_string(a) + " " + std::to_string(b) + " " + c + (d ? " vrai" : " faux"); }
int double_le(double& x) { x *= 2; return 1; }
void ajoute(std::vector<std::string>& mots) { mots.push_back("un"); }
}
""")
    lignes, _ = lance(d)
    assert valeurs(lignes) == {"long": "10", "taille": "8", "octet": "250", "simple": "3", "oui": "true", "texte": "<été>", "nul": "",
                               "défauts": "-3 2.500000 ok vrai", "doublé": "8", "retour": "1", "mots": '["un"]', "homonyme": "4"}
    strict(d)


def test_recompiler_ce_qui_change(tmp_path):
    """Un fichier libre changé se recompile, seul ; un en-tête changé, inclus entre guillemets ou entre chevrons, recompile
    ceux qui l'incluent ; rien de changé, rien n'est lancé."""
    p = Plan()
    p.sortie("n", (p.bloc("fn.f"), "result"))
    d = projet(tmp_path, p, f_h="int f();\n", f_cpp='#include "f.h"\n#include <valeur.h>\nint f() { return VALEUR; }\n',
               valeur_h="#define VALEUR 1\n", autre_cpp="int autre() { return 0; }\n")
    assert "n = 1" in cli("run", d)[1]
    assert "Déjà compilé" in cli("run", d)[1]
    ecrit(d, valeur_h="#define VALEUR 2\n")
    r = cli("run", d)[1]
    assert "n = 2" in r and "code_f.o" in r and "-c ../code/autre.cpp" not in r and "-c gen/vi_Main.cpp" not in r, r


def test_une_erreur_rendue_au_fichier(tmp_path):
    """Une faute dans un fichier libre : le fichier et la ligne, même quand un en-tête du système la signale."""
    d = projet(tmp_path, Plan(), a_cpp="int a()\n{\n    return inconnu;\n}\n")
    code, r = cli("build", d)
    assert code == 1 and "[code/a.cpp, ligne 3]" in r and "inconnu" in r, r
    ecrit(d, a_cpp="#include <algorithm>\n#include <vector>\nstruct S {};\nvoid a(std::vector<S>& v)\n{\n    std::sort(v.begin(), v.end());\n}\n")
    assert "[code/a.cpp, ligne 6]" in cli("build", d)[1]


def test_un_vi_en_faute_appele_par_un_fichier(tmp_path):
    """Un VI que seul un fichier libre appelle fait partie du programme : ses erreurs arrêtent la génération."""
    casse = Plan()
    casse.pose(node("n1", "bloc.absent", 0, 0))
    d = make_project(str(tmp_path), {"Main": Plan().vi(), "Casse": casse.vi()}, name="P")
    assert cli("build", d)[0] == 0
    ecrit(d, a_cpp='// #include "vi_Autre.h"\n#include "vi_Casse.h"\n')
    code, r = cli("build", d)
    assert code == 1 and "Le VI « Casse » contient des erreurs" in r, r


# --- lire les en-têtes --------------------------------------------------------------------------------------------------

def test_ce_qui_ne_devient_pas_un_bloc(tmp_path):
    """Ce qu'on ne sait pas appeler est dit, avec la raison ; ce qui n'est pas une fonction est sauté ; un bloc dont la
    fonction disparaît le dit."""
    entete = """#pragma once
#include <vector>
#define MACRO(x) f(x)
#if 0
int ecartee();
#endif
/* int commentee(); */
extern "C" {
EXPORT_API int __stdcall exportee(int a);   // au bout de la ligne
}
class C { public: int methode(); C(); };
struct P { int x; } p;
typedef int (*rappel)(int);
template <class T> T modele(T x) { return x; }
using entier = int;
int tableau[] = {1, 2};
int variable = calcul(3);
C operator+(const C& a, const C& b);
int C::methode();
[[nodiscard]] static inline int corps(int x) { if (x) { return 1; } return 2; }
namespace a::b {
/* Une ligne.
 * Deux lignes. */
constexpr double profonde(const double x) noexcept; namespace { int anonyme(); } }
namespace c = a::b;
int pointeur(double* x);
int tab(double x[3]);
int variable_c(const char* f, ...);
int cb(void (*f)(int));
P structure();
void ref(long& x);
std::vector<P> vecteur();
int surcharge(int x);
int surcharge(double x);
int fin(void);
"""
    d = projet(tmp_path / "ws", Plan(), e_h=entete)
    with Server(workspace=os.path.dirname(d)) as srv:
        f = fonctions(srv, "P", "e.h")
        assert [x["name"] for x in f if "block" in x] == ["exportee", "corps", "a::b::profonde", "a::b::anonyme", "surcharge", "fin"]
        raisons = {x["name"]: x["why"] for x in f if "why" in x}
        assert list(raisons) == ["pointeur", "tab", "variable_c", "cb", "structure", "ref", "vecteur", "surcharge"]
        assert "référence" in raisons["pointeur"] and "arguments variables" in raisons["variable_c"] and "« P »" in raisons["structure"]
        b = blocs(srv, "P")
        assert b["fn.exportee"]["description"].startswith("au bout de la ligne")
        assert b["fn.a.b.profonde"]["description"].startswith("Une ligne.\nDeux lignes.")
        assert b["fn.surcharge"]["inputs"][0]["type"] == "i32"


def test_un_bloc_dont_la_fonction_disparait(tmp_path):
    p = Plan()
    p.bloc("fn.f")
    d = projet(tmp_path, p, f_h="int f();\n")
    assert cli("check", d)[0] == 0
    ecrit(d, f_h="int* f();\n")
    assert "La fonction « f », déclarée dans code/f.h, ne devient pas un bloc" in cli("check", d)[1]
    ecrit(d, f_h="\n")
    assert "Aucun en-tête du dossier code/ ne déclare plus la fonction « f »" in cli("check", d)[1]


def test_un_en_tete_c_sans_extern(tmp_path):
    d = projet(tmp_path, Plan(), f_h="int f(void);\n", f_c="int f(void) { return 1; }\n")
    assert "extern \"C\"" in cli("check", d)[1]


# --- le serveur ---------------------------------------------------------------------------------------------------------

def test_lire_ecrire(tmp_path):
    """Créer, lire, enregistrer, renommer, supprimer ; les fins de ligne et la marque d'ordre gardées ; un fichier changé
    ailleurs n'est pas écrasé ; un texte qui n'est pas de l'UTF-8 ne s'ouvre pas ; rien hors de code/."""
    d = projet(tmp_path / "ws", Plan())
    code = os.path.join(d, "code")
    with Server(workspace=os.path.dirname(d)) as srv:
        def post(route, **corps):
            return srv.post("/api/code/" + route, dict(corps, project="P"))
        assert post("create", name="a.cpp")[0] == 200
        assert post("create", name="A.CPP")[0] == 400                       # le même, sous Windows
        for nom in ("a.txt", "../b.cpp", "vi_x.h", "fl_runtime.h", "main.cpp", "math.h", "é.cpp", "a b.h", "con.h", ""):
            assert post("create", name=nom)[0] == 400, nom
        with open(os.path.join(code, "a.cpp"), "wb") as f:
            f.write(b"\xef\xbb\xbfint a;\r\nint b;\r\n")
        st, r = srv.get("/api/code?project=P&name=a.cpp")
        assert r["text"] == "int a;\nint b;\n"
        st, s = post("save", name="a.cpp", text="int a;\nint c;\n", digest=r["digest"])
        assert st == 200
        assert open(os.path.join(code, "a.cpp"), "rb").read() == b"\xef\xbb\xbfint a;\r\nint c;\r\n"
        # Changé ailleurs : refusé, puis écrasé sur demande.
        assert post("save", name="a.cpp", text="x", digest=r["digest"])[0] == 409
        assert open(os.path.join(code, "a.cpp"), "rb").read().endswith(b"int c;\r\n")
        assert post("save", name="a.cpp", text="int d;\n", digest="")[0] == 200
        assert post("rename", name="a.cpp", newName="b.cpp")[0] == 200
        assert post("save", name="a.cpp", text="x", digest=s["digest"])[0] == 409   # renommé ailleurs : il ne revient pas
        assert os.listdir(code) == ["b.cpp"]
        with open(os.path.join(code, "latin.c"), "wb") as f:
            f.write("/* été */".encode("latin-1"))
        st, r = srv.get("/api/code?project=P&name=latin.c")
        assert st == 400 and "UTF-8" in r["error"]
        for nom in ("../project.json", "../../P/code/b.cpp", "..%2Fx.cpp"):
            assert srv.get(f"/api/code?project=P&name={nom}")[0] == 400
        assert post("delete", name="b.cpp")[0] == 200
        assert os.listdir(code) == ["latin.c"]
        assert any("P - b" in n and n.endswith(".cpp") for n in os.listdir(os.path.join(srv.workspace, ".corbeille")))


def test_copier_un_projet_emporte_ses_fichiers(tmp_path):
    with Server() as srv:
        assert srv.post("/api/project/example", {"example": "DemoFichiers", "name": "Copie"})[0] == 200
        assert srv.post("/api/project/duplicate", {"project": "Copie", "newName": "Copie 2"})[0] == 200
        assert sorted(os.listdir(os.path.join(srv.workspace, "Copie 2", "code"))) == ["checksum.c", "checksum.h", "measurements.cpp", "measurements.h"]
        assert sorted(blocs(srv, "Copie 2")) == ["fn.fletcher16", "fn.measurements.average", "fn.measurements.energy", "fn.measurements.normalize",
                                                 "fn.measurements.summary"]
