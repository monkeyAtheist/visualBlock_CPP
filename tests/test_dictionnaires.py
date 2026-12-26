"""Les dictionnaires (0.56) : « dict<string,f64> », des clés (une chaîne ou un entier) vers des valeurs d'un même type, un
std::map en C++. La famille Dictionnaire, neuf blocs : leur clé K et leurs valeurs T se déduisent du dictionnaire câblé, sinon
de la clé et de la valeur reçues. Une constante dictionnaire qui s'écrit ; une variable, une globale, un champ, un VI générique,
un nœud de code qui en sont ; les blocs JSON qui les lisent et les écrivent comme des objets. Ce qui ne se fait pas : un
tableau, une file, un dictionnaire de dictionnaires ; une clé flottante. Le format 39 des VI, le format 6 des types.

    python3 -m pytest tests/test_dictionnaires.py
"""
import json
import os
import re
import shutil
import subprocess

from harness import Server
from test_arrays import strict
from test_core import cli, node
from test_structures import generated, struct
from test_web import lance, valeurs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoDictionnaire")


def lien(i, a, pa, b, pb):
    return {"id": f"w{i}", "from": [a, pa], "to": [b, pb]}


def lit(nid, var, x=0, y=0):
    return node(nid, "var", x, y, var=var, access="read")


def ecrit(nid, var, x=0, y=0):
    return node(nid, "var", x, y, var=var, access="write")


def variable(vid, nom, type_, portee="local", defaut=None, **autres):
    v = {"id": vid, "name": nom, "type": type_, "scope": portee}
    if defaut is not None:
        v["default"] = defaut
    v.update(autres)
    return v


def projet(tmp_path, vis, nom="P", types=None, globales=None):
    """Écrit un projet : vis, {nom du VI: (variables, nœuds, fils)} ; « Main » en est le VI principal."""
    d = str(tmp_path / nom)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "name": nom, "type": "exe", "main": "Main"}, f)
    for vi, (variables, nodes, wires) in vis.items():
        with open(os.path.join(d, vi + ".vi.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 39, "description": "", "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}, f, ensure_ascii=False)
    if types:
        with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 6, "types": types}, f, ensure_ascii=False)
    if globales:
        with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "variables": globales}, f, ensure_ascii=False)
    return d


def fautes(d):
    """Les lignes « erreur » de la vérification, sans leur préfixe de lieu."""
    code, out = cli("check", d)
    return [re.sub(r"^erreur(?: \[[^\]]*\])? : ", "", l) for l in out.splitlines() if l.startswith("erreur")], out


def cst(nid, valeur, type_=None):
    """Une constante : chaîne, entier, flottant, ou dictionnaire (un dict Python)."""
    if isinstance(valeur, dict):
        return node(nid, "const.dict", value=valeur, **({"type": type_} if type_ else {}))
    if isinstance(valeur, str):
        return node(nid, "const.string", value=valeur)
    if isinstance(valeur, bool):
        return node(nid, "const.bool", value=valeur)
    return node(nid, "const.i32" if isinstance(valeur, int) else "const.f64", value=valeur)


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_dictionnaire(tmp_path):
    """DemoDictionnaire : les mesures corrigées par le gain de leur voie (une voie sans gain garde 1), le message d'un code
    d'erreur (un code absent rend la valeur par défaut), les mots d'un texte comptés par un sous-VI, des réglages fusionnés,
    changés, réduits, puis écrits en JSON. Le projet définit FLRT_DICT ; le C++ se compile sans avertissement."""
    d = str(tmp_path / "DemoDictionnaire")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "2 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert v["mesures corrigées"] == "[4.98996, 5.01994, 3.33935, 12.1]" and v["voies étalonnées"] == "[true, true, true, false]", out
    assert (v["message −4"], v["message 7"]) == ("valeur refusée", "code inconnu"), out
    assert v["mots"] == '{"banc": 2, "courant": 1, "la": 1, "le": 3, "mesure": 2, "puis": 1, "tension": 1}', out
    assert (v["mots différents"], v["mots, dans l'ordre"]) == ("7", "banc, courant, la, le, mesure, puis, tension"), out
    assert (v["réglages"], v["décalage encore là"]) == ('{"gain": 2.5, "moyenne": 64}', "false"), out
    assert lignes[-3:] == ["en JSON = {", '  "banc": {"gain": 2.5, "moyenne": 64}', "}"], out
    c = generated(d, "vi_Compter_les_mots.cpp")
    assert c.startswith("// Généré par Filaire") and "#define FLRT_DICT" in c
    assert "flrt::dict_get(" in c and "flrt::dict_with(" in c
    m = generated(d, "vi_Main.cpp")
    assert 'const std::map<std::string, double> dict_k3{{"V1", 1.002}, {"V2", 0.998}, {"V3", 1.015}};' in m
    assert "flrt::dict_merged<std::string, double>(" in m and "flrt::dict_from(" in m
    h = generated(d, "vi_Compter_les_mots.h")
    assert "#include <map>" in h and "void vi_Compter_les_mots(const std::string& texte, std::map<std::string, int32_t>& compte);" in h
    assert "#define FLRT_DICT" in generated(d, "main.cpp")
    strict(d)


