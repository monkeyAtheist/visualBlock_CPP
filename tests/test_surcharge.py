"""La surcharge (0.45) : plusieurs VI de même nom de fonction (clé « overload » de leur fichier), aux entrées différentes ;
les méthodes surchargées d'une classe, et celle qu'une classe dérivée ajoute à celles de sa base (« using ») ; plusieurs
constructeurs, que choisit « Instancier » ou « Méthode parente » (props.ctor). Le C++ généré est un vrai C++ surchargé, qui
se compile sans avertissement avec g++ et clang++ ; un appel donne des arguments du type exact de la surcharge qu'il
exécute. Ce que la vérification refuse ; l'API (« Ajouter une surcharge », renommer, dupliquer, redéfinir) ; le format 31.

    python3 -m pytest tests/test_surcharge.py
"""
import json
import os
import shutil

import pytest

from harness import Server
from test_arrays import strict
from test_classes import cet_objet
from test_core import cli, make_project, node
from test_nombres import constante, ecrite, entree
from test_structures import generated
from test_web import Plan, lance, valeurs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoSurcharge")


def copie_exemple(tmp_path):
    d = str(tmp_path / "DemoSurcharge")
    shutil.copytree(EXEMPLE, d)
    return d


def lit(d, rel):
    with open(os.path.join(d, rel), encoding="utf-8") as f:
        return json.load(f)


def ecrit(d, rel, data):
    os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
    with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def vi(d, rel, contenu, **reglages):
    """Écrit le VI rel (un membre : « classes/<Classe>/<nom> »), avec ses réglages tels qu'ils s'écrivent : overload, role…"""
    nodes, wires, variables = contenu
    ecrit(d, rel + ".vi.json", {"format": 31, "description": "", **reglages, "variables": variables, "diagram": {"nodes": nodes, "wires": wires}})


def types(d, liste):
    ecrit(d, "types.json", {"format": 2, "types": liste})


def erreurs(d):
    code, out = cli("check", d)
    return code, out


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_surcharge(tmp_path):
    """DemoSurcharge : trois « Moyenne », d'un tableau de réels, de deux nombres, d'un tableau d'entiers ; un journal qui
    écrit un message, un nombre, un code ; un journal de mesures, qui redéfinit l'écriture d'un message et ajoute celle
    d'une série, en gardant celles de sa base ; deux constructeurs. Chaque appel exécute la surcharge qu'il choisit."""
    d = copie_exemple(tmp_path)
    code, out = cli("check", d)
    assert code == 0 and "11 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes[:5] == ["V1 démarrage", "V1 2.5", "V1 code 42", "banc [mesures] série 0.5 ; 1 ; 1.5", "banc [mesures] 3.25"], out
    assert valeurs(lignes) == {"lignes V1": "3", "moyenne": "2.5", "moyenne de deux": "5.5", "moyenne entière": "2.33333333333333",
                               "lignes banc": "2"}, out
    # Un vrai C++ surchargé : un nom de fonction, une déclaration par surcharge, chacune dans ses fichiers.
    assert "void vi_Moyenne(const std::vector<double>& valeurs, double& moyenne);" in generated(d, "vi_Moyenne.h")
    assert "void vi_Moyenne(double a, double b, double& moyenne);" in generated(d, "vi_Moyenne_2.h")
    assert "void vi_Moyenne(const std::vector<int32_t>& valeurs, double& moyenne);" in generated(d, "vi_Moyenne_3.h")
    assert "// VI « Moyenne (2) », une surcharge de « Moyenne »" in generated(d, "vi_Moyenne_2.h")
    main = generated(d, "vi_Main.cpp")
    assert "vi_Moyenne(4.0, 7.0, Moyenne_2_s2_moyenne);" in main and '#include "vi_Moyenne_3.h"' in main
    assert "->ecrire(42);" in main and '->ecrire(std::string("démarrage"));' in main
    t = generated(d, "fl_types.h")
    assert "    void fl_construire();   // « Constructeur »" in t and "    void fl_construire(const std::string& nom);   // « Constructeur (2) »" in t
    assert "    virtual void ecrire(const std::string& message);" in t and "    void ecrire(double valeur);   // « écrire (2) »" in t
    assert "    void ecrire(int32_t code);   // « écrire (3) »" in t
    assert ("class JournalMesures : public Journal {\npublic:\n    static constexpr const char* fl_name = \"JournalMesures\";\n"
            "    using Journal::ecrire;   // les surcharges de « écrire » héritées de « Journal »\n"
            "    void ecrire(const std::string& message) override;") in t, t
    assert "neuf_n1.fl_construire(std::string(\"V1\"));" in main and "neuf_n2.fl_construire();" in main
    strict(d)


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """Les VI de l'exemple portent le format que l'outil écrirait : enregistré tel quel, aucun ne change de numéro."""
    d = copie_exemple(tmp_path)
    fichiers = []
    for racine, _, noms in os.walk(d):
        fichiers += [os.path.relpath(os.path.join(racine, n), d) for n in noms if n.endswith(".vi.json")]
    assert len(fichiers) == 11
    with Server(workspace=str(tmp_path)) as srv:
        for rel in fichiers:
            avant = lit(d, rel)
            parts = rel[:-len(".vi.json")].split(os.sep)
            cle = f"{parts[1]}:{parts[2]}" if parts[0] == "classes" else parts[0]
            st, res = srv.post("/api/vi/save", {"project": "DemoSurcharge", "vi": cle, "data": avant})
            assert st == 200, res
            assert lit(d, rel)["format"] == avant["format"], rel
            assert lit(d, rel).get("overload") == avant.get("overload"), rel


