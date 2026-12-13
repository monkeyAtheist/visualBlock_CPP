"""Macros-fonctions et directives (0.28). Une liste de macros, du projet ou d'un VI, a ses macros-fonctions,
NOM(a, b), variadiques ou non, et ses instructions, dont le corps s'écrit do { … } while (0) ; et ses
directives, #ifdef, #ifndef, #if, #elif, #else, #endif, #undef et #error. Elle se lit dans l'ordre, sans
puis avec FL_DEBUG. Le bloc « Appeler une macro » appelle une macro-fonction dans un diagramme.

    python3 -m pytest tests/test_macros_fonctions.py
"""
import json
import os
import re

from harness import Server
from test_arrays import strict
from test_code import code
from test_core import cli, make_project, node, program_output, wire
from test_macros import choice, write_macros, write_vi
from test_structures import generated
from test_variables import const, show


def set_standard(d, standard):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["standard"] = standard
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False)


def fl_macros(d):
    with open(os.path.join(d, "build", "gen", "fl_macros.h"), encoding="utf-8") as f:
        text = f.read()
    return text[text.index("#pragma once\n\n") + len("#pragma once\n\n"):]


PROJECT = [
    {"name": "SIMULATION", "description": "banc simulé"},
    {"directive": "ifdef", "name": "SIMULATION"},
    {"name": "NB_VOIES", "value": "4"},
    {"directive": "else"},
    {"name": "NB_VOIES", "value": "16"},
    {"directive": "endif"},
    {"name": "CARRE", "params": ["x"], "value": "((x) * (x))", "description": "le carré"},
    {"name": "PLUS_GRAND", "params": ["a", "b"], "value": "((a) > (b) ? (a) : (b))"},
    {"name": "ECHANGER", "params": ["a", "b"], "value": "auto t_ = a;\na = b;\nb = t_;", "statement": True},
    {"name": "TEXTE", "params": ["x"], "value": "#x"},
    {"name": "COLLER", "params": ["a", "b"], "value": "a##b"},
    {"name": "VIDER", "params": ["x"], "value": "x = 0;", "statement": True, "active": False},
    {"directive": "if", "condition": "NB_VOIES > 8"},
    {"directive": "error", "message": "trop de voies pour ce banc"},
    {"directive": "endif"},
]

FL_MACROS = """// banc simulé
#define SIMULATION
#ifdef SIMULATION
#  define NB_VOIES 4
#else
#  define NB_VOIES 16
#endif
// le carré
#define CARRE(x) ((x) * (x))
#define PLUS_GRAND(a, b) ((a) > (b) ? (a) : (b))
#define ECHANGER(a, b) \\
    do { \\
        auto t_ = a; \\
        a = b; \\
        b = t_; \\
    } while (0)
#define TEXTE(x) #x
#define COLLER(a, b) a##b
// #define VIDER(x) do { x = 0; } while (0)   (désactivée)
#if NB_VOIES > 8
#  error trop de voies pour ce banc
#endif
"""

BODY = """int u = 3, v = 5;
ECHANGER(u, v);
y = CARRE(x) + PLUS_GRAND(u, v) + NB_VOIES;
s = TEXTE(bonjour);
const int COLLER(un, deux) = 12;
n = undeux + u;"""