# --- les neuf blocs ------------------------------------------------------------------------------------------------

def test_les_neuf_blocs(tmp_path):
    """Construire, Constante, Chercher, Contient, Taille, Clés et valeurs, Insérer, Retirer, Fusionner : chacun rend ce qu'il
    dit, sans changer le dictionnaire qu'il reçoit. « Afficher » écrit un dictionnaire dans l'ordre de ses clés, les chaînes
    entre guillemets ; une clé entière comme un nombre."""
    nodes = [
        node("k1", "arr.build"), cst("ka", "U_alim"), cst("kb", "I_repos"),
        node("v1", "arr.build"), cst("va", 5.0), cst("vb", 0.18),
        node("b", "dict.build"), node("p1", "console.print"),
        node("g", "dict.get"), cst("gk", "U_alim"), node("p2", "console.print", repeat=2),
        node("g2", "dict.get"), cst("gk2", "T_carte"), cst("gd", -1.0), node("p3", "console.print", repeat=2),
        node("h", "dict.has"), cst("hk", "I_repos"), node("p4", "console.print"),
        node("s", "dict.size"), node("p5", "console.print"),
        node("sp", "dict.split"), node("p6", "console.print", repeat=2),
        node("i", "dict.set"), cst("ik", "T_carte"), cst("iv", 25), node("p7", "console.print", repeat=2),
        node("i2", "dict.set"), cst("ik2", "U_alim"), cst("iv2", 4.5), node("p8", "console.print", repeat=2),
        node("r", "dict.remove"), cst("rk", "I_repos"), node("p9", "console.print", repeat=3),
        node("r2", "dict.remove"), cst("rk2", "absente"), node("p10", "console.print", repeat=3),
        cst("c", {"A": 1, "U_alim": 2.5}), node("m", "dict.merge"), node("p11", "console.print"),
        node("n", "dict.set"), cst("nk", 3), cst("nv", "trois"), node("p12", "console.print"),
    ]
    wires = [
        lien(1, "ka", "out", "k1", "e"), lien(2, "kb", "out", "k1", "e2"), lien(3, "va", "out", "v1", "e"), lien(4, "vb", "out", "v1", "e2"),
        lien(5, "k1", "out", "b", "keys"), lien(6, "v1", "out", "b", "values"), lien(7, "b", "out", "p1", "x"),
        lien(8, "b", "out", "g", "dict"), lien(9, "gk", "out", "g", "key"), lien(10, "g", "value", "p2", "x"), lien(11, "g", "found", "p2", "x2"),
        lien(12, "b", "out", "g2", "dict"), lien(13, "gk2", "out", "g2", "key"), lien(14, "gd", "out", "g2", "fallback"),
        lien(15, "g2", "value", "p3", "x"), lien(16, "g2", "found", "p3", "x2"),
        lien(17, "b", "out", "h", "dict"), lien(18, "hk", "out", "h", "key"), lien(19, "h", "out", "p4", "x"),
        lien(20, "b", "out", "s", "dict"), lien(21, "s", "out", "p5", "x"),
        lien(22, "b", "out", "sp", "dict"), lien(23, "sp", "keys", "p6", "x"), lien(24, "sp", "values", "p6", "x2"),
        lien(25, "b", "out", "i", "dict"), lien(26, "ik", "out", "i", "key"), lien(27, "iv", "out", "i", "value"),
        lien(28, "i", "out", "p7", "x"), lien(29, "i", "replaced", "p7", "x2"),
        lien(30, "i", "out", "i2", "dict"), lien(31, "ik2", "out", "i2", "key"), lien(32, "iv2", "out", "i2", "value"),
        lien(33, "i2", "out", "p8", "x"), lien(34, "i2", "replaced", "p8", "x2"),
        lien(35, "i2", "out", "r", "dict"), lien(36, "rk", "out", "r", "key"),
        lien(37, "r", "out", "p9", "x"), lien(38, "r", "value", "p9", "x2"), lien(39, "r", "removed", "p9", "x3"),
        lien(40, "r", "out", "r2", "dict"), lien(41, "rk2", "out", "r2", "key"),
        lien(42, "r2", "out", "p10", "x"), lien(43, "r2", "value", "p10", "x2"), lien(44, "r2", "removed", "p10", "x3"),
        lien(45, "r2", "out", "m", "d"), lien(46, "c", "out", "m", "d2"), lien(47, "m", "out", "p11", "x"),
        lien(48, "nk", "out", "n", "key"), lien(49, "nv", "out", "n", "value"), lien(50, "n", "out", "p12", "x"),
    ]
    d = projet(tmp_path, {"Main": ([], nodes, wires)})
    lignes, out = lance(d)
    assert sorted(lignes) == sorted([
        '{"I_repos": 0.18, "U_alim": 5}',                                     # Construire
        "5 true",                                                              # Chercher
        "-1 false",                                                            # absente : la valeur par défaut
        "true",                                                                # Contient
        "2",                                                                   # Taille
        '["I_repos", "U_alim"] [0.18, 5]',                                     # Clés et valeurs, dans l'ordre des clés
        '{"I_repos": 0.18, "T_carte": 25, "U_alim": 5} false',                 # Insérer : ajoutée
        '{"I_repos": 0.18, "T_carte": 25, "U_alim": 4.5} true',                # Insérer : remplacée
        '{"T_carte": 25, "U_alim": 4.5} 0.18 true',                            # Retirer
        '{"T_carte": 25, "U_alim": 4.5} 0 false',                              # Retirer une clé absente : rien
        '{"A": 1, "T_carte": 25, "U_alim": 2.5}',                              # Fusionner : le dernier l'emporte
        '{3: "trois"}',                                                        # Insérer sans dictionnaire : il en crée un
    ]), out
    c = generated(d)
    assert "#define FLRT_DICT" in c
    # La clé et la valeur reçues se convertissent au type du dictionnaire : un entier, ici, en flottant.
    assert "set_i_out = flrt::dict_with(build_b, std::string(\"T_carte\"), static_cast<double>(25), set_i_replaced);" in c
    assert "flrt::dict_with(std::map<int32_t, std::string>{}, 3, std::string(\"trois\"), set_n_replaced);" in c
    assert "flrt::dict_merged<std::string, double>({remove_r2_out, dict_c})" in c
    strict(d)


