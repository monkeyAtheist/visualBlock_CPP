"""Formes variadiques de l'entrée et de la sortie répétables (0.22) : la liste variable du C (... et va_list)
et le modèle variadique du C++ (template <typename... T>), à côté du tableau des 0.18 et 0.21. Les nœuds
« Nombre d'arguments », « Argument suivant » et « Écrire l'argument suivant », sous les trois formes.

    python3 -m pytest tests/test_formes_variadiques.py
"""
import json
import os

from harness import Server
from test_arrays import strict
from test_core import check, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr


def repeated(v, form=None):
    v = dict(v, repeat=True)
    if form:
        v["form"] = form
    return v


def somme(form=None):
    """La somme des valeurs reçues et leur nombre : « Nombre d'arguments » donne le nombre de tours d'une
    boucle For, « Argument suivant » la valeur de chaque tour."""
    loop = struct("n2", "for", 160, 20, 300, 160, tunnels=[("t1", "shift", 60)], frames=[([
        node("nx", "argnext", 60, 40), node("ad", "num.add", 180, 40),
    ], [wire(10, ("n2", "t1"), ("ad", "x")), wire(11, ("nx", "out"), ("ad", "y")), wire(12, ("ad", "out"), ("n2", "t1"))])])
    return ([node("nc", "argcount", 20, 20), const("z", "f64", 0, 20, 80), loop, wr("w", "tot", 520, 60), wr("w2", "nb", 520, 140)],
            [wire(1, ("nc", "out"), ("n2", "n")), wire(2, ("z", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("w", "in")),
             wire(4, ("nc", "out"), ("w2", "in"))],
            [repeated(var("vals", "valeurs", "f64[]", "in", []), form), var("tot", "total", "f64", "out", 0),
             var("nb", "nombre", "i32", "out", 0)])


def lire(form=None):
    """Une sortie répétable seule, à la manière de scanf : 10, 20, 30… dans les sorties de l'appel."""
    loop = struct("n2", "for", 160, 20, 300, 160, frames=[([
        node("inc", "num.inc", 40, 40), const("k", "i32", 10, 40, 100), node("m", "num.mul", 140, 40), node("aw", "argwrite", 240, 40),
    ], [wire(10, ("n2", "i"), ("inc", "x")), wire(11, ("inc", "out"), ("m", "x")), wire(12, ("k", "out"), ("m", "y")),
        wire(13, ("m", "out"), ("aw", "in"))])])
    return ([node("nc", "argcount", 20, 20), loop], [wire(1, ("nc", "out"), ("n2", "n"))],
            [repeated(var("res", "résultats", "i32[]", "out", []), form)])


def carres(form=None):
    """Le carré de chaque valeur reçue, écrit dans la sortie en face."""
    loop = struct("n2", "for", 160, 20, 300, 160, frames=[([
        node("nx", "argnext", 40, 40), node("m", "num.mul", 140, 40), node("aw", "argwrite", 240, 40),
    ], [wire(10, ("nx", "out"), ("m", "x")), wire(11, ("nx", "out"), ("m", "y")), wire(12, ("m", "out"), ("aw", "in"))])])
    return ([node("nc", "argcount", 20, 20), loop], [wire(1, ("nc", "out"), ("n2", "n"))],
            [repeated(var("vals", "valeurs", "f64[]", "in", []), form), repeated(var("car", "carrés", "f64[]", "out", []))])


def compte(form=None):
    """Le nombre de drapeaux vrais : des booléens, que la liste variable du C reçoit promus en int."""
    loop = struct("n2", "for", 160, 20, 300, 160, tunnels=[("t1", "shift", 60)], frames=[([
        node("nx", "argnext", 40, 40), node("sel", "cmp.select", 140, 40), const("un", "i32", 1, 40, 100),
        const("zero", "i32", 0, 40, 140), node("ad", "num.add", 240, 40),
    ], [wire(10, ("nx", "out"), ("sel", "s")), wire(11, ("un", "out"), ("sel", "t")), wire(12, ("zero", "out"), ("sel", "f")),
        wire(13, ("n2", "t1"), ("ad", "x")), wire(14, ("sel", "out"), ("ad", "y")), wire(15, ("ad", "out"), ("n2", "t1"))])])
    return ([node("nc", "argcount", 20, 20), const("z", "i32", 0, 20, 80), loop, wr("w", "vrais", 520, 60)],
            [wire(1, ("nc", "out"), ("n2", "n")), wire(2, ("z", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("w", "in"))],
            [repeated(var("vals", "drapeaux", "bool[]", "in", []), form), var("vrais", "vrais", "i32", "out", 0)])


def appel_somme(form=None):
    """Somme de 1,5, d'un entier converti et d'une entrée non câblée ; et Lire, à trois sorties."""
    main = ([const("c1", "f64", 1.5, 20, 20), const("c2", "i32", 2, 20, 80),
             node("s", "subvi", 200, 20, vi="Somme", repeat=3), show("o1", 400, 20), show("o2", 400, 80),
             node("l", "subvi", 200, 220, vi="Lire", repeat=3), show("p1", 400, 220), show("p2", 400, 280), show("p3", 400, 340)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("c2", "out"), ("s", "vals2")),
             wire(3, ("s", "tot"), ("o1", "x")), wire(4, ("s", "nb"), ("o2", "x")),
             wire(5, ("l", "res"), ("p1", "x")), wire(6, ("l", "res2"), ("p2", "x")), wire(7, ("l", "res3"), ("p3", "x"))])
    return {"Main": main, "Somme": somme(form), "Lire": lire(form)}


def appel_carres(form=None):
    main = ([const("c1", "f64", 1.5, 20, 20), const("c2", "i32", 2, 20, 80),
             node("s", "subvi", 200, 20, vi="Carres", repeat=3), show("o1", 400, 20), show("o2", 400, 80), show("o3", 400, 140),
             const("b1", "bool", True, 20, 220), node("t", "subvi", 200, 220, vi="Compte", repeat=3), show("p1", 400, 220)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("c2", "out"), ("s", "vals2")),
             wire(3, ("s", "car"), ("o1", "x")), wire(4, ("s", "car2"), ("o2", "x")), wire(5, ("s", "car3"), ("o3", "x")),
             wire(6, ("b1", "out"), ("t", "vals")), wire(7, ("b1", "out"), ("t", "vals3")), wire(8, ("t", "vrais"), ("p1", "x"))])
    form_compte = form if form else None
    return {"Main": main, "Carres": carres(form), "Compte": compte(form_compte)}


