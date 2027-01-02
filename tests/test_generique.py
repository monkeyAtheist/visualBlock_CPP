"""Le VI générique (0.55) : une entrée, une sortie, une entrée et sortie de type générique (« num », « any », « num[] »,
« any[] ») fait du VI un modèle de fonction C++, template <typename T>. Chaque appel déduit T de ce qu'il câble, par la règle
des blocs de base ; le VI est vérifié pour chaque type employé, une faute dite sur l'appel et dans le VI. Un seul corps pour
tous les types quand le C++ est le même, une spécialisation par type sinon. Un nœud de code appelle un VI par son nom, un VI
générique avec son type entre chevrons. « Lieu de l'appel » et « Texte de l'argument », en arguments cachés. Le format 38.

    python3 -m pytest tests/test_generique.py
"""
import json
import os
import re
import shutil

from harness import Server
from test_arrays import strict
from test_core import cli, node
from test_structures import generated, struct
from test_web import lance, valeurs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoGenerique")


def lien(i, a, pa, b, pb):
    return {"id": f"w{i}", "from": [a, pa], "to": [b, pb]}


def lit(nid, var, x=0, y=0):
    return node(nid, "var", x, y, var=var, access="read")


def ecrit(nid, var, x=0, y=0):
    return node(nid, "var", x, y, var=var, access="write")


def variable(vid, nom, type_, portee, defaut=None, **autres):
    v = {"id": vid, "name": nom, "type": type_, "scope": portee}
    if defaut is not None:
        v["default"] = defaut
    v.update(autres)
    return v


def projet(tmp_path, vis, nom="P", types=None):
    """Écrit un projet : vis, {nom du VI: (variables, nœuds, fils)} ; « Main » en est le VI principal."""
    d = str(tmp_path / nom)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "name": nom, "type": "exe", "main": "Main"}, f)
    for vi, (variables, nodes, wires) in vis.items():
        with open(os.path.join(d, vi + ".vi.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 38, "description": "", "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}, f, ensure_ascii=False)
    if types:
        with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "types": types}, f, ensure_ascii=False)
    return d


def carre(entree="num"):
    """y = x × x, x de type « entree »."""
    return ([variable("x", "x", entree, "in"), variable("y", "y", "auto", "out")],
            [lit("r1", "x"), node("m", "num.mul", 100, 0), ecrit("w1", "y", 200, 0)],
            [lien(1, "r1", "out", "m", "x"), lien(2, "r1", "out", "m", "y"), lien(3, "m", "out", "w1", "in")])


def moitie():
    """y = x / 2 : en flottant, quel que soit T ; le C++ change d'un type à l'autre."""
    return ([variable("x", "x", "num", "in"), variable("y", "y", "auto", "out")],
            [lit("r1", "x"), node("k", "const.f64", 0, 50, value=2), node("d", "num.div", 100, 0), ecrit("w1", "y", 200, 0)],
            [lien(1, "r1", "out", "d", "x"), lien(2, "k", "out", "d", "y"), lien(3, "d", "out", "w1", "in")])


def appel(nid, vi, x=0, y=0, **props):
    return node(nid, "subvi", x, y, vi=vi, **props)


def erreurs(d):
    code, out = cli("check", d)
    return [l for l in out.splitlines() if l.startswith(("erreur", "avertissement"))], out