def test_construire_des_tableaux_de_tailles_differentes(tmp_path):
    """Trois clés pour deux valeurs : « Construire un dictionnaire » lève l'erreur −5, que son message explique, avec le
    bloc qui l'a levée."""
    nodes = [node("k", "const.i32_array", value=[1, 2, 3]), node("v", "const.f64_array", value=[0.5, 1.5]), node("b", "dict.build"),
             node("p", "console.print")]
    wires = [lien(1, "k", "out", "b", "keys"), lien(2, "v", "out", "b", "values"), lien(3, "b", "out", "p", "x")]
    d = projet(tmp_path, {"Main": ([], nodes, wires)})
    code, out = cli("run", d)
    assert code != 0 and "Erreur -5 : construire un dictionnaire : 3 clés pour 2 valeurs (il en faut autant) (VI « Main », bloc b)" in out, out


# --- la clé K et les valeurs T --------------------------------------------------------------------------------------

def test_un_dictionnaire_cable_fixe_ses_types(tmp_path):
    """Le dictionnaire câblé fixe la clé et les valeurs : un entier I32 sur la clé d'un dictionnaire de clés I64 s'y
    convertit (un point), un entier sur ses valeurs flottantes aussi. Une chaîne sur une clé entière, un dictionnaire d'un
    autre type à fusionner ne s'y convertissent pas : erreur. Une clé flottante, un tableau sur une clé simple non plus."""
    nodes = [cst("c", {"-3": 1.5, "9000000000": 2.5}, "dict<i64,f64>"), node("g", "dict.get"), cst("k", 7), node("p", "console.print"),
             node("i", "dict.set"), cst("k2", -3), cst("v2", 4), node("p2", "console.print")]
    wires = [lien(1, "c", "out", "g", "dict"), lien(2, "k", "out", "g", "key"), lien(3, "g", "value", "p", "x"),
             lien(4, "c", "out", "i", "dict"), lien(5, "k2", "out", "i", "key"), lien(6, "v2", "out", "i", "value"), lien(7, "i", "out", "p2", "x")]
    d = projet(tmp_path, {"Main": ([], nodes, wires)})
    lignes, out = lance(d)
    assert lignes == ["0", "{-3: 4, 9000000000: 2.5}"], out
    c = generated(d)
    assert "flrt::dict_get(dict_c, static_cast<int64_t>(7), 0.0, get_g_found);" in c
    assert 'const std::map<int64_t, double> dict_c{{-3, 1.5}, {9000000000, 2.5}};' in c

    nodes = [cst("c", {"a": 1.0}), node("g", "dict.get"), cst("k", 3), node("p", "console.print"),
             cst("c2", {"a": "b"}, "dict<string,string>"), node("m", "dict.merge"), node("p2", "console.print"),
             node("i", "dict.set"), cst("kf", 1.5), cst("v", 1), node("p3", "console.print"),
             node("i2", "dict.set"), node("ka", "const.i32_array", value=[1, 2]), cst("v2", 1), node("p4", "console.print")]
    wires = [lien(1, "c", "out", "g", "dict"), lien(2, "k", "out", "g", "key"), lien(3, "g", "value", "p", "x"),
             lien(4, "c", "out", "m", "d"), lien(5, "c2", "out", "m", "d2"), lien(6, "m", "out", "p2", "x"),
             lien(7, "kf", "out", "i", "key"), lien(8, "v", "out", "i", "value"), lien(9, "i", "out", "p3", "x"),
             lien(10, "ka", "out", "i2", "key"), lien(11, "v2", "out", "i2", "value"), lien(12, "i2", "out", "p4", "x")]
    d = projet(tmp_path, {"Main": ([], nodes, wires)}, nom="Q")
    erreurs, out = fautes(d)
    assert sorted(erreurs) == sorted([
        "Types incompatibles sur l'entrée « clé » de « Chercher dans le dictionnaire » : attendu chaîne, reçu entier (I32).",
        "Types incompatibles sur l'entrée « dictionnaire 2 » de « Fusionner des dictionnaires » : attendu dictionnaire chaîne → flottant (DBL), "
        "reçu dictionnaire chaîne → chaîne.",
        "Types incompatibles sur l'entrée « clé » de « Insérer dans le dictionnaire » : attendu une chaîne ou un entier (la clé d'un dictionnaire), "
        "reçu flottant (DBL). Convertissez-la d'abord en entier (« Vers entier (I32) »), ou en chaîne.",
        "Types incompatibles sur l'entrée « clé » de « Insérer dans le dictionnaire » : attendu une chaîne ou un entier (la clé d'un dictionnaire), "
        "reçu tableau d'entiers (I32).",
    ]), out