def gen_file(d, name):
    with open(os.path.join(d, "build", "gen", name), encoding="utf-8") as f:
        return f.read()


def test_liste_variable_du_c(tmp_path):
    """La fonction reçoit le nombre, puis les valeurs ; le VI les lit avec va_arg, sans aller au-delà de leur
    nombre. Une sortie répétable seule reçoit les adresses de ses sorties, comme scanf."""
    code, out, d = run_project(tmp_path, appel_somme("c"))
    assert code == 0, out
    assert program_output(out) == ["3.5", "3", "10", "20", "30"]
    assert "void vi_Somme(double& total, int32_t& nombre, int32_t nombre_valeurs, ...);" in gen_file(d, "vi_Somme.h")
    source = gen_file(d, "vi_Somme.cpp")
    assert "#include <cstdarg>\n" in source
    assert ("    va_list valeurs;\n    va_start(valeurs, nombre_valeurs);\n"
            "    flrt::VaEnd fin_valeurs(valeurs);   // va_end à la sortie du VI, même sur une erreur\n") in source
    assert "const double suivant_nx = rang_valeurs++ < nombre_valeurs ? va_arg(valeurs, double) : 0.0;" in source
    assert "    nombre = nombre_valeurs;\n" in source
    assert "void vi_Lire(int32_t nombre_resultats, ...);" in gen_file(d, "vi_Lire.h")
    assert "if (rang_resultats++ < nombre_resultats) *va_arg(resultats, int32_t*) = mul_m;" in gen_file(d, "vi_Lire.cpp")
    cpp = generated(d)
    assert "    vi_Somme(Somme_s_total, Somme_s_nombre, 3, 1.5, static_cast<double>(2), 0.0);\n" in cpp
    assert ("    int32_t Lire_l_resultats_1{};\n    int32_t Lire_l_resultats_2{};\n    int32_t Lire_l_resultats_3{};\n"
            "    vi_Lire(3, &Lire_l_resultats_1, &Lire_l_resultats_2, &Lire_l_resultats_3);\n") in cpp
    strict(d)