def test_les_macros_fonctions_et_les_directives_du_projet(tmp_path):
    nodes = [const("c", "f64", 2.0, 0, 0),
             code("k", 120, 0, BODY, inputs=[("x", "x", "f64")], outputs=[("y", "y", "f64"), ("s", "s", "string"), ("n", "n", "i32")]),
             show("s1", 500, 0), show("s2", 500, 60), show("s3", 500, 120)]
    wires = [wire(1, ("c", "out"), ("k", "x")), wire(2, ("k", "y"), ("s1", "x")), wire(3, ("k", "s"), ("s2", "x")), wire(4, ("k", "n"), ("s3", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    write_macros(d, PROJECT)
    code_, out = cli("run", d)
    assert code_ == 0, out[-3000:]
    assert program_output(out) == ["13", "bonjour", "17"]   # 4 + 5 + 4 ; après l'échange, u vaut 5
    assert fl_macros(d) == FL_MACROS
    strict(d)

    # Sans SIMULATION, NB_VOIES vaut 16, et le #error est atteint, dans les deux modes : une erreur.
    write_macros(d, [dict(PROJECT[0], active=False)] + PROJECT[1:])
    code_, out = cli("check", d)
    assert code_ == 1
    assert "erreur : Le #error de la ligne 14 des macros du projet est atteint : la compilation s'y arrêterait (« trop de voies pour ce banc »)." in out, out

    # L'éditeur sait quelles lignes sont compilées, sans puis avec FL_DEBUG.
    with Server(workspace=str(tmp_path)) as srv:
        code_, res = srv.post("/api/check", {"project": "P"})
        assert code_ == 200
        lives = res["macroLive"]
        assert lives[2] == [False, False] and lives[4] == [True, True] and lives[13] == [True, True]
        assert [x["macro"] for x in res["diagnostics"] if "#error" in x["message"]] == [13]


def test_selon_le_mode_debogage(tmp_path):
    """FL_DEBUG est défini avant la première ligne en mode Débogage : une macro peut en dépendre, et le
    bloc « Valeur d'une macro » la lire dans les deux modes. Un #error atteint dans un seul mode avertit."""
    macros = [
        {"directive": "ifdef", "name": "FL_DEBUG"},
        {"name": "NIVEAU", "value": "3"},
        {"directive": "else"},
        {"name": "NIVEAU", "value": "1"},
        {"directive": "endif"},
    ]
    nodes = [node("m", "macro", 0, 0, name="NIVEAU"), show("s", 200, 0)]
    d = make_project(str(tmp_path), {"Main": (nodes, [wire(1, ("m", "out"), ("s", "x"))])})
    write_macros(d, macros)
    code_, out = cli("run", d)
    assert code_ == 0 and program_output(out) == ["1"], out
    code_, out = cli("run", d, "--debug")
    assert code_ == 0 and program_output(out) == ["3"], out
    strict(d)
    strict(d, "-DFL_DEBUG")
    with Server(workspace=str(tmp_path)) as srv:
        code_, res = srv.post("/api/check", {"project": "P"})
        assert res["macroLive"] == [[True, True], [False, True], [True, True], [True, False], [True, True]]

    write_macros(d, macros + [{"directive": "ifndef", "name": "FL_DEBUG"}, {"directive": "error", "message": "construisez en mode Débogage"},
                              {"directive": "endif"}])
    code_, out = cli("check", d)
    assert code_ == 0, out
    assert ("avertissement : Le #error de la ligne 7 des macros du projet est atteint hors du mode Débogage : la compilation s'y arrêterait "
            "(« construisez en mode Débogage »).") in out, out
    code_, out = cli("run", d, "--debug")
    assert code_ == 0 and program_output(out) == ["3"], out
    code_, out = cli("run", d)
    assert code_ != 0 and "construisez en mode Débogage" in out, out


def test_les_macros_d_un_vi_et_leurs_directives(tmp_path):
    """Les macros du VI se lisent à la suite de celles du projet : #ifdef y voit une macro du projet."""
    d = make_project(str(tmp_path), {"Main": ([node("call", "subvi", 40, 40, vi="Mesure")], [])})
    write_macros(d, [{"name": "SIMULATION"}])
    vi_macros = [
        {"directive": "ifdef", "name": "SIMULATION", "description": "la source selon le banc"},
        {"name": "SOURCE", "value": "\"simulée\""},
        {"directive": "else"},
        {"name": "SOURCE", "value": "\"réelle\""},
        {"directive": "endif"},
        {"name": "DOUBLE", "params": ["x"], "value": "(2 * (x))", "description": "deux fois"},
    ]
    nodes = [node("m", "macro", 0, 0, name="SOURCE"), show("s", 200, 0),
             code("k", 0, 100, "y = DOUBLE(21);", outputs=[("y", "y", "i32")]), show("s2", 400, 100)]
    write_vi(d, "Mesure", nodes, [wire(1, ("m", "out"), ("s", "x")), wire(2, ("k", "y"), ("s2", "x"))], macros=vi_macros)
    code_, out = cli("run", d)
    assert code_ == 0, out[-3000:]
    assert program_output(out) == ["simulée", "42"]
    sub = generated(d, "vi_Mesure.cpp")
    assert ("// Macros du VI.\n// la source selon le banc\n#ifdef SIMULATION\n#  define SOURCE \"simulée\"\n#else\n"
            "#  define SOURCE \"réelle\"\n#endif\n#define DOUBLE(x) (2 * (x))   // deux fois\n") in sub, sub
    strict(d)

    # Un VI ne redéfinit ni ne retire une macro du projet.
    write_vi(d, "Mesure", [], [], macros=[{"directive": "undef", "name": "SIMULATION"}, {"name": "SIMULATION", "value": "2"}])
    code_, out = cli("check", d)
    assert code_ == 1
    assert "Le #undef de « SIMULATION » retirerait une macro du projet : un VI ne retire que ses propres macros." in out, out
    assert "La macro « SIMULATION » du VI porte le nom d'une macro du projet : le #define du VI la redéfinirait." in out, out


def test_appeler_une_macro(tmp_path):
    """« Appeler une macro » : une entrée par paramètre, autant que voulu pour « ... » ; une sortie du type
    de la première entrée, ou d'un type donné, ou aucune pour une instruction."""
    macros = [
        {"name": "PLUS_GRAND", "params": ["a", "b"], "value": "((a) > (b) ? (a) : (b))"},
        {"name": "MOYENNE", "params": ["a", "b"], "value": "(((a) + (b)) / 2.0)", "result": "f64"},
        {"name": "PREMIER", "params": ["t"], "value": "((t)[0])", "result": "f64"},
        {"name": "TRACER", "params": ["..."], "value": "flrt::print(__VA_ARGS__);", "statement": True},
    ]
    nodes = [
        const("c1", "i32", 3, 0, 0), const("c2", "i32", 8, 0, 40),
        node("m1", "macrocall", 120, 0, name="PLUS_GRAND"), show("s1", 300, 0),
        const("c3", "f64", 2.0, 0, 100), node("m2", "macrocall", 120, 100, name="MOYENNE"), show("s2", 300, 100),
        const("c4", "f64_array", [1.5, 2.5], 0, 200), node("m3", "macrocall", 120, 200, name="PREMIER"), show("s3", 300, 200),
        node("p", "perso.premier", 0, 260), node("m5", "macrocall", 120, 260, name="PLUS_GRAND"), show("s5", 300, 260),
        const("c5", "string", "valeurs", 0, 300), node("m4", "macrocall", 120, 300, name="TRACER", repeat=3),
    ]
    wires = [
        wire(1, ("c1", "out"), ("m1", "a1")), wire(2, ("c2", "out"), ("m1", "a2")), wire(3, ("m1", "out"), ("s1", "x")),
        wire(4, ("c3", "out"), ("m2", "a1")), wire(5, ("c2", "out"), ("m2", "a2")), wire(6, ("m2", "out"), ("s2", "x")),
        wire(7, ("c4", "out"), ("m3", "a1")), wire(8, ("m3", "out"), ("s3", "x")),
        wire(9, ("c5", "out"), ("m4", "v")), wire(10, ("c1", "out"), ("m4", "v2")), wire(11, ("m1", "out"), ("m4", "v3")),
        wire(14, ("p", "out"), ("m5", "a1")),
        wire(15, ("c1", "out"), ("m5", "a2")), wire(16, ("m5", "out"), ("s5", "x")),
    ]
    # Un bloc recopié chez ceux qui le lisent, dont l'expression a des virgules hors de toute parenthèse :
    # argument d'une macro, il se met entre parenthèses.
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.premier", "name": "Premier de deux", "category": "Perso", "inline": True, "includes": ["<array>"],
         "outputs": [{"id": "out", "name": "premier", "type": "i32"}], "expr": "std::array<int32_t, 2>{3, 8}[0]"}]}
    d = make_project(str(tmp_path), {"Main": (nodes, wires)}, blocs={"perso.blocks.json": lib})
    write_macros(d, macros)
    code_, out = cli("run", d)
    assert code_ == 0, out[-3000:]
    assert sorted(program_output(out)) == ["1.5", "3", "5", "8", "valeurs 3 8"]
    cpp = generated(d)
    assert re.search(r"const int32_t plus_grand_m1 = PLUS_GRAND\(3, 8\);", cpp), cpp
    assert re.search(r"const double moyenne_m2 = MOYENNE\(2\.0, 8\);", cpp), cpp
    assert re.search(r"const double premier_m3 = PREMIER\(f64_array_c4\);", cpp), cpp
    assert "PLUS_GRAND((std::array<int32_t, 2>{3, 8}[0]), 3);" in cpp, cpp   # les virgules, protégées
    assert re.search(r"TRACER\(.+, 3, plus_grand_m1\);", cpp), cpp
    strict(d)

    # Ce que l'analyse refuse.
    nodes = [node("e1", "macrocall", 0, 0), node("e2", "macrocall", 0, 40, name="SEUIL"), node("e3", "macrocall", 0, 80, name="TRACER", repeat=17),
             node("e4", "macrocall", 0, 120, name="RIEN"), node("e5", "macro", 0, 160, name="PLUS_GRAND")]
    write_vi(d, "Main", nodes, [])
    write_macros(d, macros + [{"name": "SEUIL", "value": "3"}, {"name": "RIEN", "params": ["..."], "value": "0", "result": "first"}])
    code_, out = cli("check", d)
    assert code_ == 1
    for message in (
        "erreur [Main / e1] : Ce nœud n'appelle aucune macro : choisissez-en une dans ses propriétés.",
        "erreur [Main / e2] : La macro « SEUIL » ne prend pas de paramètres : elle se lit par le bloc « Valeur d'une macro », elle ne s'appelle pas.",
        "erreur [Main / e3] : Les arguments de « ... » de « TRACER » vont de 0 à 16.",
        "La macro « RIEN » du projet : « comme la première entrée » demande un paramètre nommé, qui donne cette entrée.",
        "erreur [Main / e5] : « PLUS_GRAND » est une macro-fonction : elle s'appelle, par le bloc « Appeler une macro », elle ne se lit pas.",
    ):
        assert message in out, message + "\n---\n" + out