def test_ce_qui_ne_se_fait_pas(tmp_path):
    """Ni tableau de dictionnaires, ni dictionnaire de dictionnaires, ni file de dictionnaires, ni tunnel qui en réunit un
    tableau ; pas de comparaison d'ordre entre dictionnaires. Chaque refus dit quoi faire : un cluster qui contient un dictionnaire, lui, va
    partout."""
    loop = struct("f", "for", 200, 0, 300, 150, tunnels=[("t1", "out", 40, "index")], frames=[([cst("ci", {"a": 1})], [lien(20, "ci", "out", "f", "t1")])])
    nodes = [cst("c", {"a": 1}), node("b", "arr.build"), node("p", "console.print"),
             node("i", "dict.set"), cst("k", "x"), node("p2", "console.print"),
             node("q", "sync.queue_obtain"),
             cst("n", 3), loop, node("p3", "console.print"),
             node("mx", "cmp.gt"), node("p4", "console.print")]
    wires = [lien(1, "c", "out", "b", "e"), lien(2, "c", "out", "b", "e2"), lien(3, "b", "out", "p", "x"),
             lien(4, "c", "out", "i", "value"), lien(5, "k", "out", "i", "key"), lien(6, "i", "out", "p2", "x"),
             lien(7, "c", "out", "q", "element"),
             lien(8, "n", "out", "f", "n"), lien(9, "f", "t1", "p3", "x"),
             lien(10, "c", "out", "mx", "x"), lien(11, "c", "out", "mx", "y"), lien(12, "mx", "out", "p4", "x")]
    d = projet(tmp_path, {"Main": ([], nodes, wires)})
    erreurs, out = fautes(d)
    assert "Un dictionnaire ne forme pas de tableau : « Construire un tableau » en ferait un tableau de dictionnaires. Un cluster qui contient un dictionnaire, lui, forme des tableaux." in erreurs, out
    assert "Les valeurs d'un dictionnaire ne sont pas des dictionnaires : placez-le dans un cluster." in erreurs, out
    assert "Une file d'attente ou un notificateur ne transporte pas de dictionnaire : placez-le dans un cluster." in erreurs, out
    assert "Un dictionnaire ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de la boucle For." in erreurs, out
    assert "« Supérieur ? » ne s'applique pas à des dictionnaires : ils n'ont pas d'ordre." in erreurs, out
    assert len(erreurs) == 5, out