def analyse(d):
    """L'analyse du projet, telle que l'éditeur la reçoit."""
    projet_ = os.path.basename(d)
    with Server(workspace=os.path.dirname(d)) as srv:
        st, res = srv.post("/api/check", {"project": projet_})
        assert st == 200, res
        return res["analysis"] if "analysis" in res else res


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_generique(tmp_path):
    """DemoGenerique : « Borner » pour des flottants, des entiers et (depuis un nœud de code) des flottants simples, un seul
    modèle de fonction ; « Verifier », qui l'appelle, dit hors des limites ce qui a été câblé et d'où vient l'appel ;
    « Inverser l'ordre » retourne un tableau de chaînes. Le C++ se compile sans avertissement avec g++ et clang++."""
    d = str(tmp_path / "DemoGenerique")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "4 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert re.fullmatch(r"variable « tension » vaut 5\.4, hors de \[4\.75 ; 5\.25\] : VI « Main », bloc s3 \(vi_Main\.cpp, ligne \d+\)", lignes[0]), out
    assert re.fullmatch(r"variable « essais » vaut 12, hors de \[0 ; 10\] : VI « Main », bloc s5 \(vi_Main\.cpp, ligne \d+\)", lignes[1]), out
    assert valeurs(lignes) == {"tension bornée": "5.25", "essais bornés": "10", "tension conforme": "false", "courant conforme": "true",
                               "essais conformes": "false", "voies à l'envers": '["T_carte", "I_repos", "U_alim"]', "flottant simple borné": "1"}, out
    h = generated(d, "vi_Borner.h")
    assert "template <typename T>\nvoid vi_Borner(const T& x, const T& bas, const T& haut, T& x_borne, bool& hors_limites);" in h
    for t in ("double", "int32_t", "float"):
        assert f"extern template void vi_Borner<{t}>(const {t}&, const {t}&, const {t}&, {t}&, bool&);" in h
    c = generated(d, "vi_Borner.cpp")
    assert "// VI générique « Borner » : le même corps pour tous les types qu'il prend." in c
    assert "const T clamp_b1 = flrt::clamped<T>(x, bas, haut);" in c
    assert c.count("template void vi_Borner<") == 3
    v = generated(d, "vi_Verifier.cpp")
    assert "vi_Borner<T>(valeur, bas, haut, Borner_s1_x_borne, Borner_s1_hors_limites);" in v
    assert "flrt::argument_text(fl_text_valeur)" in v and "flrt::site_text(fl_site)" in v
    vh = generated(d, "vi_Verifier.h")
    assert "const flrt::CallSite& fl_site = flrt::call_site(), const char* fl_text_valeur = nullptr);" in vh and "#ifndef FLRT_CALL_SITE" in vh
    m = generated(d, "vi_Main.cpp")
    assert 'vi_Verifier<double>(tension, 4.75, 5.25, Verifier_s3_conforme, flrt::CallSite{"Main", "s3", __FILE__, __LINE__}, "variable « tension »");' in m
    assert "vi_Borner<int32_t>(essais, 0, 10, Borner_s2_x_borne, Borner_s2_hors_limites);" in m
    assert '#include "vi_Borner.h"' in m.split("namespace {")[0]   # le nœud de code l'appelle : son en-tête est inclus
    assert "template void vi_Inverser_l_ordre<std::string>(const std::vector<std::string>&, std::vector<std::string>&, int32_t&);" in generated(d, "vi_Inverser_l_ordre.cpp")
    strict(d)


# --- la déduction de T, les deux formes du C++ ---------------------------------------------------------------------

def test_un_modele_ou_des_specialisations(tmp_path):
    """« Carre » a le même C++ pour un flottant et un entier : un modèle, défini dans son .cpp, et deux instanciations.
    « Moitie » divise par un flottant : l'entier y est converti, le C++ change, d'où une spécialisation par type ; sa sortie,
    toujours un flottant, a ce type dans le modèle. Chaque appel nomme son type."""
    main = ([], [node("c1", "const.f64", 0, 0, value=1.5), appel("s1", "Carre"), node("p1", "console.print"),
                 node("c2", "const.i32", 0, 100, value=7), appel("s2", "Carre"), node("p2", "console.print"),
                 node("c3", "const.i32", 0, 200, value=7), appel("s3", "Moitie"), node("p3", "console.print"),
                 node("c4", "const.f64", 0, 300, value=5), appel("s4", "Moitie"), node("p4", "console.print")],
            [lien(1, "c1", "out", "s1", "x"), lien(2, "s1", "y", "p1", "x"), lien(3, "c2", "out", "s2", "x"), lien(4, "s2", "y", "p2", "x"),
             lien(5, "c3", "out", "s3", "x"), lien(6, "s3", "y", "p3", "x"), lien(7, "c4", "out", "s4", "x"), lien(8, "s4", "y", "p4", "x")])
    d = projet(tmp_path, {"Main": main, "Carre": carre(), "Moitie": moitie()})
    lignes, out = lance(d)
    assert lignes == ["2.25", "49", "3.5", "2.5"], out
    c = generated(d, "vi_Carre.cpp")
    assert "template <typename T>\nvoid vi_Carre(const T& x, T& y)\n{\n    // Multiplier [m]\n    const T mul_m = x * x;" in c
    assert "template void vi_Carre<double>(const double&, double&);\ntemplate void vi_Carre<int32_t>(const int32_t&, int32_t&);" in c
    h = generated(d, "vi_Moitie.h")
    assert "template <typename T>\nvoid vi_Moitie(const T& x, double& y);" in h
    assert "template <>\nvoid vi_Moitie<int32_t>(const int32_t& x, double& y);" in h
    c = generated(d, "vi_Moitie.cpp")
    assert "template <>\nvoid vi_Moitie<int32_t>(const int32_t& x, double& y)\n{\n    // Diviser [d]\n    const double div_d = static_cast<double>(x) / 2.0;" in c
    assert "template <>\nvoid vi_Moitie<double>(const double& x, double& y)\n{\n    // Diviser [d]\n    const double div_d = x / 2.0;" in c
    m = generated(d, "vi_Main.cpp")
    assert "vi_Carre<double>(1.5, Carre_s1_y);" in m and "vi_Carre<int32_t>(7, Carre_s2_y);" in m and "vi_Moitie<int32_t>(7, Moitie_s3_y);" in m
    strict(d)