def test_modele_variadique(tmp_path):
    """Le VI devient un modèle défini dans son en-tête : la liste se déplie une fois en tête, et son nombre
    est sizeof... ; seule, la sortie répétable reçoit une référence par sortie, remplie à la fin du VI."""
    code, out, d = run_project(tmp_path, appel_somme("template"))
    assert code == 0, out
    assert program_output(out) == ["3.5", "3", "10", "20", "30"]
    header = gen_file(d, "vi_Somme.h")
    assert "template <typename... T>\nvoid vi_Somme(double& total, int32_t& nombre, const T&... liste_valeurs)\n{\n" in header
    assert "    const std::vector<double> valeurs{static_cast<double>(liste_valeurs)...};\n" in header
    assert "#include \"fl_runtime.h\"\n" in header
    assert "    nombre = static_cast<int32_t>(sizeof...(liste_valeurs));\n" in header
    assert "void vi_Somme" not in gen_file(d, "vi_Somme.cpp")
    lire_h = gen_file(d, "vi_Lire.h")
    assert "template <typename... T>\nvoid vi_Lire(T&... liste_resultats)\n" in lire_h
    assert "    std::vector<int32_t> resultats;\n" in lire_h
    assert "    ((liste_resultats = flrt::at(resultats, rang++)), ...);\n" in lire_h
    cpp = generated(d)
    assert "    vi_Somme(Somme_s_total, Somme_s_nombre, 1.5, static_cast<double>(2), 0.0);\n" in cpp
    assert "    vi_Lire(Lire_l_resultats_1, Lire_l_resultats_2, Lire_l_resultats_3);\n" in cpp
    strict(d)


def test_paires_et_booleens(tmp_path):
    """Avec une entrée et une sortie répétables : sous la liste du C, les valeurs puis les adresses des
    sorties, qu'une copie de la liste atteint ; sous le modèle, le paquet des valeurs et le tableau des
    sorties. Des booléens sous la liste du C : promus en int."""
    for form, sub in (("c", "c"), ("template", "t")):
        code, out, d = run_project(tmp_path / sub, appel_carres(form))
        assert code == 0, out
        assert program_output(out) == ["2.25", "4", "0", "2"], form
        cpp = generated(d)
        if form == "c":
            source = gen_file(d, "vi_Carres.cpp")
            assert ("    va_list carres;\n    va_copy(carres, valeurs);   // puis l'adresse de chaque sortie « carrés », après les valeurs\n"
                    "    for (int32_t k = 0; k < nombre_valeurs; ++k) (void)va_arg(carres, double);\n") in source
            assert "if (rang_carres++ < nombre_valeurs) *va_arg(carres, double*) = mul_m;" in source
            assert "vi_Carres(3, 1.5, static_cast<double>(2), 0.0, &Carres_s_carres_1, &Carres_s_carres_2, &Carres_s_carres_3);" in cpp
            assert "const bool suivant_nx = rang_drapeaux++ < nombre_drapeaux && va_arg(drapeaux, int) != 0;" in gen_file(d, "vi_Compte.cpp")
            assert "vi_Compte(Compte_t_vrais, 3, true, false, true);" in cpp
        else:
            assert "void vi_Carres(std::vector<double>& carres, const T&... liste_valeurs)" in gen_file(d, "vi_Carres.h")
            assert "        flrt::put(carres, rang_carres++, mul_m);\n" in gen_file(d, "vi_Carres.h")
            assert "vi_Carres(Carres_s_carres, 1.5, static_cast<double>(2), 0.0);" in cpp
        strict(d)


def test_forme_tableau(tmp_path):
    """Sous la forme tableau aussi, les nœuds d'arguments parcourent l'entrée et remplissent la sortie :
    la taille du tableau, flrt::at et flrt::put, avec leur rang."""
    code, out, d = run_project(tmp_path, appel_carres())
    assert code == 0, out
    assert program_output(out) == ["2.25", "4", "0", "2"]
    source = gen_file(d, "vi_Carres.cpp")
    assert "void vi_Carres(const std::vector<double>& valeurs, std::vector<double>& carres)" in source
    assert "    const int32_t nombre_nc = static_cast<int32_t>(valeurs.size());\n" in source
    assert "const double suivant_nx = flrt::at(valeurs, rang_valeurs++);" in source
    assert "flrt::put(carres, rang_carres++, mul_m);" in source
    strict(d)