def test_la_constante_dictionnaire(tmp_path):
    """Sa valeur, un objet JSON : une clé par entrée, une clé entière en chaîne de chiffres. Une clé qui n'est pas du type, une
    clé entière écrite deux fois (« 1 » et « 01 »), une valeur qui ne convient pas, un type de valeurs qui ne s'écrit pas : la
    vérification le dit. Une clé de 64 bits garde tous ses chiffres."""
    cas = [
        ("dict<i32,string>", {"1": "a", "x": "b"}, "Cette constante a une clé qui n'est pas un entier (I32) : « x »."),
        ("dict<u8,f64>", {"1": 1, "300": 2}, "Cette constante a une clé qui n'est pas un entier (U8) : « 300 »."),
        ("dict<i32,f64>", {"1": 1, "01": 2}, "Cette constante a deux fois la clé 1."),
        ("dict<string,f64>", {"a": "b"}, 'Cette constante donne à la clé « a » la valeur "b", qui n\'est pas celle d\'un flottant (DBL).'),
        ("dict<string,bool>", {"a": 1}, "Cette constante donne à la clé « a » la valeur 1, qui n'est pas celle d'un booléen."),
        ("dict<string,c64>", {}, "« Constante dictionnaire » ne peut pas être de type « dict<string,c64> » : sa clé est une chaîne ou un entier, "
                                 "ses valeurs des nombres, des booléens ou des chaînes."),
        (None, [1, 2], "Cette constante n'est pas un dictionnaire ([1, 2])."),
    ]
    for k, (type_, valeur, attendu) in enumerate(cas):
        n = node("c", "const.dict", value=valeur, **({"type": type_} if type_ else {}))
        d = projet(tmp_path, {"Main": ([], [n, node("p", "console.print")], [lien(1, "c", "out", "p", "x")])}, nom=f"C{k}")
        erreurs, out = fautes(d)
        assert erreurs == [attendu], out
    n = node("c", "const.dict", type="dict<u64,string>", value={"18446744073709551615": "max", "0": "zéro"})
    d = projet(tmp_path, {"Main": ([], [n, node("p", "console.print")], [lien(1, "c", "out", "p", "x")])}, nom="Grand")
    lignes, out = lance(d)
    assert lignes == ['{0: "zéro", 18446744073709551615: "max"}'], out
    assert 'const std::map<uint64_t, std::string> dict_c{{18446744073709551615u, "max"}, {0, "zéro"}};' in generated(d)


# --- partout où va une valeur ---------------------------------------------------------------------------------------