def test_tableaux_clusters_et_entrees_repetables(tmp_path):
    """« any[] » : un tableau de T, ici de flottants et de chaînes ; « Echo » rend le cluster qu'il reçoit ; « Somme » a une
    entrée répétable générique (en tableau) et une entrée et sortie générique : les entiers câblés s'accordent avec le
    flottant de l'entrée et sortie, par la règle des blocs de base. « Quad » appelle « Carre » deux fois : vi_Carre<T>."""
    inverser = ([variable("a", "a", "any[]", "in"), variable("b", "b", "auto", "out"), variable("n", "n", "auto", "out")],
                [lit("r1", "a"), node("rv", "arr.reverse", 100, 0), ecrit("w1", "b", 200, 0), node("sz", "arr.size", 100, 60), ecrit("w2", "n", 200, 60)],
                [lien(1, "r1", "out", "rv", "a"), lien(2, "rv", "out", "w1", "in"), lien(3, "r1", "out", "sz", "a"), lien(4, "sz", "out", "w2", "in")])
    echo = ([variable("x", "x", "any", "in"), variable("y", "y", "any", "out")], [lit("r1", "x"), ecrit("w1", "y", 200, 0)], [lien(1, "r1", "out", "w1", "in")])
    somme = ([variable("v", "v", "num[]", "in", repeat=True), variable("acc", "acc", "num", "inout")],
             [lit("rv", "v"), node("sm", "arr.sum", 100, 0), lit("ra", "acc", 0, 60), node("ad", "num.add", 200, 0), ecrit("wa", "acc", 300, 0)],
             [lien(1, "rv", "out", "sm", "a"), lien(2, "sm", "out", "ad", "x"), lien(3, "ra", "out", "ad", "y"), lien(4, "ad", "out", "wa", "in")])
    quad = ([variable("x", "x", "num", "in"), variable("y", "y", "auto", "out")],
            [lit("r1", "x"), appel("s1", "Carre", 100), appel("s2", "Carre", 200), ecrit("w1", "y", 300, 0)],
            [lien(1, "r1", "out", "s1", "x"), lien(2, "s1", "y", "s2", "x"), lien(3, "s2", "y", "w1", "in")])
    main = ([variable("acc", "acc", "f64", "local", 100)],
            [node("c1", "const.f64_array", 0, 0, value=[1, 2, 3]), appel("s1", "Inverser"), node("p1", "console.print"), node("p1n", "console.print"),
             node("c2", "const.string", 0, 100, value="a"), node("c3", "const.string", 0, 140, value="b"), node("ba", "arr.build", 50, 100),
             appel("s2", "Inverser"), node("p2", "console.print"),
             node("b1", "bundle", 0, 200, type="Point", items=["f1", "f2"]), node("c4", "const.f64", 0, 200, value=1), node("c5", "const.f64", 0, 240, value=2),
             appel("s3", "Echo"), node("u1", "unbundle", 200, 200, type="Point", items=["f2"]), node("p3", "console.print"),
             node("c6", "const.i32", 0, 300, value=2), node("c7", "const.i32", 0, 340, value=5), lit("ra", "acc", 0, 380), appel("s4", "Somme", repeat=3),
             node("p4", "console.print"), node("c8", "const.i32", 0, 400, value=3), appel("s5", "Quad"), node("p5", "console.print")],
            [lien(1, "c1", "out", "s1", "a"), lien(2, "s1", "b", "p1", "x"), lien(3, "s1", "n", "p1n", "x"),
             lien(4, "c2", "out", "ba", "e"), lien(5, "c3", "out", "ba", "e2"), lien(6, "ba", "out", "s2", "a"), lien(7, "s2", "b", "p2", "x"),
             lien(8, "c4", "out", "b1", "f1"), lien(9, "c5", "out", "b1", "f2"), lien(10, "b1", "out", "s3", "x"), lien(11, "s3", "y", "u1", "o"),
             lien(12, "u1", "f2", "p3", "x"),
             lien(13, "c6", "out", "s4", "v"), lien(14, "c7", "out", "s4", "v2"), lien(15, "c6", "out", "s4", "v3"), lien(16, "ra", "out", "s4", "acc"),
             lien(17, "s4", "acc", "p4", "x"), lien(18, "c8", "out", "s5", "x"), lien(19, "s5", "y", "p5", "x")])
    point = [{"id": "t1", "name": "Point", "kind": "cluster", "fields": [{"id": "f1", "name": "x", "type": "f64"}, {"id": "f2", "name": "y", "type": "f64"}]}]
    d = projet(tmp_path, {"Main": main, "Inverser": inverser, "Echo": echo, "Somme": somme, "Quad": quad, "Carre": carre()}, types=point)
    lignes, out = lance(d)
    assert lignes == ["[3, 2, 1]", "3", "109", "81", '["b", "a"]', "2"], out
    h = generated(d, "vi_Inverser.h")
    assert "void vi_Inverser(const std::vector<T>& a, std::vector<T>& b, int32_t& n);" in h
    assert "extern template void vi_Inverser<std::string>(const std::vector<std::string>&, std::vector<std::string>&, int32_t&);" in h
    assert "extern template void vi_Echo<flt::Point>(const flt::Point&, flt::Point&);" in generated(d, "vi_Echo.h")
    assert '#include "fl_types.h"' in generated(d, "vi_Echo.h")
    assert "void vi_Somme(T& acc, const std::vector<T>& v);" in generated(d, "vi_Somme.h")
    m = generated(d, "vi_Main.cpp")
    assert "vi_Somme<double>(Somme_s4_acc, {static_cast<double>(2), static_cast<double>(5), static_cast<double>(2)});" in m
    assert "vi_Carre<T>(x, Carre_s1_y);" in generated(d, "vi_Quad.cpp")
    strict(d)