def test_variadique_en_cpp20(tmp_path):
    """__VA_OPT__ demande le C++20 : la norme se choisit dans les propriétés du projet. Avec elle, une
    macro variadique s'appelle aussi sans argument pour « ... »."""
    macros = [{"name": "TRACER", "params": ["titre", "..."], "value": "flrt::print(titre __VA_OPT__(,) __VA_ARGS__);", "statement": True}]
    nodes = [const("c", "string", "seul", 0, 0), node("m1", "macrocall", 120, 0, name="TRACER", repeat=0),
             const("c2", "string", "avec", 0, 100), const("c3", "i32", 7, 0, 140), node("m2", "macrocall", 120, 100, name="TRACER", repeat=1)]
    wires = [wire(1, ("c", "out"), ("m1", "a1")), wire(2, ("c2", "out"), ("m2", "a1")), wire(3, ("c3", "out"), ("m2", "v"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    write_macros(d, macros)
    code_, out = cli("check", d)
    assert code_ == 1
    assert "La macro « TRACER » du projet : « __VA_OPT__ » demande le C++20 : choisissez-le pour le projet (« Norme du C++ »" in out, out
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.post("/api/project/standard", {"project": "P", "standard": "c++20"})[0] == 200
        code_, state = srv.get("/api/state")
        assert next(p for p in state["projects"] if p["name"] == "P")["standard"] == "c++20"
        code_, res = srv.post("/api/project/standard", {"project": "P", "standard": "c++23"})
        assert code_ == 400 and "c++23" in json.dumps(res, ensure_ascii=False)
    code_, out = cli("run", d)
    assert code_ == 0, out[-3000:]
    assert sorted(program_output(out)) == ["avec 7", "seul"]
    assert "#define TRACER(titre, ...) do { flrt::print(titre __VA_OPT__(,) __VA_ARGS__); } while (0)\n" in fl_macros(d)
    with open(os.path.join(d, "build", "gen", "CMakeLists.txt"), encoding="utf-8") as f:
        cmake = f.read()
    assert "set(CMAKE_CXX_STANDARD 20)" in cmake and "/Zc:preprocessor" in cmake
    strict(d)
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.post("/api/project/standard", {"project": "P", "standard": "c++17"})[0] == 200
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        assert "standard" not in json.load(f)   # le C++17 ne s'écrit pas : c'est la norme par défaut


def test_les_macros_fonctions_et_les_directives_sont_verifiees(tmp_path):
    d = make_project(str(tmp_path), {"Main": ([], [])})
    write_macros(d, [
        {"name": "A", "params": ["x", "x"], "value": "x"},
        {"name": "B", "params": ["...", "x"], "value": "x"},
        {"name": "C", "params": ["1x"], "value": "1"},
        {"name": "D", "params": ["__VA_ARGS__"], "value": "1"},
        {"name": "E", "params": ["_X"], "value": "1"},
        {"name": "F", "params": ["x"], "value": "#y"},
        {"name": "G", "params": ["x"], "value": "## x"},
        {"name": "H", "params": ["x"], "value": "__VA_ARGS__"},
        {"name": "I", "params": ["..."], "value": "f(0 __VA_OPT__(,) __VA_ARGS__)"},
        {"name": "J", "params": ["x"], "value": "x = 1; // un\nx = 2;"},
        {"name": "K", "params": ["x"], "value": "x = 1 \\\nx"},
        {"name": "L", "params": ["x"], "value": "x = 1", "statement": True},
        {"name": "M", "params": ["x"], "value": "x", "result": "rien"},
        {"name": "N", "params": ["x"], "value": "x;", "statement": True, "result": "f64"},
        {"name": "P_", "value": "a ##"},
        {"name": "CARRE", "params": ["x"], "value": "((x) * (x))"},
        {"directive": "else"},
        {"directive": "if", "condition": "CARRE(2) > 1"},
        {"directive": "endif"},
        {"directive": "if", "condition": "1 +"},
        {"directive": "else"},
        {"directive": "elif", "condition": "1"},
        {"directive": "endif"},
        {"directive": "endif"},
        {"directive": "undef", "name": "FL_DEBUG"},
        {"directive": "ifdef"},
    ])
    code_, out = cli("check", d)
    assert code_ == 1
    for message in (
        "La macro « A » du projet : deux paramètres s'appellent « x ».",
        "La macro « B » du projet : « ... » ne vient qu'en dernier, après les autres paramètres.",
        "La macro « C » du projet : « 1x » n'est pas un nom de paramètre (lettres, chiffres et _, sans chiffre au début).",
        "La macro « D » du projet : « __VA_ARGS__ » ne se déclare pas",
        "La macro « E » du projet : « _X » : les noms qui commencent par __ ou par _ et une capitale sont réservés au compilateur.",
        "La macro « F » du projet : « # » change un paramètre en chaîne : il précède le nom d'un paramètre (#x).",
        "La macro « G » du projet : « ## » colle deux morceaux : il ne peut ni commencer ni finir son corps.",
        "La macro « H » du projet : « __VA_ARGS__ » ne s'emploie que dans une macro variadique, dont le dernier paramètre est « ... ».",
        "La macro « I » du projet : « __VA_OPT__ » demande le C++20",
        "La macro « J » du projet : un commentaire « // » emporterait la suite de son corps",
        "La macro « K » du projet : une ligne de son corps finit par « \\ »",
        "La macro « L » du projet : une instruction se termine par « ; »",
        "La macro « M » du projet : « rien » n'est pas ce que peut rendre son appel",
        "La macro « N » du projet : une instruction (do { … } while (0)) ne rend rien",
        "La macro « P_ » du projet : « ## » colle deux morceaux : il ne peut ni commencer ni finir sa valeur.",
        "Le #else (ligne 17 des macros du projet) : il ne suit aucun #if, #ifdef ou #ifndef.",
        "La condition du #if « CARRE(2) > 1 » des macros du projet ne se lit pas : la macro CARRE prend des paramètres",
        "La condition du #if « 1 + » des macros du projet ne se lit pas : la condition s'arrête trop tôt.",
        "Le #elif (ligne 22 des macros du projet) : il vient après le #else de sa condition.",
        "Le #endif (ligne 24 des macros du projet) : il ne ferme aucun #if, #ifdef ou #ifndef.",
        "Le #undef (ligne 25 des macros du projet) : « FL_DEBUG » est réservé à Filaire : il ne se retire pas.",
        "Le #ifdef (ligne 26 des macros du projet) : il ne nomme aucune macro.",
        "Le #ifdef (ligne 26 des macros du projet) : il n'a pas son #endif.",
    ):
        assert message in out, message + "\n---\n" + out


def test_ce_que_lit_la_valeur_d_une_macro(tmp_path):
    """La macro lue doit être définie dans les deux modes, du même type ; une macro d'une branche jamais
    compilée ne se lit pas, ni une redéfinition en mode Débogage seulement."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    write_vi(d, "Main", [node("m1", "macro", 0, 0, name="DEBUG_SEUL"), node("m2", "macro", 0, 40, name="MORTE"),
                         node("m3", "macro", 0, 80, name="CHANGE")], [], macros=[
        {"directive": "ifdef", "name": "FL_DEBUG"}, {"name": "DEBUG_SEUL", "value": "1"}, {"name": "CHANGE", "value": "1.5"},
        {"directive": "else"}, {"name": "CHANGE", "value": "2"}, {"directive": "endif"},
        {"directive": "if", "condition": "0"}, {"name": "MORTE", "value": "1"}, {"directive": "endif"},
        {"name": "X", "value": "1"}, {"directive": "ifdef", "name": "FL_DEBUG"}, {"name": "X", "value": "2"}, {"directive": "endif"},
    ])
    code_, out = cli("check", d)
    assert code_ == 1
    for message in (
        "erreur [Main / m1] : La macro « DEBUG_SEUL » n'est définie qu'en mode Débogage : dans l'autre mode, ce bloc ne compilerait pas.",
        "erreur [Main / m2] : La macro « MORTE » n'est définie que dans une branche qui n'est pas compilée (#if, #ifdef…).",
        "erreur [Main / m3] : La macro « CHANGE » n'a pas le même type de valeur avec et sans le mode Débogage",
        "erreur [Main] : Deux macros du VI portent le nom « X » : la seconde redéfinirait la première. Placez-les dans deux branches d'un #if, "
        "ou retirez la première par un #undef. (avec FL_DEBUG : en mode Débogage)",
    ):
        assert message in out, message + "\n---\n" + out


def test_format_18_et_macros_json_format_2(tmp_path):
    """Une macro-fonction, une directive ou un appel de macro font un VI au format 18 et un macros.json au
    format 2 ; des macros simples gardent les formats que la 0.25 lit."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    vis = {
        "Simple": {"format": 6, "description": "", "macros": [{"name": "X"}], "diagram": {"nodes": [], "wires": []}},
        "Fonction": {"format": 6, "description": "", "macros": [{"name": "F", "params": ["a"], "value": "(a)"}], "diagram": {"nodes": [], "wires": []}},
        "Directive": {"format": 6, "description": "", "macros": [{"directive": "ifdef", "name": "X"}, {"directive": "endif"}],
                      "diagram": {"nodes": [], "wires": []}},
        "Appel": {"format": 6, "description": "", "diagram": {"nodes": [node("m", "macrocall", 0, 0, name="F")], "wires": []}},
    }
    with Server(workspace=str(tmp_path)) as srv:
        for name, data in vis.items():
            assert srv.post("/api/vi/save", {"project": "P", "vi": name, "data": data})[0] == 200
        formats = {}
        for name in vis:
            with open(os.path.join(d, name + ".vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            formats[name] = saved["format"]
            if name == "Fonction":
                assert saved["macros"] == [{"name": "F", "params": ["a"], "value": "(a)"}]
            if name == "Directive":
                assert saved["macros"] == [{"directive": "ifdef", "name": "X"}, {"directive": "endif"}]
        assert formats == {"Simple": 17, "Fonction": 18, "Directive": 18, "Appel": 18}

        assert srv.post("/api/project/macros", {"project": "P", "macros": [{"name": "A", "value": "1"}]})[0] == 200
        with open(os.path.join(d, "macros.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 1
        macros = [{"directive": "if", "condition": "A > 0", "description": "selon A"}, {"name": "B", "params": [], "value": "2"},
                  {"directive": "error", "message": "jamais", "active": False}, {"directive": "endif"}]
        assert srv.post("/api/project/macros", {"project": "P", "macros": macros})[0] == 200
        with open(os.path.join(d, "macros.json"), encoding="utf-8") as f:
            text = f.read()
        assert json.loads(text) == {"format": 2, "macros": macros}
        code_, state = srv.get("/api/state")
        assert next(p for p in state["projects"] if p["name"] == "P")["macros"] == macros
        code_, res = srv.post("/api/project/macros", {"project": "P", "macros": [{"directive": "pragma"}]})
        assert code_ == 400 and "pragma" in json.dumps(res, ensure_ascii=False)