def test_variables_globales_champs_et_formats(tmp_path):
    """Une variable locale, une entrée du VI principal, une globale, une constante globale, le champ d'un cluster et
    l'attribut d'une classe peuvent être des dictionnaires, avec leurs entrées pour valeur initiale ; un dictionnaire de
    clusters part vide. Le VI s'enregistre au format 39, types.json au format 6 ; leurs valeurs initiales sont vérifiées."""
    types = [{"id": "t1", "kind": "cluster", "name": "Banc", "fields": [{"id": "f1", "name": "nom", "type": "string", "default": "B1"},
                                                                         {"id": "f2", "name": "gains", "type": "dict<string,f64>", "default": {"V1": 2.5}}]},
             {"id": "t2", "kind": "class", "name": "Journal", "fields": [{"id": "a1", "name": "codes", "type": "dict<i32,string>", "access": "public",
                                                                           "default": {"7": "sept"}}]}]
    globales = [{"id": "g", "name": "codes", "type": "dict<i32,string>", "default": {"1": "un", "2": "deux"}, "const": True},
                {"id": "k", "name": "réglages", "type": "dict<string,f64>", "default": {"gain": 2}}]
    variables = [variable("v", "v", "dict<i64,string>", "local", {"-3": "moins trois"}), variable("b", "banc", "Banc"),
                 variable("bancs", "bancs", "dict<string,Banc>"), variable("e", "entrée", "dict<string,bool>", "in", {"oui": True}),
                 variable("s", "sortie", "dict<string,bool>", "out")]
    nodes = [lit("rg", "g"), lit("rk", "k"), lit("rv", "v"), lit("rb", "b"), lit("rbs", "bancs"), lit("re", "e"), ecrit("ws", "s"),
             node("p", "console.print", repeat=5), node("nw", "new", type="Journal"), node("op", "objprop", type="Journal", items=["a1"]),
             node("p2", "console.print")]
    wires = [lien(1, "rg", "out", "p", "x"), lien(2, "rk", "out", "p", "x2"), lien(3, "rv", "out", "p", "x3"), lien(4, "rb", "out", "p", "x4"),
             lien(5, "rbs", "out", "p", "x5"), lien(6, "re", "out", "ws", "in"), lien(7, "nw", "out", "op", "o"), lien(8, "op", "a1", "p2", "x")]
    d = projet(tmp_path, {"Main": (variables, nodes, wires)}, types=types, globales=globales)
    lignes, out = lance(d)
    assert sorted(lignes[:2]) == ['{1: "un", 2: "deux"} {"gain": 2} {-3: "moins trois"} {nom: "B1", gains: {"V1": 2.5}} {}', '{7: "sept"}'], out
    assert lignes[2:] == ['sortie = {"oui": true}'], out
    g = generated(d, "fl_globals.h")
    assert "#include <map>" in g and 'inline const std::map<int32_t, std::string> codes{{1, "un"}, {2, "deux"}};' in g
    t = generated(d, "fl_types.h")
    assert "#include <map>" in t and 'std::map<std::string, double> gains{{"V1", 2.5}};' in t
    assert "void vi_Main(const std::map<std::string, bool>& entree, std::map<std::string, bool>& sortie);" in generated(d, "vi_Main.h")
    strict(d)

    # Enregistrés par l'outil : le VI au format 39 ; types.json au format 6, la 0.55 ne lirait pas le champ.
    with Server(workspace=str(tmp_path)) as srv:
        st, vi = srv.get("/api/vi?project=P&vi=Main")
        st, res = srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})
        assert st == 200, res
        st, res = srv.post("/api/project/types", {"project": "P", "types": types})
        assert st == 200, res
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 39
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 6

    # Les valeurs initiales qui ne conviennent pas.
    variables = [variable("v", "v", "dict<string,i32>", "local", {"a": 1.5}), variable("w", "w", "dict<string,c64>", "local", {"a": 1}),
                 variable("o", "o", "dict<string,Machin>")]
    types = [{"id": "t1", "kind": "class", "name": "Machin", "fields": []},
             {"id": "t2", "kind": "cluster", "name": "Mesure", "fields": [{"id": "f1", "name": "x", "type": "dict<u8,string>", "default": {"256": "a"}}]}]
    globales = [{"id": "g", "name": "g", "type": "dict<string,f64>", "default": 3}]
    d = projet(tmp_path, {"Main": (variables, [], [])}, nom="Q", types=types, globales=globales)
    erreurs, out = fautes(d)
    assert sorted(erreurs) == sorted([
        "La valeur initiale de la variable « v » donne à la clé « a » la valeur 1.5, qui n'est pas celle d'un entier (I32).",
        "La valeur initiale de la variable « w » n'a pas d'entrées à écrire : un dictionnaire chaîne → complexe (CDB) part vide.",
        "La variable « o » n'a pas de type valide : les valeurs d'un dictionnaire sont des valeurs (nombres, chaînes, clusters…), pas des objets.",
        "La valeur initiale du champ « x » du type « Mesure » a une clé qui n'est pas un entier (U8) : « 256 ».",
        "La valeur initiale de la variable globale « g » n'est pas un dictionnaire (3).",
    ]), out