# --- ce que la vérification refuse --------------------------------------------------------------------------------

def test_fautes_sur_l_appel_et_dans_le_vi(tmp_path):
    """Une chaîne sur un nombre générique : refusée à l'appel. Sur une valeur générique que le VI multiplie : l'instance est
    fautive, ce que disent l'appel et le VI, avec le type et l'appel. Rien de câblé : T ne se déduit pas. Une sortie qui change
    de type sans suivre T ; une locale générique ; un VI générique sans entrée générique, ou VI principal, ou de forme
    variadique. Un appel dans un cadre désactivé n'est qu'un avertissement, et son instance n'existe pas."""
    sortie = ([variable("y", "y", "any", "out"), variable("l", "l", "any", "local")], [], [])
    moitie2 = moitie()
    moitie2[0][0]["type"] = "any"
    varia = ([variable("v", "v", "num[]", "in", repeat=True, form="template")], [], [])
    dis = struct("dz", "disable", 0, 600, 300, 150, frames=[([node("k1", "const.i32", 10, 10, value=5)], []),
                                                            ([node("k2", "const.string", 10, 10, value="zz"), appel("sx", "Carre2")],
                                                             [lien(90, "k2", "out", "sx", "x")])], state="on")
    main = ([], [node("c1", "const.string", 0, 0, value="abc"), appel("s1", "Carre"), appel("s2", "Carre2"), node("c3", "const.string", 0, 100, value="z"),
                 appel("s3", "Carre2"), node("c4", "const.i32", 0, 300, value=3), appel("s4", "Moitie"), node("c5", "const.c64", 0, 400, value=[1, 2]),
                 appel("s5", "Moitie"), appel("s6", "Sortie"), appel("s7", "Varia", repeat=1), dis],
            [lien(1, "c1", "out", "s1", "x"), lien(2, "c3", "out", "s2", "x"), lien(3, "c4", "out", "s4", "x"), lien(4, "c5", "out", "s5", "x")])
    d = projet(tmp_path, {"Main": main, "Carre": carre(), "Carre2": carre("any"), "Moitie": moitie2, "Sortie": sortie, "Varia": varia})
    lignes, out = erreurs(d)
    attendu = [
        "erreur [Sortie] : La variable locale « l » ne peut pas être générique : seules une entrée et une sortie du VI le sont. Choisissez son type, ou le type automatique.",
        "erreur [Sortie] : Le VI « Sortie » est générique (une entrée ou une sortie de type quelconque ou nombre) : il lui faut une entrée générique, d'où chaque appel déduit le type T ; une sortie générique seule ne le dit pas.",
        "erreur [Varia] : Le VI « Varia » est générique (une entrée ou une sortie de type quelconque ou nombre) : sa forme variadique (liste du C ou modèle variadique) ne va pas avec un modèle de fonction. Choisissez la forme tableau.",
        "erreur [Main / s1] : Types incompatibles sur l'entrée « x » du sous-VI « Carre » : attendu numérique, reçu chaîne.",
        "erreur [Main / s3] : Le VI générique « Carre2 » ne sait pas quel type T prendre : câblez l'une de ses entrées génériques (« x »).",
        "erreur [Main / s6] : Le sous-VI « Sortie » contient des erreurs.",
        "erreur [Main / s7] : Le sous-VI « Varia » contient des erreurs.",
        "erreur [Main / s2] : Le VI générique « Carre2 » ne s'applique pas ici, avec T = chaîne : types incompatibles sur l'entrée « x » de « Multiplier » : attendu numérique, reçu chaîne (bloc m du VI).",
        "avertissement [Main / sx] : Code désactivé : Le VI générique « Carre2 » ne s'applique pas ici, avec T = chaîne : types incompatibles sur l'entrée « x » de « Multiplier » : attendu numérique, reçu chaîne (bloc m du VI).",
        "erreur [Carre2 / m] : Types incompatibles sur l'entrée « x » de « Multiplier » : attendu numérique, reçu chaîne (avec T = chaîne, à l'appel de « Main », bloc s2 et de 1 autre).",
        "erreur [Carre2 / m] : Types incompatibles sur l'entrée « y » de « Multiplier » : attendu numérique, reçu chaîne (avec T = chaîne, à l'appel de « Main », bloc s2 et de 1 autre).",
        "erreur [Moitie / w1] : La sortie « y » change de type avec T sans le suivre (flottant (DBL) avec T = entier (I32), complexe (CDB) avec T = complexe (CDB)) : le modèle de fonction ne saurait pas l'écrire. Déclarez son type, ou employez le VI avec des types où elle suit T.",
    ]
    assert lignes == attendu, out
    # Le VI principal ne peut pas être générique.
    d = projet(tmp_path, {"Main": carre()}, nom="Q")
    lignes, out = erreurs(d)
    assert "erreur [Main] : Le VI « Main » est générique (une entrée ou une sortie de type quelconque ou nombre) : il ne peut pas être le VI principal, qu'aucun appel ne lui donne le type de ses entrées. Choisissez leur type." in lignes, out