# --- des VI surchargés ---------------------------------------------------------------------------------------------

def traiter(typ, bloc, k):
    """« Traiter » : r ← x (bloc) k, du type typ."""
    p = Plan("s")
    x = entree(p, "x", typ)
    a = p.bloc(bloc, x=x, y=constante(p, typ, k))
    ecrite(p, "r", typ, (a, "out"))
    return p.vi()


def projet_traiter(tmp_path):
    p = Plan()
    t1 = p.bloc("subvi", {"vi": "Traiter"}, x=constante(p, "i32", 5))
    t2 = p.bloc("subvi", {"vi": "Traiter (2)"}, x=constante(p, "f64", 2.5))
    s = p.bloc("num.add", x=constante(p, "u8", 100), y=constante(p, "u8", 50))   # un argument calculé, en U8
    t3 = p.bloc("subvi", {"vi": "Traiter (3)"}, x=(s, "out"))
    p.sortie("entier", (t1, "r"))
    p.sortie("reel", (t2, "r"))
    p.sortie("octet", (t3, "r"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    vi(d, "Traiter", traiter("i32", "num.add", 1))
    vi(d, "Traiter (2)", traiter("f64", "num.mul", 2.0), overload="Traiter")
    vi(d, "Traiter (3)", traiter("u8", "num.add", 100), overload="Traiter")
    return d


def test_vi_surcharges(tmp_path):
    """Trois surcharges de « Traiter » : une par type d'entrée. Chaque appel exécute la sienne ; l'octet calculé (100 + 50)
    passe tel quel, du type de son entrée, et 150 + 100 reboucle en U8."""
    d = projet_traiter(tmp_path)
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out, out
    lignes, out = lance(d)
    assert valeurs(lignes) == {"entier": "6", "reel": "5", "octet": "250"}, out
    assert "void vi_Traiter(int32_t x, int32_t& r);" in generated(d, "vi_Traiter.h")
    assert "void vi_Traiter(double x, double& r);" in generated(d, "vi_Traiter_2.h")
    assert "void vi_Traiter(uint8_t x, uint8_t& r);" in generated(d, "vi_Traiter_3.h")
    main = generated(d, "vi_Main.cpp")
    assert "vi_Traiter(5, Traiter_n2_r);" in main and "vi_Traiter(2.5, Traiter_2_n4_r);" in main
    strict(d)
    # L'analyse le dit à l'éditeur : le nom de la fonction, et les clés de ses surcharges.
    with Server(workspace=str(tmp_path)) as srv:
        st, res = srv.post("/api/check", {"project": "P", "overrides": {}})
        assert st == 200, res
        vis = res["vis"]
        assert vis["Traiter (2)"]["fn"] == "Traiter" and vis["Traiter (2)"]["overloads"] == ["Traiter", "Traiter (2)", "Traiter (3)"]
        assert "fn" not in vis["Main"] and "overloads" not in vis["Main"]
        projet = next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "P")
        assert projet["fns"] == {"Traiter (2)": "Traiter", "Traiter (3)": "Traiter"}


def test_surcharge_seule_de_son_nom(tmp_path):
    """Une surcharge dont l'original n'est plus là garde le nom de sa fonction en C++ : vi_Traiter, déclaré dans son fichier."""
    d = projet_traiter(tmp_path)
    os.remove(os.path.join(d, "Traiter.vi.json"))
    os.remove(os.path.join(d, "Traiter (3).vi.json"))
    p = Plan()
    p.sortie("reel", (p.bloc("subvi", {"vi": "Traiter (2)"}, x=constante(p, "f64", 1.5)), "r"))
    vi(d, "Main", p.vi())
    lignes, out = lance(d)
    assert valeurs(lignes) == {"reel": "3"}, out
    assert "void vi_Traiter(double x, double& r);" in generated(d, "vi_Traiter_2.h")


# --- les classes -----------------------------------------------------------------------------------------------------

ACC = {"id": "t1", "kind": "class", "name": "Acc", "fields": [{"id": "f1", "name": "total", "type": "f64", "default": 0, "access": "public"}]}
FIN = {"id": "t2", "kind": "class", "name": "AccFin", "base": "Acc", "fields": []}


def acc_ctor(valeur=None, cls="Acc"):
    """Un constructeur : total ← depart (son entrée), ou une valeur."""
    p = Plan("c")
    v = entree(p, "depart", "f64") if valeur is None else constante(p, "f64", valeur)
    p.bloc("bundle", {"type": "Acc", "items": ["f1"]}, o=(cet_objet(p, cls), "out"), f1=v)
    return p.vi()


def ajouter(typ, facteur, cls="Acc"):
    """total ← total + x × facteur."""
    p = Plan("m")
    x = entree(p, "x", typ)
    u = p.bloc("unbundle", {"type": "Acc", "items": ["f1"]}, o=(cet_objet(p, cls), "out"))
    m = p.bloc("num.mul", x=(p.bloc("num.to_f64", x=x), "out"), y=constante(p, "f64", facteur))
    a = p.bloc("num.add", x=(u, "f1"), y=(m, "out"))
    p.bloc("bundle", {"type": "Acc", "items": ["f1"]}, o=(u, "out"), f1=(a, "out"))
    return p.vi()


def projet_acc(tmp_path, main):
    d = make_project(str(tmp_path), {"Main": main})
    types(d, [ACC, FIN])
    vi(d, "classes/Acc/Constructeur", acc_ctor(1.0), role="constructor")
    vi(d, "classes/Acc/Constructeur (2)", acc_ctor(), role="constructor")
    vi(d, "classes/Acc/ajouter", ajouter("i32", 1.0), virtual=True)
    vi(d, "classes/Acc/ajouter (2)", ajouter("f64", 10.0), overload="ajouter")
    vi(d, "classes/AccFin/ajouter (3)", ajouter("u8", 1000.0, "AccFin"), overload="ajouter")
    return d


def main_acc():
    p = Plan()
    a = p.bloc("new", {"type": "Acc"})                                                       # le premier constructeur
    a1 = p.bloc("invoke", {"type": "Acc", "method": "ajouter"}, o=(a, "out"), x=constante(p, "i32", 2))
    a2 = p.bloc("invoke", {"type": "Acc", "method": "ajouter (2)"}, o=(a1, "out"), x=constante(p, "f64", 0.5))
    p.sortie("a", (p.bloc("unbundle", {"type": "Acc", "items": ["f1"]}, o=(a2, "out")), "f1"))
    b = p.bloc("new", {"type": "Acc", "ctor": "Constructeur (2)"}, depart=constante(p, "f64", 100.0))
    p.sortie("b", (p.bloc("unbundle", {"type": "Acc", "items": ["f1"]}, o=(b, "out")), "f1"))
    # Un objet dérivé : les constructeurs de sa base ; sa surcharge, et celles de sa base.
    c = p.bloc("new", {"type": "AccFin", "ctor": "Constructeur (2)"}, depart=constante(p, "f64", 7.0))
    c1 = p.bloc("invoke", {"type": "AccFin", "method": "ajouter"}, o=(c, "out"), x=constante(p, "i32", 1))
    s = p.bloc("num.add", x=constante(p, "u8", 1), y=constante(p, "u8", 1))
    c2 = p.bloc("invoke", {"type": "AccFin", "method": "ajouter (3)"}, o=(c1, "out"), x=(s, "out"))
    c3 = p.bloc("invoke", {"type": "AccFin", "method": "ajouter (2)"}, o=(c2, "out"), x=constante(p, "f64", 0.1))
    p.sortie("c", (p.bloc("unbundle", {"type": "Acc", "items": ["f1"]}, o=(c3, "out")), "f1"))
    return p.vi()


def test_methodes_et_constructeurs_surcharges(tmp_path):
    """« ajouter » : un entier, un réel ; « AccFin » ajoute un octet, et garde les deux de « Acc ». Deux constructeurs :
    « Instancier » prend le premier, ou celui qu'il choisit, et un objet dérivé ceux de sa base."""
    d = projet_acc(tmp_path, main_acc())
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out, out
    lignes, out = lance(d)
    assert valeurs(lignes) == {"a": "8", "b": "100", "c": "2009"}, out
    t = generated(d, "fl_types.h")
    assert "    void fl_construire();   // « Constructeur »" in t and "    void fl_construire(double depart);   // « Constructeur (2) »" in t
    assert "    virtual void ajouter(int32_t x);\n    void ajouter(double x);   // « ajouter (2) »" in t, t
    assert "    using Acc::ajouter;   // les surcharges de « ajouter » héritées de « Acc »\n    void ajouter(uint8_t x);   // « ajouter (3) »" in t, t
    main = generated(d, "vi_Main.cpp")
    assert "->ajouter(2);" in main and "->ajouter(0.5);" in main and "->ajouter(add_" in main
    assert "neuf_n9.fl_construire(100.0);" in main or "fl_construire(100.0)" in main
    strict(d)


def test_constructeur_de_la_base(tmp_path):
    """« Méthode parente » dans le constructeur d'une classe dérivée choisit celui de la base qu'il exécute ; sans lui, celui
    de la base qui n'a pas d'entrée s'exécute de lui-même."""
    p = Plan()
    c = p.bloc("new", {"type": "AccFin"}, base=constante(p, "f64", 3.0))
    p.sortie("c", (p.bloc("unbundle", {"type": "Acc", "items": ["f1"]}, o=(c, "out")), "f1"))
    d = projet_acc(tmp_path, p.vi())
    q = Plan("k")
    x = entree(q, "base", "f64")
    q.bloc("parent", {"ctor": "Constructeur (2)"}, depart=x)
    vi(d, "classes/AccFin/Constructeur", q.vi(), role="constructor")
    lignes, out = lance(d)
    assert valeurs(lignes) == {"c": "3"}, out
    assert "    flt::Acc::fl_construire(base);" in generated(d, "cls_AccFin_fl_construire.cpp")
    strict(d)
    # Sans « Méthode parente » : le constructeur de la base sans entrée, qui met le total à 1.
    q = Plan("k")
    entree(q, "base", "f64")
    vi(d, "classes/AccFin/Constructeur", q.vi(), role="constructor")
    lignes, out = lance(d)
    assert valeurs(lignes) == {"c": "1"}, out
    assert "    flt::Acc::fl_construire();" in generated(d, "cls_AccFin_fl_construire.cpp")
    # Tous ceux de la base ont des entrées : « Méthode parente » est nécessaire.
    os.remove(os.path.join(d, "classes", "Acc", "Constructeur.vi.json"))
    vi(d, "classes/Acc/Constructeur (3)", acc_ctor(), role="constructor")
    code, out = cli("check", d)
    assert code != 0 and ("[AccFin:Constructeur] : Le constructeur de « AccFin » doit exécuter l'un de ceux de « Acc », qui ont tous des entrées : "
                          "posez-y le bloc « Méthode parente », choisissez-en un dans ses propriétés et câblez ses entrées.") in out, out


# --- ce que la vérification refuse ---------------------------------------------------------------------------------

def _meme_entree(d):
    data = lit(d, "Moyenne (3).vi.json")
    data["variables"][0]["type"] = "f64[]"
    ecrit(d, "Moyenne (3).vi.json", data)


def _entree_sortie(d):
    # (a → moyenne) et (a, entrée et sortie moyenne) : des entrées différentes, mais en C++ (int64_t, int64_t&) l'une et l'autre.
    for rel, portee in (("Moyenne (4).vi.json", "out"), ("Moyenne (5).vi.json", "inout")):
        ecrit(d, rel, {"format": 31, "description": "", "overload": "Moyenne", "variables": [
            {"id": "v1", "name": "a", "type": "i64", "scope": "in"}, {"id": "v2", "name": "moyenne", "type": "i64", "scope": portee}],
            "diagram": {"nodes": [], "wires": []}})


def _liste_du_c(d):
    # Une surcharge de plus, dont l'entrée répétable prend la liste variable du C ; elle rend 0.
    ecrit(d, "Moyenne (4).vi.json", {"format": 31, "description": "", "overload": "Moyenne", "variables": [
        {"id": "v1", "name": "valeurs", "type": "i64[]", "scope": "in", "repeat": True, "form": "c"},
        {"id": "v2", "name": "moyenne", "type": "f64", "scope": "out", "default": 0}], "diagram": {"nodes": [], "wires": []}})


def _deux_constructeurs_pareils(d):
    data = lit(d, "classes/Journal/Constructeur (2).vi.json")
    data["variables"] = []
    data["diagram"] = {"nodes": [], "wires": []}
    ecrit(d, "classes/Journal/Constructeur (2).vi.json", data)


def _redefinition_sans_sa_fonction(d):
    data = lit(d, "classes/Journal/écrire (2).vi.json")
    data["virtual"] = True
    ecrit(d, "classes/Journal/écrire (2).vi.json", data)
    copie = dict(data)
    copie.pop("overload")
    copie.pop("virtual")
    ecrit(d, "classes/JournalMesures/écrire (2).vi.json", copie)


def _surcharge_privee(d):
    data = lit(d, "classes/Journal/écrire (3).vi.json")
    data["access"] = "private"
    ecrit(d, "classes/Journal/écrire (3).vi.json", data)


def _surcharge_heritee_pareille(d):
    # Une surcharge de « écrire » dans « JournalMesures », pour un nombre réel : « Journal » en a déjà une.
    ecrit(d, "classes/JournalMesures/écrire (6).vi.json", {"format": 31, "description": "", "overload": "écrire", "variables": [
        {"id": "v1", "name": "valeur", "type": "f64", "scope": "in", "default": 0}], "diagram": {"nodes": [], "wires": []}})


def _constructeur_inconnu(d):
    data = lit(d, "Main.vi.json")
    next(n for n in data["diagram"]["nodes"] if n["id"] == "n1")["props"]["ctor"] = "Constructeur (9)"
    ecrit(d, "Main.vi.json", data)


ERREURS = [
    ("memes_entrees", _meme_entree,
     ("[Moyenne (3)] : Une autre surcharge de « Moyenne » a les mêmes entrées, des mêmes types dans le même ordre (valeurs (tableau de flottants (DBL))) : « Moyenne ». "
      "Le C++ ne saurait pas laquelle exécuter : changez le type ou le nombre des entrées de l'une des deux.",
      "[Moyenne] : Une autre surcharge de « Moyenne » a les mêmes entrées")),
    ("memes_parametres_cpp", _entree_sortie,
     ("[Moyenne (4)] : Une autre surcharge de « Moyenne » a, en C++, les mêmes paramètres, entrées et sorties des mêmes types dans le même ordre : "
      "« Moyenne (5) ».", "[Moyenne (5)] : Une autre surcharge de « Moyenne » a, en C++, les mêmes paramètres")),
    ("liste_du_c", _liste_du_c,
     ("[Moyenne (4)] : Une fonction surchargée ne prend ni la liste variable du C, ni le modèle variadique",)),
    ("constructeurs_pareils", _deux_constructeurs_pareils,
     ("[Journal:Constructeur (2)] : Un autre constructeur de « Journal » a les mêmes entrées, des mêmes types dans le même ordre (aucune) : « Constructeur ».",)),
    ("redefinition_sans_sa_fonction", _redefinition_sans_sa_fonction,
     ("[JournalMesures:écrire (2)] : « écrire (2) » redéfinit la méthode de même nom de « Journal », une surcharge de « écrire » : elle doit l'être aussi.",)),
    ("surcharge_privee_masquee", _surcharge_privee,
     ("[JournalMesures:écrire] : En C++, « écrire » de « JournalMesures » masquerait les surcharges de « écrire » que la classe hérite de « Journal » ; "
      "un « using » les rendrait visibles, mais « écrire (3) » de « Journal » est privée.",)),
    ("surcharge_heritee_pareille", _surcharge_heritee_pareille,
     ("[JournalMesures:écrire (6)] : Une autre surcharge de « écrire » a les mêmes entrées, des mêmes types dans le même ordre (valeur (",
      ") : « écrire (2) ».")),
    ("constructeur_inconnu", _constructeur_inconnu,
     ("[Main / n1] : « Journal » n'a pas de constructeur « Constructeur (9) » : choisissez-en un autre dans les propriétés du nœud.",)),
]


@pytest.mark.parametrize("cas", ERREURS, ids=[c[0] for c in ERREURS])
def test_erreurs_de_la_surcharge(tmp_path, cas):
    """Chaque règle de la surcharge, enfreinte une à une sur DemoSurcharge, est dite par la vérification du projet."""
    _, change, messages = cas
    d = copie_exemple(tmp_path)
    change(d)
    code, out = cli("check", d)
    assert code != 0, out
    for message in messages:
        assert message in out, out


def test_deux_parents_meme_methode(tmp_path):
    """Une classe qui hérite d'une méthode « m » de sa base, et d'une autre « m » de son interface, sans en déclarer : un
    « using » de la base la rend visible sans ambiguïté, et un appel par cette classe exécute la redéfinition de l'objet."""
    liste = [
        {"id": "t1", "kind": "class", "name": "I", "interface": True, "fields": []},
        {"id": "t2", "kind": "class", "name": "B", "fields": []},
        {"id": "t3", "kind": "class", "name": "D", "base": "B", "interfaces": ["I"], "fields": []},
        {"id": "t4", "kind": "class", "name": "E", "base": "D", "fields": []},
    ]

    def rend(valeur):
        p = Plan("m")
        ecrite(p, "r", "i32", constante(p, "i32", valeur))
        return p.vi()

    p = Plan()
    e = p.bloc("new", {"type": "E"})
    i = p.bloc("invoke", {"type": "D", "method": "m"}, o=(e, "out"))
    p.sortie("r", (i, "r"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    types(d, liste)
    vi(d, "classes/I/m", rend(0))
    vi(d, "classes/B/m", rend(1), virtual=True)
    vi(d, "classes/E/m", rend(3))
    lignes, out = lance(d)
    assert valeurs(lignes) == {"r": "3"}, out
    assert ("class D : public B, public I {\npublic:\n    static constexpr const char* fl_name = \"D\";\n"
            "    using B::m;   // les surcharges de « m » héritées de « B »\n};") in generated(d, "fl_types.h")
    strict(d)


def test_setter_surcharge(tmp_path):
    """Deux setters de même nom de fonction, pour un entier et pour un réel : hors de la classe, « Propriétés » écrit
    l'attribut réel par celui qui reçoit un réel, son type (le choix d'un setter qui suit son attribut, 0.43)."""
    gain = {"id": "t1", "kind": "class", "name": "Gain", "fields": [{"id": "f1", "name": "gain", "type": "f64", "default": 0}]}

    def setter(typ, facteur):
        p = Plan("s")
        x = entree(p, "valeur", typ)
        m = p.bloc("num.mul", x=(p.bloc("num.to_f64", x=x), "out"), y=constante(p, "f64", facteur))
        p.bloc("bundle", {"type": "Gain", "items": ["f1"]}, o=(cet_objet(p, "Gain"), "out"), f1=(m, "out"))
        return p.vi()

    def getter():
        p = Plan("g")
        u = p.bloc("unbundle", {"type": "Gain", "items": ["f1"]}, o=(cet_objet(p, "Gain"), "out"))
        ecrite(p, "gain", "f64", (u, "f1"))
        return p.vi()

    p = Plan()
    o = p.bloc("new", {"type": "Gain"})
    w = p.bloc("objprop", {"type": "Gain", "items": ["=f1"]}, o=(o, "out"), **{"=f1": constante(p, "f64", 2.5)})
    p.sortie("gain", (p.bloc("objprop", {"type": "Gain", "items": ["f1"]}, o=(w, "out")), "f1"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    types(d, [gain])
    vi(d, "classes/Gain/set_gain", setter("i32", 100.0))
    vi(d, "classes/Gain/set_gain (2)", setter("f64", 1.0), overload="set_gain")
    vi(d, "classes/Gain/get_gain", getter())
    lignes, out = lance(d)
    assert valeurs(lignes) == {"gain": "2.5"}, out
    assert "->set_gain(2.5);" in generated(d, "vi_Main.cpp")
    strict(d)


# --- l'API -------------------------------------------------------------------------------------------------------------

def test_api_surcharge(tmp_path):
    """« Ajouter une surcharge » : la copie d'un VI, d'une méthode, d'un constructeur, sous le nom de fichier libre suivant.
    Renommer une surcharge en fait une fonction à elle ; le nom d'une fonction surchargée est refusé à un nouveau VI ; une
    copie n'est pas une surcharge ; une redéfinition garde le nom de fonction de ce qu'elle redéfinit."""
    shutil.copytree(EXEMPLE, str(tmp_path / "DemoSurcharge"))
    d = str(tmp_path / "DemoSurcharge")
    with Server(workspace=str(tmp_path)) as srv:
        st, res = srv.post("/api/vi/overload", {"project": "DemoSurcharge", "vi": "Moyenne (2)"})
        assert st == 200 and res["name"] == "Moyenne (4)", res
        copie = lit(d, "Moyenne (4).vi.json")
        assert copie["overload"] == "Moyenne" and copie["format"] == 31 and copie["variables"] == lit(d, "Moyenne (2).vi.json")["variables"]
        # Une méthode : le nom libre dans toutes les classes, (4) étant pris par « JournalMesures ».
        st, res = srv.post("/api/vi/overload", {"project": "DemoSurcharge", "vi": "Journal:écrire"})
        assert st == 200 and res["name"] == "Journal:écrire (5)", res
        assert lit(d, "classes/Journal/écrire (5).vi.json")["overload"] == "écrire"
        st, res = srv.post("/api/vi/overload", {"project": "DemoSurcharge", "vi": "Journal:Constructeur (2)"})
        assert st == 200 and res["name"] == "Journal:Constructeur (3)", res
        assert lit(d, "classes/Journal/Constructeur (3).vi.json")["role"] == "constructor" and "overload" not in lit(d, "classes/Journal/Constructeur (3).vi.json")
        projet = next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "DemoSurcharge")
        assert projet["fns"] == {"Moyenne (2)": "Moyenne", "Moyenne (3)": "Moyenne", "Moyenne (4)": "Moyenne"}
        membres = {m["name"]: m for m in projet["members"]["Journal"]}
        assert membres["écrire (5)"]["overload"] == "écrire" and "overload" not in membres["écrire"]
        # Ce que la vérification en dit : la copie a les entrées de l'original.
        code, out = cli("check", d)
        assert "[Moyenne (4)] : Une autre surcharge de « Moyenne » a les mêmes entrées" in out, out
        # Un nouveau VI, une copie, ne prennent pas le nom d'une fonction surchargée sans original.
        os.remove(os.path.join(d, "Moyenne.vi.json"))
        st, res = srv.post("/api/vi/create", {"project": "DemoSurcharge", "vi": "Moyenne"})
        assert st == 400 and "« Moyenne » est le nom d'une fonction surchargée : pour lui ajouter une surcharge, choisissez « Ajouter une surcharge »" in res["error"], res
        st, res = srv.post("/api/vi/duplicate", {"project": "DemoSurcharge", "vi": "Main", "newName": "moyenne"})
        assert st == 400 and "est le nom d'une fonction surchargée" in res["error"], res
        st, res = srv.post("/api/vi/create", {"project": "DemoSurcharge", "vi": "Journal:écrire"})
        assert st == 400, res   # le fichier existe
        # Renommée, une surcharge devient une fonction à elle ; les appels la suivent.
        st, res = srv.post("/api/vi/rename", {"project": "DemoSurcharge", "vi": "Moyenne (2)", "newName": "Milieu"})
        assert st == 200, res
        assert "overload" not in lit(d, "Milieu.vi.json")
        assert next(n for n in lit(d, "Main.vi.json")["diagram"]["nodes"] if n["id"] == "s2")["props"]["vi"] == "Milieu"
        # Vers le nom d'une fonction surchargée : refusé.
        st, res = srv.post("/api/vi/rename", {"project": "DemoSurcharge", "vi": "Main", "newName": "Moyenne"})
        assert st == 400 and "est le nom d'une fonction surchargée" in res["error"], res
        # Vers le nom de sa propre fonction : elle en reste une surcharge.
        st, res = srv.post("/api/vi/rename", {"project": "DemoSurcharge", "vi": "Moyenne (3)", "newName": "Moyenne"})
        assert st == 200, res
        st, res = srv.post("/api/vi/rename", {"project": "DemoSurcharge", "vi": "Journal:écrire (5)", "newName": "Journal:écrire"})
        assert st == 400, res   # pris
        # Une copie n'est pas une surcharge.
        st, res = srv.post("/api/vi/duplicate", {"project": "DemoSurcharge", "vi": "Moyenne (4)", "newName": "Copie"})
        assert st == 200 and "overload" not in lit(d, "Copie.vi.json"), res
        st, res = srv.post("/api/vi/duplicate", {"project": "DemoSurcharge", "vi": "Journal:Constructeur", "newName": "Journal:Constructeur bis"})
        assert st == 200 and lit(d, "classes/Journal/Constructeur bis.vi.json")["role"] == "constructor", res
        # La redéfinition d'une surcharge en est une aussi.
        data = lit(d, "classes/Journal/écrire (2).vi.json")
        data["virtual"] = True
        ecrit(d, "classes/Journal/écrire (2).vi.json", data)
        st, res = srv.post("/api/class/override", {"project": "DemoSurcharge", "cls": "JournalMesures", "method": "écrire (2)"})
        assert st == 200, res
        assert lit(d, "classes/JournalMesures/écrire (2).vi.json")["overload"] == "écrire"
        # Un destructeur ne se surcharge pas.
        st, res = srv.post("/api/vi/create", {"project": "DemoSurcharge", "vi": "Journal:Destructeur", "role": "destructor"})
        assert st == 200, res
        st, res = srv.post("/api/vi/overload", {"project": "DemoSurcharge", "vi": "Journal:Destructeur"})
        assert st == 400 and "n'a qu'un destructeur" in res["error"], res


def test_format_31(tmp_path):
    """Le format 31 : un VI qui porte « overload », ou dont un nœud « Instancier » choisit son constructeur ; sinon, celui
    d'avant. Un nom de fonction invalide est refusé à la lecture."""
    d = copie_exemple(tmp_path)
    with Server(workspace=str(tmp_path)) as srv:
        data = lit(d, "Moyenne (2).vi.json")
        data.pop("overload")
        st, res = srv.post("/api/vi/save", {"project": "DemoSurcharge", "vi": "Moyenne (2)", "data": data})
        assert st == 200 and lit(d, "Moyenne (2).vi.json")["format"] == 4, res
        data = lit(d, "Main.vi.json")
        for n in data["diagram"]["nodes"]:
            n.get("props", {}).pop("ctor", None)
        st, res = srv.post("/api/vi/save", {"project": "DemoSurcharge", "vi": "Main", "data": data})
        assert st == 200 and lit(d, "Main.vi.json")["format"] == 29, res
        data["overload"] = "a/b"
        st, res = srv.post("/api/vi/save", {"project": "DemoSurcharge", "vi": "Main", "data": data})
        assert st == 400 and "nom de fonction surchargée invalide : « a/b »" in res["error"], res