def test_json(tmp_path):
    """Un dictionnaire de clés chaînes s'écrit en JSON comme un objet, et se relit : ses valeurs, des nombres, des booléens, des
    chaînes ou leurs tableaux. Un objet dont un membre n'est pas du type lève l'erreur −4. Des clés entières, des valeurs
    qui sont des clusters : la vérification dit pourquoi ; un fichier INI, qui n'a que des valeurs simples, n'en prend pas."""
    nodes = [cst("c", {"U_alim": 5, "I_repos": 0.18}), cst("at", "mesures"), node("w", "json.text_write"), node("p", "console.print"),
             node("r", "json.text_read"), cst("vide", {}), node("p2", "console.print", repeat=2),
             cst("t", '{"a": [1, 2], "b": []}'), cst("at2", ""), node("v", "var", var="tab", access="read"), node("r2", "json.text_read"),
             node("p3", "console.print")]
    wires = [lien(1, "c", "out", "w", "value"), lien(2, "at", "out", "w", "at"), lien(3, "w", "out", "p", "x"),
             lien(4, "w", "out", "r", "text"), lien(5, "at", "out", "r", "at"), lien(6, "vide", "out", "r", "fallback"),
             lien(7, "r", "out", "p2", "x"), lien(8, "r", "found", "p2", "x2"),
             lien(9, "t", "out", "r2", "text"), lien(10, "at2", "out", "r2", "at"), lien(11, "v", "out", "r2", "fallback"), lien(12, "r2", "out", "p3", "x")]
    d = projet(tmp_path, {"Main": ([variable("tab", "tab", "dict<string,i32[]>")], nodes, wires)})
    lignes, out = lance(d)
    texte = lignes.index("{")
    assert lignes[texte:texte + 3] == ["{", '  "mesures": {"I_repos": 0.18, "U_alim": 5}', "}"], out
    assert sorted(lignes[:texte] + lignes[texte + 3:]) == ['{"I_repos": 0.18, "U_alim": 5} true', '{"a": [1, 2], "b": []}'], out

    nodes = [cst("t", '{"a": 1, "b": "deux"}'), cst("at", ""), cst("vide", {}), node("r", "json.text_read"), node("p", "console.print")]
    wires = [lien(1, "t", "out", "r", "text"), lien(2, "at", "out", "r", "at"), lien(3, "vide", "out", "r", "fallback"), lien(4, "r", "out", "p", "x")]
    d = projet(tmp_path, {"Main": ([], nodes, wires)}, nom="Faux")
    code, out = cli("run", d)
    assert code != 0 and "Erreur -4 : le document du texte JSON vaut « {\"a\": 1, \"b\": \"deux\"} », qui n'est pas un objet de nombres" in out, out

    nodes = [cst("c", {"1": 5}, "dict<i32,f64>"), cst("at", "x"), node("w", "json.text_write"),
             node("rb", "var", var="b", access="read"), node("w2", "json.text_write"),
             cst("c3", {"a": 1}), node("iw", "ini.write")]
    wires = [lien(1, "c", "out", "w", "value"), lien(2, "at", "out", "w", "at"), lien(3, "rb", "out", "w2", "value"), lien(4, "at", "out", "w2", "at"),
             lien(5, "c3", "out", "iw", "value"), lien(6, "at", "out", "iw", "p"), lien(7, "at", "out", "iw", "section"), lien(8, "at", "out", "iw", "key")]
    types = [{"id": "t1", "kind": "cluster", "name": "Mesure", "fields": [{"id": "f1", "name": "x", "type": "f64"}]}]
    d = projet(tmp_path, {"Main": ([variable("b", "b", "dict<string,Mesure>")], nodes, wires)}, nom="Q", types=types)
    erreurs, out = fautes(d)
    assert sorted(erreurs) == sorted([
        "Un dictionnaire s'écrit en JSON comme un objet, dont les noms sont des chaînes : ses clés doivent être des chaînes, non des entiers (I32).",
        "Un dictionnaire s'écrit en JSON comme un objet, dont les valeurs sont des chaînes, des flottants, des entiers ou des booléens, ou leurs "
        "tableaux d'une ou deux dimensions : pas des valeurs de type cluster « Mesure ».",
        "Types incompatibles sur l'entrée « valeur » de « Écrire une clé INI » : attendu une chaîne, un flottant, un entier ou un booléen, "
        "reçu dictionnaire chaîne → flottant (DBL).",
    ]), out