def test_instance_d_un_cadre_desactive(tmp_path):
    """Un appel dans le cadre écarté d'une désactivation : son instance n'est ni générée ni comptée ; ses fautes ne bloquent rien.
    L'appel actif, lui, a la sienne."""
    dis = struct("dz", "disable", 0, 300, 300, 150, frames=[([node("k1", "const.f64", 10, 10, value=2), appel("s2", "Carre"), node("p2", "console.print")],
                                                             [lien(5, "k1", "out", "s2", "x"), lien(6, "s2", "y", "p2", "x")]),
                                                            ([node("k2", "const.i32", 10, 10, value=3), appel("s3", "Carre")], [lien(7, "k2", "out", "s3", "x")])],
                 state="on")
    main = ([], [dis], [])
    d = projet(tmp_path, {"Main": main, "Carre": carre()})
    lignes, out = lance(d)
    assert lignes == ["4"], out
    c = generated(d, "vi_Carre.cpp")
    assert "template void vi_Carre<double>(const double&, double&);" in c and "int32_t" not in c


# --- les appels depuis un nœud de code ------------------------------------------------------------------------------

def test_appel_depuis_un_noeud_de_code(tmp_path):
    """Un nœud de code appelle un VI par le nom de sa fonction : son en-tête est inclus, et le VI compilé. vi_Carre<float>(…)
    ajoute l'instance float ; vi_Carre(3, k) prend l'instance int32_t qu'un diagramme emploie. Un nom dans un commentaire ou
    une chaîne ne compte pas. Ce que la vérification refuse : des chevrons sur un VI qui n'est pas générique, un type que
    Filaire ne lit pas, un type que le VI ne prend pas, l'appel du VI par lui-même."""
    moyenne = ([variable("a", "a", "f64", "in"), variable("b", "b", "f64", "in"), variable("m", "m", "auto", "out")],
               [lit("ra", "a"), lit("rb", "b"), node("ad", "num.add", 100, 0), node("k", "const.f64", 100, 60, value=2), node("dv", "num.div", 200, 0), ecrit("wm", "m", 300, 0)],
               [lien(1, "ra", "out", "ad", "x"), lien(2, "rb", "out", "ad", "y"), lien(3, "ad", "out", "dv", "x"), lien(4, "k", "out", "dv", "y"), lien(5, "dv", "out", "wm", "in")])
    texte = ("float r = 0;\nvi_Carre<float>(a, r);\nint32_t k = 0;\nvi_Carre(3, k);\ndouble m = 0;\nvi_Moyenne(1.0, 4.0, m);\n"
             "/* vi_Carre<bool> */\nconst char* s = \"vi_Carre<std::string>\";\n(void)s;\nresultat = static_cast<double>(r) + k + m;")
    code = node("cd", "code", 100, 0, text=texte, inputs=[{"id": "p1", "name": "a", "type": "f32"}], outputs=[{"id": "p2", "name": "resultat", "type": "f64"}])
    main = ([], [node("c0", "const.f64", 0, 0, value=1.5), node("cv", "num.to_f32", 50, 0), code, node("p1", "console.print"),
                 node("c2", "const.i32", 0, 100, value=7), appel("s2", "Carre"), node("p2", "console.print")],
            [lien(1, "c0", "out", "cv", "x"), lien(2, "cv", "out", "cd", "p1"), lien(3, "cd", "p2", "p1", "x"), lien(4, "c2", "out", "s2", "x"), lien(5, "s2", "y", "p2", "x")])
    d = projet(tmp_path, {"Main": main, "Carre": carre(), "Moyenne": moyenne})
    lignes, out = lance(d)
    assert lignes == ["49", "13.75"], out
    m = generated(d, "vi_Main.cpp")
    assert '#include "vi_Carre.h"' in m and '#include "vi_Moyenne.h"' in m
    h = generated(d, "vi_Carre.h")
    assert "extern template void vi_Carre<float>(const float&, float&);" in h and "extern template void vi_Carre<int32_t>(const int32_t&, int32_t&);" in h
    assert "bool" not in h and "std::string" not in h
    # Ce qui ne va pas.
    carre_rec = carre()
    carre_rec[1].append(node("cd", "code", 0, 100, text="double z = 0;\nvi_Carre<double>(1.0, z);", inputs=[], outputs=[]))
    texte = ("double r = 0;\nvi_Moyenne<double>(1.0, 2.0, r);\nfloat q = 0;\nvi_Carre<foo>(1, q);\nvi_Carre<std::string>(\"a\", q);\n"
             "vi_Carre< std::vector< double > >({1.0}, q);\nvi_Carre<unsigned long long>(1, q);")
    main = ([], [node("cd", "code", 100, 0, text=texte, inputs=[], outputs=[])], [])
    d = projet(tmp_path, {"Main": main, "Carre": carre_rec, "Moyenne": moyenne}, nom="Q")
    lignes, out = erreurs(d)
    # « unsigned long long » est un uint64_t : son instance est analysée, et l'appel récursif de « Carre » la rend fautive. Les
    # fautes d'un VI générique viennent après les autres, une fois ses instances connues.
    assert lignes == [
        "erreur [Main / cd] : « vi_Moyenne<double> » : « Moyenne » n'est pas un VI générique. Appelez-le sans type entre chevrons.",
        "erreur [Main / cd] : « vi_Carre<foo> » : Filaire ne lit pas ce type. Écrivez-le comme le code généré : double, int32_t, std::string, std::vector<double>, flt::Mesure…",
        "erreur [Main / cd] : « vi_Carre<std::string> » : le VI générique « Carre » ne prend pas ce type : T est un nombre réel (une entrée ou une sortie « nombre »), et non chaîne.",
        "erreur [Main / cd] : « vi_Carre<std::vector< double >> » : le VI générique « Carre » ne prend pas ce type : T est un nombre réel (une entrée ou une sortie « nombre »), et non tableau de flottants (DBL).",
        "erreur [Main / cd] : Le VI générique « Carre » ne s'applique pas ici, avec T = entier (U64) : appel récursif : un VI ne peut pas s'appeler lui-même, directement ou non (« Carre », par « vi_Carre ») (bloc cd du VI).",
        "erreur [Carre / cd] : Appel récursif : un VI ne peut pas s'appeler lui-même, directement ou non (« Carre », par « vi_Carre »).",
    ], out


