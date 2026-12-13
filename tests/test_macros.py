"""Macros et compilation conditionnelle (0.25). Un projet a ses macros (macros.json, la page « Macros »),
écrites dans fl_macros.h ; un VI peut avoir les siennes, définies en tête de son fichier. Une structure de
désactivation « selon une condition » garde ses deux cadres, entre #if (ou #ifdef, #ifndef) et #else ;
le nœud « Valeur d'une macro » lit la valeur d'une macro dans le diagramme.

    python3 -m pytest tests/test_macros.py
"""
import json
import os
import re

from harness import Server
from test_arrays import strict
from test_core import cli, make_project, node, program_output, wire
from test_execution import frame
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def write_macros(d, macros):
    with open(os.path.join(d, "macros.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "macros": macros}, f, ensure_ascii=False)


def write_vi(d, name, nodes, wires, variables=(), macros=None):
    data = {"format": 17, "description": "", "variables": list(variables), "diagram": {"nodes": nodes, "wires": wires}}
    if macros is not None:
        data["macros"] = macros
    with open(os.path.join(d, name + ".vi.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def say(nid, text, x, y):
    """Un « Afficher » de la constante text, dans un cadre : deux nœuds et leur fil."""
    return [const(nid + "c", "string", text, x, y), show(nid, x + 160, y)], [wire(nid, (nid + "c", "out"), (nid, "x"))]


def choice(nid, y, condition, active, inactive):
    a_nodes, a_wires = say(nid + "a", active, 30, 40)
    i_nodes, i_wires = say(nid + "i", inactive, 30, 40)
    return struct(nid, "disable", 40, y, 400, 140, frames=[frame(a_nodes, a_wires), frame(i_nodes, i_wires)], state="macro", condition=condition)


PROJECT_MACROS = [
    {"name": "SIMULATION", "description": "le banc est simulé"},
    {"name": "NB_VOIES", "value": "8"},
    {"name": "GAIN", "value": "2.5"},
    {"name": "NOM", "value": "\"banc B\""},
    {"name": "DOUBLE", "value": "(NB_VOIES * 2)"},
    {"name": "TRACE", "active": False},
]


def main_vi():
    nodes = [
        choice("d1", 0, "defined(SIMULATION)", "simulation", "banc réel"),
        choice("d2", 200, "!defined(TRACE)", "sans trace", "trace"),
        choice("d3", 400, "NB_VOIES > 4 && defined(SIMULATION)", "grand", "petit"),
        node("m1", "macro", 40, 600, name="NB_VOIES"), node("m2", "macro", 40, 640, name="GAIN"),
        node("m3", "macro", 40, 680, name="NOM"), node("m4", "macro", 40, 720, name="DOUBLE"),
        show("s1", 500, 600), show("s2", 500, 640), show("s3", 500, 680), show("s4", 500, 720),
    ]
    wires = [wire(1, ("m1", "out"), ("s1", "x")), wire(2, ("m2", "out"), ("s2", "x")), wire(3, ("m3", "out"), ("s3", "x")), wire(4, ("m4", "out"), ("s4", "x"))]
    return nodes, wires


def test_macros_du_projet_et_compilation_conditionnelle(tmp_path):
    d = make_project(str(tmp_path), {"Main": main_vi()})
    write_macros(d, PROJECT_MACROS)
    code, out = cli("run", d)
    assert code == 0, out[-3000:]
    assert program_output(out) == ["simulation", "sans trace", "grand", "8", "2.5", "banc B", "16"]

    with open(os.path.join(d, "build", "gen", "fl_macros.h"), encoding="utf-8") as f:
        header = f.read()
    assert "// le banc est simulé\n#define SIMULATION\n#define NB_VOIES 8\n#define GAIN 2.5\n" in header
    assert '#define NOM "banc B"\n#define DOUBLE (NB_VOIES * 2)\n// #define TRACE   (désactivée)\n' in header
    cpp = generated(d)
    assert cpp.index('#include "fl_runtime.h"\n') < cpp.index('#include "fl_macros.h"\n')
    assert "#ifdef SIMULATION\n" in cpp and "#ifndef TRACE\n" in cpp and "#if NB_VOIES > 4 && defined(SIMULATION)\n" in cpp
    assert cpp.count("#else\n") == 3 and cpp.count("#endif\n") == 3
    assert "// Structure de désactivation [d1] : cadre Actif si « defined(SIMULATION) » à la compilation, cadre Inactif sinon" in cpp
    assert "flrt::print((NB_VOIES));" in cpp and "flrt::print(std::string(NOM));" in cpp
    strict(d)

    # La page des macros change la compilation, sans toucher au VI.
    macros = [dict(m) for m in PROJECT_MACROS]
    macros[0]["active"] = False
    macros[1]["value"] = "3"
    del macros[5]["active"]
    write_macros(d, macros)
    code, out = cli("run", d)
    assert code == 0, out[-3000:]
    assert program_output(out) == ["banc réel", "trace", "petit", "3", "2.5", "banc B", "6"]
    assert "// #define SIMULATION   (désactivée)\n" in open(os.path.join(d, "build", "gen", "fl_macros.h"), encoding="utf-8").read()
    strict(d)


def test_la_condition_suit_le_mode_debogage(tmp_path):
    """FL_DEBUG est une macro comme une autre : défini quand le programme est construit en mode Débogage."""
    nodes = [choice("d1", 0, "defined(FL_DEBUG) || defined(BAVARD)", "détails", "résumé")]
    d = make_project(str(tmp_path), {"Main": (nodes, [])})
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["résumé"], out
    code, out = cli("run", d, "--debug")
    assert code == 0 and program_output(out) == ["détails"], out
    strict(d)
    strict(d, "-DFL_DEBUG")


def test_un_seul_cadre_garni_et_les_valeurs_qui_le_traversent(tmp_path):
    """Un cadre vide n'écrit rien : #ifdef sans #else, ou #ifndef pour le seul cadre Inactif. Une valeur
    câblée dans un seul des deux cadres reste « utilisée » dans l'autre configuration."""
    a_nodes, a_wires = say("a", "actif", 30, 40)
    box1 = struct("d1", "disable", 40, 0, 400, 140, frames=[frame(a_nodes, a_wires), frame([])], state="macro", condition="defined(X1)")
    i_nodes, i_wires = say("i", "inactif", 30, 40)
    box2 = struct("d2", "disable", 40, 200, 400, 140, frames=[frame([]), frame(i_nodes, i_wires)], state="macro", condition="X2 == 3")
    box3 = struct("d3", "disable", 40, 400, 400, 140, tunnels=[("t1", "in", 40)], frames=[
        frame([show("p", 60, 30)], [wire(10, ("d3", "t1"), ("p", "x"))]), frame([])], state="macro", condition="defined(X1)")
    nodes = [box1, box2, const("c", "i32", 41, 0, 440), node("inc", "num.inc", 0, 480), box3]
    wires = [wire(1, ("c", "out"), ("inc", "x")), wire(2, ("inc", "out"), ("d3", "t1"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["inactif"], out
    cpp = generated(d)
    assert "#ifdef X1\n" in cpp and "#if !(X2 == 3)\n" in cpp and "#else" not in cpp
    assert re.search(r"\(void\)\w+;   // utilisé selon la condition : jamais signalé comme inutilisé\n", cpp), cpp
    strict(d)
    write_macros(d, [{"name": "X1"}, {"name": "X2", "value": "3"}])
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["actif", "42"], out
    strict(d)


def test_macros_d_un_vi(tmp_path):
    """Une macro du VI n'est vue que de lui : définie après ses inclusions, absente des autres VI."""
    d = make_project(str(tmp_path), {"Main": ([node("call", "subvi", 40, 40, vi="Mesure"), choice("d1", 200, "defined(LOCALE)", "vue", "pas vue")], [])})
    nodes = [choice("d1", 0, "MODE == 2", "mode 2", "autre mode"), node("m", "macro", 40, 200, name="MODE"), show("s", 300, 200)]
    write_vi(d, "Mesure", nodes, [wire(1, ("m", "out"), ("s", "x"))],
             macros=[{"name": "MODE", "value": "2", "description": "mode de mesure"}, {"name": "LOCALE"}, {"name": "ARRET", "active": False}])
    code, out = cli("run", d)
    assert code == 0, out[-3000:]
    assert program_output(out) == ["mode 2", "2", "pas vue"]
    sub = generated(d, "vi_Mesure.cpp")
    assert '#include "fl_runtime.h"\n' in sub and "fl_macros.h" not in sub   # le projet n'a pas de macro
    assert "// Macros du VI.\n#define MODE 2   // mode de mesure\n#define LOCALE\n// #define ARRET   (désactivée)\n" in sub
    assert sub.index("#define MODE 2") > sub.index('#include "vi_Mesure.h"')
    assert "MODE" not in generated(d)
    assert not os.path.exists(os.path.join(d, "build", "gen", "fl_macros.h"))
    strict(d)


def test_les_macros_sont_verifiees(tmp_path):
    d = make_project(str(tmp_path), {"Main": ([
        node("m0", "macro", 0, 0), node("m1", "macro", 0, 40, name="INCONNUE"), node("m2", "macro", 0, 80, name="SIMULATION"),
        node("m3", "macro", 0, 120, name="MOT"), node("m4", "macro", 0, 160, name="ETEINTE"),
        node("m5", "macro", 0, 200, name="CITE"),
        struct("d1", "disable", 0, 300, 300, 120, frames=[frame([]), frame([])], state="macro"),
        struct("d2", "disable", 0, 500, 300, 120, frames=[frame([]), frame([])], state="macro", condition="defined("),
        struct("d3", "disable", 0, 700, 300, 120, frames=[frame([]), frame([])], state="macro", condition="SIMULATION > 1"),
        struct("d4", "disable", 0, 900, 300, 120, frames=[frame([]), frame([])], state="macro", condition="BOUCLE == 1"),
        struct("d5", "disable", 0, 1100, 300, 120, frames=[frame([]), frame([])], state="macro", condition="9223372036854775807 + 1 > 0"),
        const("c", "i32", 1, 0, 1300), wr("w", "v1", 100, 1300),
    ], [wire(1, ("c", "out"), ("w", "in"))], [var("v1", "SEUIL")])},
        globals=[{"id": "g1", "name": "NB_VOIES", "type": "i32", "default": 0}])
    write_macros(d, [
        {"name": "SIMULATION"}, {"name": "simulation"}, {"name": "FL_TRACE"}, {"name": "NAN"}, {"name": "SIMULATION"}, {"name": "T"},
        {"name": "MOT", "value": "banc"}, {"name": "ETEINTE", "value": "1", "active": False}, {"name": "COUPEE", "value": "1 \\"},
        {"name": "SEUIL", "value": "3"}, {"name": "NB_VOIES", "value": "8"}, {"name": "CITE", "value": "defined(SIMULATION)"},
        {"name": "BOUCLE", "value": "BOUCLE + 1"},
    ])
    code, out = cli("check", d)
    assert code == 1
    for message in (
        "La macro « simulation » du projet : « simulation » : un nom de macro commence par une capitale (A à Z).",
        "La macro « FL_TRACE » du projet : « FL_TRACE » : les noms qui commencent par FL_ sont réservés à Filaire (FL_DEBUG…).",
        "La macro « NAN » du projet : « NAN » est déjà un nom du C++ ou de sa bibliothèque.",
        "Deux macros du projet portent le nom « SIMULATION » : la seconde redéfinirait la première.",
        "La macro « T » du projet : « T » est le nom du paramètre d'un modèle variadique dans le code généré (template <typename... T>).",
        "La macro « COUPEE » du projet : sa valeur ne peut pas finir par « \\ », qui la prolongerait sur la ligne suivante.",
        "La variable globale « NB_VOIES » s'écrit « NB_VOIES » en C++, comme une macro du projet",
        "erreur [Main / m0] : Ce nœud ne désigne aucune macro : choisissez-en une dans ses propriétés.",
        "erreur [Main / m1] : La macro « INCONNUE » n'existe ni sur la page des macros du projet, ni dans ce VI.",
        "erreur [Main / m2] : La macro « SIMULATION » n'a pas de valeur : elle se teste (defined), elle ne se lit pas.",
        "erreur [Main / m3] : La valeur de la macro « MOT » (« banc ») n'est ni un nombre, ni une chaîne, ni un booléen",
        "erreur [Main / m4] : La macro « ETEINTE » est désactivée : elle n'est pas définie, et ne se lit donc pas.",
        "erreur [Main / m5] : La valeur de la macro « CITE » (« defined(SIMULATION) ») n'est ni un nombre",
        "erreur [Main / d1] : Cette désactivation « selon une condition » n'a pas de condition",
        "erreur [Main / d2] : La condition de cette désactivation ne se lit pas : defined attend le nom d'une macro.",
        "erreur [Main / d3] : La condition de cette désactivation ne se lit pas : la macro SIMULATION n'a pas de valeur : testez-la par defined(SIMULATION).",
        "erreur [Main / d4] : La condition de cette désactivation ne se lit pas : la macro BOUCLE se cite elle-même.",
        "erreur [Main / d5] : La condition de cette désactivation ne se lit pas : un calcul dépasse les entiers de 64 bits.",
        "La variable « SEUIL » s'écrit « SEUIL » en C++, comme une macro",
    ):
        assert message in out, message + "\n---\n" + out
    assert out.count("« NB_VOIES » s'écrit") == 1   # dite une fois, au niveau du projet

    # Une macro du VI ne reprend pas le nom d'une macro active du projet.
    d = make_project(str(tmp_path / "b"), {"Main": ([], [])})
    write_macros(d, [{"name": "MODE", "value": "1"}, {"name": "VIEILLE", "active": False}])
    write_vi(d, "Main", [], [], macros=[{"name": "MODE", "value": "2"}, {"name": "VIEILLE", "value": "2"}])
    code, out = cli("check", d)
    assert code == 1
    assert "La macro « MODE » du VI porte le nom d'une macro du projet : le #define du VI la redéfinirait. Donnez-lui un autre nom." in out
    assert "VIEILLE" not in out


def conditions(srv, macros, cases):
    """Valeurs de conditions vues par l'éditeur : [sans FL_DEBUG, avec FL_DEBUG] par désactivation."""
    nodes = [struct(f"d{k}", "disable", 0, 200 * k, 300, 120, frames=[frame([]), frame([])], state="macro", condition=c) for k, c in enumerate(cases)]
    vi = {"format": 17, "description": "", "macros": macros, "diagram": {"nodes": nodes, "wires": []}}
    code, res = srv.post("/api/check", {"project": "P", "overrides": {"Main": vi}})
    assert code == 200, res
    errors = [x["message"] for x in res["diagnostics"] if x["severity"] == "error"]
    assert not errors, errors
    got = res["vis"]["Main"].get("conditions", {})
    return [got[f"d{k}"] for k in range(len(cases))]


def test_l_editeur_connait_la_valeur_des_conditions(tmp_path):
    make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        macros = [{"name": "A", "value": "3"}, {"name": "B", "value": "A * 2 + 1"}, {"name": "H", "value": "0x10"}, {"name": "VIDE"},
                  {"name": "OFF", "value": "1", "active": False}, {"name": "VRAI", "value": "true"}]
        cases = ["defined(A)", "defined OFF", "!defined(VIDE)", "B == 7", "H / 4 % 3 == 1", "(A + 1) * 2 > 7 && !(A < 0)",
                 "INCONNU == 0", "0b101 == 5 && 017 == 15", "defined(FL_DEBUG)", "!defined(FL_DEBUG) || A >= 3", "VRAI", "-A + 4 == +1", "!!A"]
        assert conditions(srv, macros, cases) == [
            [True, True], [False, False], [False, False], [True, True], [True, True], [True, True],
            [True, True], [True, True], [False, True], [True, True], [True, True], [True, True], [True, True]]


def test_page_des_macros(tmp_path):
    """La page « Macros » écrit macros.json, que l'état de l'éditeur renvoie ; vide, le fichier disparaît."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        macros = [{"name": "SIMULATION", "description": "banc simulé"}, {"name": "NB", "value": "4", "active": False}]
        assert srv.post("/api/project/macros", {"project": "P", "macros": macros})[0] == 200
        with open(os.path.join(d, "macros.json"), encoding="utf-8") as f:
            text = f.read()
        assert json.loads(text) == {"format": 1, "macros": macros}
        assert text == ('{\n  "format": 1,\n  "macros": [\n    {"name": "SIMULATION", "description": "banc simulé"},\n'
                        '    {"name": "NB", "value": "4", "active": false}\n  ]\n}\n')   # une macro par ligne
        code, state = srv.get("/api/state")
        assert code == 200
        assert next(p for p in state["projects"] if p["name"] == "P")["macros"] == macros
        code, res = srv.post("/api/codegen", {"project": "P", "macros": True})
        assert code == 200 and [f["name"] for f in res["files"]] == ["fl_macros.h"]
        assert "// banc simulé\n#define SIMULATION\n// #define NB 4   (désactivée)\n" in res["files"][0]["content"]
        code, res = srv.post("/api/project/macros", {"project": "P", "macros": [{"value": "1"}]})
        assert code == 400 and "nom" in json.dumps(res, ensure_ascii=False)
        assert srv.post("/api/project/macros", {"project": "P", "macros": []})[0] == 200
        assert not os.path.exists(os.path.join(d, "macros.json"))


def test_format_17(tmp_path):
    """Un VI n'est au format 17 que s'il a des macros, une désactivation selon une condition ou une
    valeur de macro : sinon les versions d'avant le lisent encore."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    vis = {
        "Simple": {"format": 6, "description": "", "diagram": {"nodes": [const("c", "i32", 1, 0, 0)], "wires": []}},
        "AvecMacros": {"format": 6, "description": "", "macros": [{"name": "X"}], "diagram": {"nodes": [], "wires": []}},
        "Condition": {"format": 6, "description": "", "diagram": {"nodes": [
            struct("d", "disable", 0, 0, 300, 120, frames=[frame([]), frame([])], state="macro", condition="defined(X)")], "wires": []}},
        "Valeur": {"format": 6, "description": "", "diagram": {"nodes": [node("m", "macro", 0, 0, name="X")], "wires": []}},
    }
    with Server(workspace=str(tmp_path)) as srv:
        for name, data in vis.items():
            assert srv.post("/api/vi/save", {"project": "P", "vi": name, "data": data})[0] == 200
        formats = {}
        for name in vis:
            with open(os.path.join(d, name + ".vi.json"), encoding="utf-8") as f:
                saved = json.load(f)
            formats[name] = saved["format"]
            if name == "AvecMacros":
                assert saved["macros"] == [{"name": "X"}]
            if name == "Condition":
                assert saved["diagram"]["nodes"][0]["props"] == {"state": "macro", "condition": "defined(X)"}
        assert formats == {"Simple": 1, "AvecMacros": 17, "Condition": 17, "Valeur": 17}