def test_ce_qui_est_refuse(tmp_path):
    """Le VI principal garde la forme tableau ; la liste du C ne transmet que des nombres et des booléens,
    et ne se lit pas comme un tableau ; les nœuds d'arguments demandent ce sur quoi ils agissent, et
    « Nombre d'arguments » ne connaît pas le nombre de sorties sous la forme tableau ; « Écrire l'argument
    suivant » demande une valeur."""
    chaines = ([rd("a", "vals", 20, 20), show("s", 160, 20)], [wire(1, ("a", "out"), ("s", "x"))],
               [repeated(var("vals", "mots", "string[]", "in", []), "c")])
    tableau = ([rd("a", "vals", 20, 20), node("z", "arr.size", 160, 20), show("s", 300, 20)],
               [wire(1, ("a", "out"), ("z", "a")), wire(2, ("z", "out"), ("s", "x"))],
               [repeated(var("vals", "valeurs", "f64[]", "in", []), "c")])
    sans = ([node("nx", "argnext", 20, 20), node("aw", "argwrite", 20, 80), show("s", 160, 20), const("k", "i32", 1, 0, 140)],
            [wire(1, ("nx", "out"), ("s", "x"))], [var("x", "x", "f64", "in", 0)])
    seule = ([node("nc", "argcount", 20, 20), show("s", 160, 20), node("aw", "argwrite", 20, 100)],
             [wire(1, ("nc", "out"), ("s", "x"))], [repeated(var("res", "résultats", "f64[]", "out", []))])
    main = ([node("a", "subvi", 200, 20, vi="Chaines"), node("b", "subvi", 200, 120, vi="Tableau"), node("c", "subvi", 200, 220, vi="Sans"),
             node("d", "subvi", 200, 320, vi="Seule"), rd("r", "vals", 20, 400), show("o", 160, 400)],
            [wire(1, ("r", "out"), ("o", "x"))], [repeated(var("vals", "valeurs", "f64[]", "in", []), "template")])
    code, out = check(tmp_path, {"Main": main, "Chaines": chaines, "Tableau": tableau, "Sans": sans, "Seule": seule})
    assert code == 1
    for message in (
        "Le VI principal reçoit ses valeurs de la ligne de commande, en un tableau : « valeurs » y garde la forme tableau.",
        "La liste variable du C ne transmet que des entiers, des flottants et des booléens : les valeurs de « mots » sont de type "
        "chaîne. Choisissez la forme tableau ou le modèle variadique.",
        "Sous la forme « liste variable du C », « valeurs » ne se lit pas comme un tableau : « Argument suivant » donne ses valeurs "
        "une à une, et « Nombre d'arguments » leur nombre.",
        "« Argument suivant » lit l'entrée répétable du VI : ce VI n'en a pas.",
        "« Écrire l'argument suivant » écrit la sortie répétable du VI : ce VI n'en a pas.",
        "« Nombre d'arguments » ne connaît pas le nombre de sorties de l'appel : sous la forme tableau, le VI rend un tableau sans le "
        "savoir. Choisissez la liste variable du C ou le modèle variadique pour « résultats ».",
        "L'entrée « valeur » de « Écrire l'argument suivant » n'est pas câblée : rien à écrire.",
    ):
        assert message in out, message


def test_format_15_et_interface():
    """Un VI qui a une forme variadique, ou un nœud d'arguments, s'écrit au format 15 ; sans, il redescend.
    L'interface dit la forme à l'éditeur, et l'aperçu du code marque le fichier qui porte le code du VI :
    son en-tête, pour un modèle variadique."""
    with Server() as srv:
        assert srv.post("/api/project/create", {"name": "Var"})[0] == 200
        nodes, wires, variables = somme("template")
        data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}
        assert srv.post("/api/vi/save", {"project": "Var", "vi": "Somme", "data": data})[0] == 200
        path = os.path.join(srv.workspace, "Var", "Somme.vi.json")
        saved = json.load(open(path, encoding="utf-8"))
        assert saved["format"] == 15
        assert [v for v in saved["variables"] if v["id"] == "vals"][0]["form"] == "template"
        _, res = srv.post("/api/check", {"project": "Var", "overrides": {}})
        assert res["vis"]["Somme"]["interface"]["form"] == "template"
        assert res["vis"]["Somme"]["pins"]["nx.out"] == "f64" and res["vis"]["Somme"]["pins"]["nc.out"] == "i32"
        _, res = srv.post("/api/codegen", {"project": "Var", "vi": "Somme", "overrides": {}})
        assert [f["name"] for f in res["files"] if f.get("code")] == ["vi_Somme.h"]
        # Sans forme, avec ses nœuds d'arguments : toujours le format 15 ; sans eux, il redescend.
        data["variables"][0].pop("form")
        assert srv.post("/api/vi/save", {"project": "Var", "vi": "Somme", "data": data})[0] == 200
        assert json.load(open(path, encoding="utf-8"))["format"] == 15
        data["diagram"] = {"nodes": [n for n in nodes if n["type"] not in ("argcount",)][:1], "wires": []}
        assert srv.post("/api/vi/save", {"project": "Var", "vi": "Somme", "data": data})[0] == 200
        assert json.load(open(path, encoding="utf-8"))["format"] < 15
        _, res = srv.post("/api/codegen", {"project": "Var", "vi": "Somme", "overrides": {}})
        assert [f["name"] for f in res["files"] if f.get("code")] in (["vi_Somme.cpp"], [])