# --- les deux nœuds de l'appel --------------------------------------------------------------------------------------

def test_lieu_de_l_appel_et_texte_de_l_argument(tmp_path):
    """« Lieu de l'appel » : le VI et le bloc appelants, le fichier et la ligne du C++ de l'appel ; « Texte de l'argument » : ce
    qui est câblé sur l'entrée, une constante, une variable, la sortie d'un bloc ou d'un sous-VI, l'élément d'un tunnel indexé,
    ou rien. Le VI principal est appelé par main.cpp ; un nœud de code ne donne que son fichier et sa ligne."""
    temoin = ([variable("v", "valeur", "f64", "in", 0)],
              [node("t", "argtext", 0, 0, var="v"), node("l", "callsite", 0, 60), node("f", "format", 200, 0, format="%s ; %s ; %s ; %s ; %d"),
               node("p", "console.print", 400, 0)],
              [lien(1, "t", "out", "f", "v1"), lien(2, "l", "lieu", "f", "v2"), lien(3, "l", "vi", "f", "v3"), lien(4, "l", "bloc", "f", "v4"),
               lien(5, "l", "ligne", "f", "v5"), lien(6, "f", "out", "p", "x")])
    boucle = struct("f1", "for", 0, 500, 300, 150, tunnels=[("t1", "in", 30, "index")],
                    frames=[([appel("s6", "Temoin", 100, 20)], [lien(60, "f1", "t1", "s6", "v")])])
    code = node("cd", "code", 0, 700, text="vi_Temoin(4.5);", inputs=[], outputs=[])
    main = ([variable("tension", "tension", "f64", "local", 12)],
            [node("c1", "const.f64", 0, 0, value=2.5), appel("s1", "Temoin"), lit("r2", "tension", 0, 100), appel("s2", "Temoin"),
             node("c3", "const.f64", 0, 200, value=9), node("sq", "num.sqrt", 50, 200), appel("s3", "Temoin"),
             node("c4", "const.f64", 0, 300, value=3), appel("s4", "Moitie"), appel("s4b", "Temoin"), appel("s5", "Temoin"),
             node("ca", "const.f64_array", 0, 500, value=[7, 8]), boucle, code],
            [lien(1, "c1", "out", "s1", "v"), lien(2, "r2", "out", "s2", "v"), lien(3, "c3", "out", "sq", "x"), lien(4, "sq", "out", "s3", "v"),
             lien(5, "c4", "out", "s4", "x"), lien(6, "s4", "y", "s4b", "v"), lien(7, "ca", "out", "f1", "t1")])
    d = projet(tmp_path, {"Main": main, "Temoin": temoin, "Moitie": moitie()})
    lignes, out = lance(d)
    # Chaque appel : le texte de ce qu'il câble, puis son lieu (« VI « Main », bloc s1 (vi_Main.cpp, ligne 42) »), son VI, son bloc
    # et sa ligne, la même que dans le lieu.
    vus = {}
    for l in lignes:
        m = re.fullmatch(r"(.*) ; VI « Main », bloc (\w+) \(vi_Main\.cpp, ligne (\d+)\) ; Main ; (\w+) ; (\d+)", l)
        if m and m.group(2) == m.group(4) and m.group(3) == m.group(5):
            vus[m.group(2)] = m.group(1)
    assert vus == {"s1": "constante 2.5", "s2": "variable « tension »", "s3": "« Racine carrée »", "s4b": "sortie « y » du VI « Moitie »",
                   "s5": "entrée non câblée (valeur initiale 0)", "s6": "élément de constante [7, 8]"}, out
    # Depuis le nœud de code : ni texte, ni VI, ni bloc ; le fichier et la ligne de l'appel, que dit le compilateur.
    assert any(re.fullmatch(r"\(argument d'un appel écrit en C\+\+\) ; vi_Main\.cpp, ligne \d+ ;  ;  ; \d+", l) for l in lignes), out
    h = generated(d, "vi_Temoin.h")
    assert "void vi_Temoin(double valeur, const flrt::CallSite& fl_site = flrt::call_site(), const char* fl_text_valeur = nullptr);" in h
    # « valeur » ne sert qu'à son texte : le VI ne la lit pas.
    assert "void vi_Temoin([[maybe_unused]] double valeur, const flrt::CallSite& fl_site, const char* fl_text_valeur)" in generated(d, "vi_Temoin.cpp")
    strict(d)
    # Le VI principal : main.cpp l'appelle.
    main = ([variable("v", "v", "f64", "in", 1)], [node("l", "callsite", 0, 0), node("t", "argtext", 0, 40, var="v"), node("p", "console.print"), node("q", "console.print")],
            [lien(1, "l", "lieu", "p", "x"), lien(2, "t", "out", "q", "x")])
    d = projet(tmp_path, {"Main": main}, nom="Q")
    lignes, out = lance(d)
    assert re.fullmatch(r"main\.cpp, ligne \d+", lignes[0]) and lignes[1] == "ligne de commande (v)", out
    # Ce que la vérification refuse.
    varia = ([variable("v", "v", "f64[]", "in", repeat=True, form="template"), variable("w", "w", "f64[]", "in", repeat=False)],
             [node("l", "callsite", 0, 0), node("t", "argtext", 0, 50, var="w")], [])
    plain = ([variable("v", "v", "f64[]", "in", repeat=True), variable("o", "o", "f64", "out")],
             [node("t", "argtext", 0, 50, var="v"), node("t2", "argtext", 0, 100, var="o"), node("t3", "argtext", 0, 150)], [])
    main = ([], [appel("s1", "Varia", repeat=1), appel("s2", "Plain", repeat=1)], [])
    d = projet(tmp_path, {"Main": main, "Varia": varia, "Plain": plain}, nom="R")
    lignes, out = erreurs(d)
    assert lignes == [
        "erreur [Varia / l] : « Lieu de l'appel » ne va pas avec la forme variadique du VI (liste du C ou modèle variadique) : ses arguments cachés n'y trouvent pas de place. Choisissez la forme tableau.",
        "erreur [Varia / t] : « Texte de l'argument » ne va pas avec la forme variadique du VI (liste du C ou modèle variadique) : ses arguments cachés n'y trouvent pas de place. Choisissez la forme tableau.",
        "erreur [Plain / t] : « Texte de l'argument » ne lit pas l'entrée répétable « v » : l'appel lui donne plusieurs valeurs.",
        "erreur [Plain / t2] : « Texte de l'argument » désigne une entrée que le VI n'a pas, ou plus : choisissez-en une autre.",
        "erreur [Plain / t3] : « Texte de l'argument » ne désigne aucune entrée du VI : choisissez-la dans ses propriétés.",
        "erreur [Main / s1] : Le sous-VI « Varia » contient des erreurs.",
        "erreur [Main / s2] : Le sous-VI « Plain » contient des erreurs.",
    ], out