def test_vi_generique_noeud_de_code_et_egalite(tmp_path):
    """Un VI générique prend un dictionnaire pour T ; un nœud de code a des broches de dictionnaire (des std::map, par
    référence constante en entrée) ; « Égal ? » compare deux dictionnaires, quel que soit l'ordre où leurs entrées ont été
    écrites ; « Sélectionner » en choisit un."""
    montrer = ([variable("x", "x", "any", "in"), variable("s", "s", "auto", "out")],
               [lit("r1", "x"), node("t", "str.from_any"), ecrit("w1", "s")], [lien(1, "r1", "out", "t", "x"), lien(2, "t", "out", "w1", "in")])
    code = {"id": "cn", "type": "code", "x": 0, "y": 0, "w": 280, "h": 140,
            "props": {"text": "n = static_cast<int32_t>(d.size()) + (d.count(\"U_alim\") ? 100 : 0);",
                      "inputs": [{"id": "d", "name": "d", "type": "dict<string,f64>"}], "outputs": [{"id": "n", "name": "n", "type": "i32"}]}}
    nodes = [cst("c", {"U_alim": 5, "I_repos": 0.18}), cst("c2", {"I_repos": 0.18, "U_alim": 5}), node("s", "subvi", vi="Montrer"),
             node("p", "console.print"), code, node("p2", "console.print"), node("eq", "cmp.eq"), node("p3", "console.print"),
             cst("b", False), node("sel", "cmp.select"), node("p4", "console.print")]
    wires = [lien(1, "c", "out", "s", "x"), lien(2, "s", "s", "p", "x"), lien(3, "c", "out", "cn", "d"), lien(4, "cn", "n", "p2", "x"),
             lien(5, "c", "out", "eq", "x"), lien(6, "c2", "out", "eq", "y"), lien(7, "eq", "out", "p3", "x"),
             lien(8, "c", "out", "sel", "t"), lien(9, "b", "out", "sel", "s"), lien(10, "c2", "out", "sel", "f"), lien(11, "sel", "out", "p4", "x")]
    d = projet(tmp_path, {"Main": ([], nodes, wires), "Montrer": montrer})
    lignes, out = lance(d)
    assert sorted(lignes) == sorted(["102", '{"I_repos": 0.18, "U_alim": 5}', '{"I_repos": 0.18, "U_alim": 5}', "true"]), out
    h = generated(d, "vi_Montrer.h")
    assert "extern template void vi_Montrer<std::map<std::string, double>>(const std::map<std::string, double>&, std::string&);" in h
    assert "#include <map>" in h
    assert "const std::map<std::string, double>& d" in generated(d)
    strict(d)


def test_des_valeurs_de_tous_les_types(tmp_path):
    """Les valeurs d'un dictionnaire peuvent être des complexes, des matrices, des images, des sons, des énumérations, des
    clusters, des tableaux : le programme inclut ce qu'il faut, même quand seul le dictionnaire les emploie, dans une
    variable comme dans le champ d'un cluster ; « Afficher » les écrit."""
    types = [{"id": "t1", "kind": "cluster", "name": "Mesure", "fields": [{"id": "f1", "name": "x", "type": "f64", "default": 1.5},
                                                                           {"id": "f2", "name": "parts", "type": "dict<string,c64>"}]},
             {"id": "t2", "kind": "enum", "name": "Couleur", "values": [{"id": "e1", "name": "rouge", "value": 0}, {"id": "e2", "name": "vert", "value": 1}]}]
    sortes = [("c", "dict<string,c64>"), ("m", "dict<i32,mat>"), ("i", "dict<string,image>"), ("s", "dict<string,sound>"),
              ("e", "dict<u16,Couleur>"), ("k", "dict<string,Mesure>"), ("t", "dict<string,string[][]>")]
    variables = [variable(v, v, t) for v, t in sortes]
    nodes = [lit("r" + v, v) for v, _ in sortes] + [node("p", "console.print", repeat=len(sortes))]
    wires = [lien(k + 1, "r" + v, "out", "p", "x" if k == 0 else f"x{k + 1}") for k, (v, _) in enumerate(sortes)]
    nodes += [lit("rk2", "k"), node("i1", "dict.set"), cst("ik", "a"), node("ia", "bundle", type="Mesure", items=["f1"]), cst("ix", 2.5),
              node("g", "dict.get"), node("p2", "console.print", repeat=2)]
    wires += [lien(20, "rk2", "out", "i1", "dict"), lien(21, "ik", "out", "i1", "key"), lien(22, "ix", "out", "ia", "f1"), lien(23, "ia", "out", "i1", "value"),
              lien(24, "i1", "out", "g", "dict"), lien(25, "ik", "out", "g", "key"), lien(26, "g", "value", "p2", "x"), lien(27, "i1", "out", "p2", "x2")]
    d = projet(tmp_path, {"Main": (variables, nodes, wires)}, types=types)
    lignes, out = lance(d)
    assert sorted(lignes) == sorted(["{} {} {} {} {} {} {}", '{x: 2.5, parts: {}} {"a": {x: 2.5, parts: {}}}']), out
    c = generated(d)
    for inclus in ("#define FLRT_COMPLEX", "#define FLRT_DICT", '#include "fl_algebra.h"', '#include "fl_image.h"', '#include "fl_sound.h"'):
        assert inclus in c, inclus
    t = generated(d, "fl_types.h")
    assert "std::map<std::string, flrt::Complex> parts;" in t and "#ifndef FLRT_DICT" not in t, t
    strict(d)