# --- le format, l'analyse ---------------------------------------------------------------------------------------------

def test_format_38_et_analyse(tmp_path):
    """Un VI générique, ou qui a l'un des deux nœuds de l'appel, s'écrit au format 38 ; un autre garde le sien. L'analyse
    envoyée à l'éditeur dit qu'un VI est générique, ses instances que le programme exécute, le T de chaque appel, et les
    arguments cachés de sa fonction."""
    main = ([variable("t", "t", "f64", "local", 1)], [lit("r", "t"), appel("s1", "Carre"), appel("s2", "Temoin")],
            [lien(1, "r", "out", "s1", "x"), lien(2, "r", "out", "s2", "v")])
    temoin = ([variable("v", "v", "f64", "in")], [node("l", "callsite"), node("t", "argtext", var="v")], [])
    d = projet(tmp_path, {"Main": main, "Carre": carre(), "Temoin": temoin})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Carre", "Temoin"):
            with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
                data = json.load(f)
            st, res = srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": data})
            assert st == 200, res
        st, res = srv.post("/api/check", {"project": "P"})
        assert st == 200, res
    formats = {vi: json.load(open(os.path.join(d, vi + ".vi.json"), encoding="utf-8"))["format"] for vi in ("Main", "Carre", "Temoin")}
    assert formats == {"Main": 4, "Carre": 38, "Temoin": 38}, formats
    a = res.get("analysis", res)
    c = a["vis"]["Carre"]
    assert c["generic"] is True and [(x["type"], x["cpp"], x["ok"], x["callers"]) for x in c["instances"]] == [("f64", "double", True, ["« Main », bloc s1"])]
    assert c["interface"]["inputs"][0]["type"] == "num" and c["interface"]["outputs"][0]["type"] == "any"   # y suit T
    assert a["vis"]["Main"]["genericCalls"] == {"s1": {"type": "f64", "cpp": "double"}}
    t = a["vis"]["Temoin"]
    assert t["interface"]["callSite"] is True and t["interface"]["inputs"][0]["texted"] is True and "generic" not in t


def test_generique_partage_entre_des_taches(tmp_path):
    """Un VI générique qui écrit une variable globale, appelé depuis deux tâches : la globale est partagée, et l'instance la lit
    et l'écrit sous son verrou, comme le VI lui-même."""
    globales = [{"id": "g1", "name": "total", "type": "f64", "default": 0}]
    ajoute = ([variable("x", "x", "num", "in")],
              [lit("r1", "x"), lit("rg", "g1", 0, 50), node("ad", "num.add", 100, 0), ecrit("wg", "g1", 200, 0)],
              [lien(1, "rg", "out", "ad", "x"), lien(2, "r1", "out", "ad", "y"), lien(3, "ad", "out", "wg", "in")])
    t1 = struct("ta", "task", 0, 0, 300, 120, frames=[([node("k1", "const.f64", 10, 10, value=1), appel("s1", "Ajoute", 100, 10)], [lien(10, "k1", "out", "s1", "x")])])
    t2 = struct("tb", "task", 0, 200, 300, 120, frames=[([node("k2", "const.f64", 10, 10, value=2), appel("s2", "Ajoute", 100, 10)], [lien(11, "k2", "out", "s2", "x")])])
    main = ([], [t1, t2], [])
    d = projet(tmp_path, {"Main": main, "Ajoute": ajoute})
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "variables": globales}, f)
    code, out = cli("run", d)
    assert code == 0, out
    c = generated(d, "vi_Ajoute.cpp")
    assert "flrt::shared_get(flg::total)" in c and "flrt::shared_set(flg::total, " in c, c
