"""Les membres de classe (0.47) : un attribut de classe (« static »), un seul pour toute la classe, et une constante de
classe (« const »), que « Propriétés de la classe » lit et écrit sans objet ; une méthode de classe, que « Méthode »
appelle sans objet ; une méthode constante, dont le diagramme ne change pas l'objet ; une classe finale, dont aucune ne
dérive ; une classe à instance unique, dont « Instancier » rend toujours le même objet, créé à son premier usage. Le C++
généré : static, static inline, static constexpr, const, final, Classe::fl_instance() ; il se compile sans avertissement
avec g++ et clang++. Ce que la vérification refuse ; l'API ; les formats 33 (VI) et 3 (types.json).

    python3 -m pytest tests/test_statiques.py
"""
import os
import shutil

import pytest

from harness import Server
from test_arrays import strict
from test_core import cli, node, wire
from test_operateurs import D, ecrit, lit
from test_structures import generated
from test_synchro import section, task
from test_web import lance, valeurs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoStatiques")


def copie_exemple(tmp_path):
    d = str(tmp_path / "DemoStatiques")
    shutil.copytree(EXEMPLE, d)
    return d


def types_de(d):
    return lit(d, "types.json")


def change_types(d, change):
    data = lit(d, "types.json")
    change({t["name"]: t for t in data["types"]}, data["types"])
    ecrit(d, "types.json", data)


def change_membre(cls, rel, change):
    def f(d):
        data = lit(d, f"classes/{cls}/{rel}.vi.json")
        change(data)
        ecrit(d, f"classes/{cls}/{rel}.vi.json", data)
    return f


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_statiques(tmp_path):
    """DemoStatiques : un convertisseur fini de constantes et de méthodes de classe ; des mesures qui se comptent par un
    attribut de classe, et se convertissent par une méthode constante ; un journal à instance unique, que tout le
    programme partage, fermé à la fin du programme."""
    d = copie_exemple(tmp_path)
    code, out = cli("check", d)
    assert code == 0 and "7 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes[:4] == ["journal ouvert", "[1] début des mesures", "[2] mesure de 20 °C", "[3] mesure de 100 °C"], out
    assert valeurs(lignes[4:-1]) == {"kelvins de 20 °C": "293.15", "kelvins de 100 °C": "373.15", "kelvins de -40 °C": "233.15", "mesures créées": "2",
                                     "conversions": "3", "même journal": "true", "lignes du journal": "3"}, out
    assert lignes[-1] == "journal fermé, lignes : 3", out
    t = generated(d, "fl_types.h")
    for decl in ("class Convertisseur final : public flrt::Object {",
                 "    static void vers_kelvin(double celsius, double& kelvin);",
                 "    static constexpr double zero_absolu_ = -273.15;   // « zéro absolu » : En degrés Celsius",
                 "    static inline int32_t conversions_ = 0;   // « conversions » : Le nombre de conversions faites",
                 "    void kelvin(double& kelvin_out) const;   // « kelvin » : La mesure en kelvins.",
                 "    static inline int32_t creees_ = 0;   // « créées » : Le nombre de mesures créées",
                 "class Journal final : public flrt::Object {",
                 "    static flrt::Ref<flt::Journal> fl_instance();   // son instance unique, créée au premier appel"):
        assert decl in t, t
    assert ("inline flrt::Ref<Journal> Journal::fl_instance()\n{\n    static const flrt::Ref<Journal> unique = flrt::make_single<Journal>([](Journal& object) "
            "{ object.fl_construct(); }, \"instance unique de « Journal »\");\n    return unique;\n}") in t, t
    main = generated(d)
    for line in ("const flrt::Ref<flt::Journal> journal_j1 = flt::Journal::fl_instance();",
                 "flt::Convertisseur::vers_kelvin(-40.0, vers_kelvin_m3_kelvin);",
                 "const int32_t creees_p1 = flt::Mesure::creees_;",
                 "const int32_t conversions_p2 = flt::Convertisseur::conversions_;"):
        assert line in main, main
    assert "void flt::Mesure::kelvin(double& kelvin_out) const\n{" in generated(d, "cls_Mesure_kelvin.cpp")
    convertir = generated(d, "cls_Convertisseur_vers_kelvin.cpp")
    assert "void flt::Convertisseur::vers_kelvin(double celsius, double& kelvin)\n{" in convertir, convertir
    assert "flt::Convertisseur::conversions_ = add_a1;" in convertir, convertir
    strict(d)


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """Les VI de l'exemple portent le format que l'outil écrirait, 33 pour ce que la 0.47 apporte ; types.json, le format 3.
    Enregistrés tels quels, aucun ne change."""
    d = copie_exemple(tmp_path)
    fichiers = []
    for racine, _, noms in os.walk(d):
        fichiers += [os.path.relpath(os.path.join(racine, n), d) for n in noms if n.endswith(".vi.json")]
    assert len(fichiers) == 7
    formats = {}
    with Server(workspace=str(tmp_path)) as srv:
        for rel in fichiers:
            avant = lit(d, rel)
            formats[rel.replace(os.sep, "/")] = avant["format"]
            parts = rel[:-len(".vi.json")].split(os.sep)
            cle = f"{parts[1]}:{parts[2]}" if parts[0] == "classes" else parts[0]
            st, res = srv.post("/api/vi/save", {"project": "DemoStatiques", "vi": cle, "data": avant})
            assert st == 200, res
            assert lit(d, rel) == avant, rel
        avant = open(os.path.join(d, "types.json"), encoding="utf-8").read()
        st, res = srv.post("/api/project/types", {"project": "DemoStatiques", "types": types_de(d)["types"]})
        assert st == 200, res
        assert open(os.path.join(d, "types.json"), encoding="utf-8").read() == avant
    assert formats == {"Main.vi.json": 33, "classes/Convertisseur/vers_kelvin.vi.json": 33, "classes/Mesure/Constructeur.vi.json": 33,
                       "classes/Mesure/kelvin.vi.json": 33, "classes/Journal/Constructeur.vi.json": 28, "classes/Journal/Destructeur.vi.json": 29,
                       "classes/Journal/écrire.vi.json": 29}, formats
    assert types_de(d)["format"] == 3


# --- ce que font les membres de classe -------------------------------------------------------------------------------

def test_attributs_de_classe_entre_des_taches(tmp_path):
    """Deux tâches appellent la méthode de classe, chacune sous une section exclusive : l'attribut de classe compte deux
    conversions. Avec des tâches, il se lit et s'écrit sous le verrou des variables partagées, comme un attribut ; une
    constante, qui ne change pas, se lit sans lui."""
    d = copie_exemple(tmp_path)
    nodes, wires = [], []
    for k in range(2):
        inner = [node(f"k{k}", "const.f64", 20, 40, value=float(k)), node(f"i{k}", "invoke", 120, 40, type="Convertisseur", method="vers_kelvin")]
        sec = section(f"x{k}", 20, 20, 300, 120, inner, [wire(f"e{k}", (f"k{k}", "out"), (f"i{k}", "v1"))])
        nodes.append(task(f"t{k}", 40, 40 + 200 * k, 360, 170, [sec], []))
    ecrit(d, "Travail.vi.json", {"format": 33, "description": "", "variables": [], "diagram": {"nodes": nodes, "wires": wires}})
    m = D()
    appel = m.n("subvi", vi="Travail")
    p = m.n("objprop", type="Convertisseur", static=True, items=["f2"])
    m.w((appel, "out") if False else (m.k(0.0)[0], "out"), (m.n("console.print"), "x"))
    m.sortie("conversions", "i32", (p, "f2"))
    m.nodes[1]["x"] = 900   # « Propriétés de la classe », après le sous-VI qui attend ses tâches
    ecrit(d, "Main.vi.json", m.vi())
    lignes, out = lance(d)
    assert valeurs(lignes) == {"conversions": "2"}, out
    convertir = generated(d, "cls_Convertisseur_vers_kelvin.cpp")
    assert ("const double zero_absolu_p1 = flt::Convertisseur::zero_absolu_;" in convertir and
            "const int32_t conversions_p1 = flrt::shared_get(flt::Convertisseur::conversions_);" in convertir and
            "flrt::shared_set(flt::Convertisseur::conversions_, add_a1);" in convertir), convertir
    strict(d)


def test_instance_unique_par_sa_base(tmp_path):
    """Une classe à instance unique hérite d'une classe sans constructeur, et implémente une interface : « Instancier »
    rend son objet, qui passe là où sa base est attendue. « Détruire » par sa base est refusé à l'exécution, l'erreur −12 ;
    sur la classe même, la vérification le refuse."""
    d = copie_exemple(tmp_path)
    change_types(d, lambda t, liste: liste.extend([
        {"id": "t4", "kind": "class", "name": "Sortie", "description": "", "fields": []},
        {"id": "t5", "kind": "class", "name": "Console", "description": "", "base": "Sortie", "singleton": True, "fields": []},
    ]))
    m = D()
    m.var("v1", "sortie", "Sortie", "in")
    vide = m.lis("v1")
    m.w(vide, (m.n("delete", type="Sortie"), "o"))
    ecrit(d, "Fermer.vi.json", m.vi())
    m = D()
    c1 = (m.n("new", type="Console"), "out")
    c2 = (m.n("new", type="Console"), "out")
    m.sortie("la même", "bool", (m.bloc("cmp.eq", x=c1, y=c2), "out"))
    m.w(c1, (m.n("subvi", vi="Fermer"), "v1"))
    ecrit(d, "Main.vi.json", m.vi())
    code, out = cli("run", d)
    assert code != 0 and "Erreur -12" in out and "l'instance unique de sa classe ne se détruit pas" in out, out
    m.nodes.append({"id": "zz", "type": "delete", "x": 900, "y": 900, "props": {"type": "Console"}})
    m.w(c2, ("zz", "o"))
    ecrit(d, "Main.vi.json", m.vi())
    code, out = cli("check", d)
    assert "[Main / zz] : « Console » est à instance unique : son objet ne se détruit pas, il vit jusqu'à la fin du programme." in out, out


def test_methode_constante(tmp_path):
    """Une méthode constante lit cet objet, appelle sur lui ses méthodes constantes et un opérateur constant, et lit un
    attribut hérité par un getter constant ; elle écrit un autre objet, et un attribut de classe. Le C++ : « const »
    partout où il le faut, compilé sans avertissement."""
    d = copie_exemple(tmp_path)
    change_types(d, lambda t, liste: (
        t["Mesure"]["fields"].append({"id": "f3", "name": "décalage", "type": "f64", "default": 0, "access": "private"}),
        liste.append({"id": "t4", "kind": "class", "name": "Sonde", "description": "", "base": "Mesure", "fields": []})))
    # Le getter de « décalage », constant comme ceux que crée la case ; == constant ; kelvin2, constante, qui s'en sert.
    with Server(workspace=str(tmp_path)) as srv:
        st, res = srv.post("/api/class/accessor", {"project": "DemoStatiques", "cls": "Mesure", "field": "f3", "kind": "get"})
        assert st == 200 and res["name"] == "get_décalage", res
    assert lit(d, "classes/Mesure/get_décalage.vi.json")["const"] is True
    m = D()
    m.var("v1", "autre", "Mesure", "in")
    m.var("v2", "résultat", "bool", "out", False)
    soi = (m.n("objprop", type="Mesure", items=["f1"]), "f1")
    m.w((m.n("self", type="Mesure"), "out"), (m.nodes[-2]["id"], "o"))
    autre = (m.n("objprop", type="Mesure", items=["f1"]), "f1")
    m.w(m.lis("v1"), (m.nodes[-2]["id"] if m.nodes[-1]["type"] == "var" else m.nodes[-1]["id"], "o"))
    m.ecris("v2", (m.bloc("cmp.eq", x=soi, y=autre), "out"))
    ecrit(d, "classes/Mesure/Égal.vi.json", m.vi(operator="==", const=True))
    m = D()
    m.var("v1", "écart", "f64", "out", 0)
    moi = (m.n("self", type="Sonde"), "out")
    lu = m.n("objprop", type="Sonde", items=["t2/f3"])
    m.w(moi, (lu, "o"))
    k = m.n("invoke", type="Sonde", method="kelvin")
    m.w(moi, (k, "o"))
    pareil = m.bloc("cmp.eq", x=moi, y=moi)
    m.w((pareil, "out"), (m.n("console.print"), "x"))
    m.ecris("v1", (m.bloc("num.add", x=(k, "v2"), y=(lu, "t2/f3")), "out"))
    ecrit(d, "classes/Sonde/écart.vi.json", m.vi(const=True))
    m = D()
    s = (m.n("new", type="Sonde"), "out")
    e = m.n("invoke", type="Sonde", method="écart")
    m.w(s, (e, "o"))
    m.sortie("écart", "f64", (e, "v1"))
    ecrit(d, "Main.vi.json", m.vi())
    lignes, out = lance(d)
    assert "écart = 273.15" in lignes and "true" in lignes, out
    t = generated(d, "fl_types.h")
    assert "    void get_decalage(double& decalage) const;" in t and "    bool operator==(const flrt::Ref<flt::Mesure>& autre) const;" in t, t
    ecart = generated(d, "cls_Sonde_ecart.cpp")
    assert "void flt::Sonde::ecart(double& ecart_out) const\n{" in ecart and "get_decalage(" in ecart and "(*this) == flrt::Ref<flt::Mesure>(flrt::self(this))" in ecart, ecart
    strict(d)


# --- ce que la vérification refuse ---------------------------------------------------------------------------------

def sur_types(change):
    return lambda d: change_types(d, change)


def ajoute_vi(rel, fabrique):
    def f(d):
        ecrit(d, rel + ".vi.json", fabrique())
    return f


def bloc_de_main(*nouveaux):
    """Des nœuds de plus dans Main (sans fil, ou avec ceux qu'on donne)."""
    def f(d):
        data = lit(d, "Main.vi.json")
        for n, fils in nouveaux:
            data["diagram"]["nodes"].append({"x": 1200, "y": 900, **n})
            data["diagram"]["wires"] += fils
        ecrit(d, "Main.vi.json", data)
    return f


def membre(**reglages):
    m = D()
    m.var("v1", "x", "f64", "in", 0)
    return lambda: m.vi(**reglages)


def avec_noeud(cls, rel, n, fils=()):
    def change(data):
        data["diagram"]["nodes"].append({"x": 900, "y": 900, **n})
        data["diagram"]["wires"] += list(fils)
    return change_membre(cls, rel, change)


REGLES = [
    ("derive_d_une_finale", sur_types(lambda t, l: l.append({"id": "t9", "kind": "class", "name": "Autre", "description": "", "base": "Convertisseur", "fields": []})),
     "La classe « Autre » hérite de « Convertisseur », qui est finale : aucune classe n'en dérive."),
    ("derive_d_une_unique", sur_types(lambda t, l: l.append({"id": "t9", "kind": "class", "name": "Autre", "description": "", "base": "Journal", "fields": []})),
     "La classe « Autre » hérite de « Journal », qui est à instance unique : son objet est le seul de sa classe, aucune classe n'en dérive."),
    ("interface_finale", sur_types(lambda t, l: l.append({"id": "t9", "kind": "class", "name": "Lisible", "description": "", "interface": True, "final": True,
                                                          "fields": []})),
     "L'interface « Lisible » est cochée « Finale » : une interface ne s'instancie pas, des classes l'implémentent. Décochez-la."),
    ("finale_et_abstraite", lambda d: (change_types(d, lambda t, l: t["Mesure"].update(final=True)),
                                       ecrit(d, "classes/Mesure/lire.vi.json", membre(pure=True)())),
     "La classe « Mesure » est finale et abstraite : aucune classe n'en dérivera pour redéfinir ses méthodes virtuelles pures."),
    ("unique_avec_entree", change_membre("Journal", "Constructeur", lambda v: v.setdefault("variables", []).append({"id": "v1", "name": "nom", "type": "string", "scope": "in"})),
     "La classe « Journal » est à instance unique : son objet se crée de lui-même, à son premier usage, sans rien recevoir ; le constructeur a des entrées. "
     "Retirez-les."),
    ("unique_deux_constructeurs", lambda d: shutil.copy(os.path.join(d, "classes/Journal/Constructeur.vi.json"), os.path.join(d, "classes/Journal/Constructeur (2).vi.json")),
     "La classe « Journal » est à instance unique : son objet se crée de lui-même, par un seul constructeur ; elle en a 2. Gardez-en un."),
    ("detruire_l_unique", bloc_de_main(({"id": "zz", "type": "delete", "props": {"type": "Journal"}}, [{"id": "wz", "from": ["j1", "out"], "to": ["zz", "o"]}])),
     "[Main / zz] : « Journal » est à instance unique : son objet ne se détruit pas, il vit jusqu'à la fin du programme."),
    ("unique_recursive", avec_noeud("Journal", "Constructeur", {"id": "zz", "type": "new", "props": {"type": "Journal"}}),
     "[Journal:Constructeur / zz] : Appel récursif : le constructeur de « Journal » crée son instance unique ; il ne peut pas s'en servir, directement ou non."),
    ("de_classe_virtuelle", change_membre("Convertisseur", "vers_kelvin", lambda v: v.update(virtual=True)),
     "[Convertisseur:vers_kelvin] : « vers_kelvin » est une méthode de classe : elle s'exécute sans objet, elle ne peut pas être virtuelle."),
    ("de_classe_et_constante", change_membre("Convertisseur", "vers_kelvin", lambda v: v.update(const=True)),
     "[Convertisseur:vers_kelvin] : « vers_kelvin » est une méthode de classe : sans objet, elle n'a rien à garder constant."),
    ("de_classe_dans_une_interface", lambda d: (change_types(d, lambda t, l: l.append({"id": "t9", "kind": "class", "name": "Lisible", "description": "",
                                                                                        "interface": True, "fields": []})),
                                                 ecrit(d, "classes/Lisible/lire.vi.json", membre(static=True)())),
     "[Lisible:lire] : « lire » est une méthode de classe : une interface ne promet que des méthodes d'objet"),
    ("operateur_de_classe", ajoute_vi("classes/Mesure/Additionner", lambda: (lambda m: (m.var("v1", "autre", "Mesure", "in"), m.var("v2", "résultat", "Mesure", "out"),
                                                                                         m.vi(operator="+", static=True))[2])(D())),
     "[Mesure:Additionner] : « Additionner » définit l'opérateur + de « Mesure » : un opérateur s'applique à l'objet de gauche, il n'est pas une méthode de classe."),
    ("cet_objet_de_classe", avec_noeud("Convertisseur", "vers_kelvin", {"id": "zz", "type": "self", "props": {"type": "Convertisseur"}}),
     "[Convertisseur:vers_kelvin / zz] : « vers_kelvin » est une méthode de classe : elle s'exécute sans objet, « Cet objet » n'y désigne rien."),
    ("constante_qui_ecrit", avec_noeud("Mesure", "kelvin", {"id": "zz", "type": "objprop", "props": {"type": "Mesure", "items": ["=f1"]}},
                                       [{"id": "wz", "from": ["s1", "out"], "to": ["zz", "o"]}, {"id": "wz2", "from": ["p1", "f1"], "to": ["zz", "=f1"]}]),
     "[Mesure:kelvin / zz] : « kelvin » est une méthode constante : elle ne change pas les attributs de cet objet (« celsius »)."),
    ("constante_qui_appelle", lambda d: (ecrit(d, "classes/Mesure/changer.vi.json", D().vi()),
                                         avec_noeud("Mesure", "kelvin", {"id": "zz", "type": "invoke", "props": {"type": "Mesure", "method": "changer"}},
                                                    [{"id": "wz", "from": ["s1", "out"], "to": ["zz", "o"]}])(d)),
     "[Mesure:kelvin / zz] : « kelvin » est une méthode constante : sur cet objet, elle n'appelle que des méthodes constantes ; « changer » ne l'est pas."),
    ("redefinition_constante", lambda d: (change_types(d, lambda t, l: l.append({"id": "t9", "kind": "class", "name": "Sonde", "description": "", "base": "Mesure",
                                                                                  "fields": []})),
                                          change_membre("Mesure", "kelvin", lambda v: v.update(virtual=True))(d),
                                          ecrit(d, "classes/Sonde/kelvin.vi.json", (lambda m: (m.var("v2", "kelvin", "f64", "out", 0), m.vi())[1])(D()))),
     "[Sonde:kelvin] : « kelvin » redéfinit la méthode de même nom de « Mesure », qui est constante : elle doit l'être aussi."),
    ("constante_objet", sur_types(lambda t, l: t["Mesure"]["fields"].append({"id": "f9", "name": "modèle", "type": "Mesure", "const": True, "access": "public"})),
     "L'attribut « modèle » de la classe « Mesure » est une constante : elle est une valeur (un nombre, un texte, un tableau…), pas un objet."),
    ("ecrit_une_constante", bloc_de_main(({"id": "zz", "type": "objprop", "props": {"type": "Convertisseur", "static": True, "items": ["=f1"]}}, [])),
     "[Main / zz] : « zéro absolu » est une constante de la classe « Convertisseur » : elle se lit, sans s'écrire."),
    ("de_classe_sur_un_objet", bloc_de_main(({"id": "zz", "type": "objprop", "props": {"type": "Mesure", "items": ["f2"]}}, [{"id": "wz", "from": ["n1", "out"], "to": ["zz", "o"]}])),
     "[Main / zz] : « créées » est un attribut de la classe « Mesure », un seul pour tous ses objets : « Propriétés » de la classe le lit, sans objet."),
    ("d_objet_sur_la_classe", bloc_de_main(({"id": "zz", "type": "objprop", "props": {"type": "Mesure", "static": True, "items": ["f1"]}}, [])),
     "[Main / zz] : « celsius » est un attribut de chaque objet de la classe « Mesure » : « Propriétés » sur un objet le lit."),
    ("de_classe_prive", lambda d: (change_types(d, lambda t, l: t["Mesure"]["fields"][1].pop("access")),),
     "[Main / p1] : « créées » est un attribut de classe privé de « Mesure » : seuls ses membres le lisent et l'écrivent. Rendez-le public."),
    ("methode_de_classe_privee", change_membre("Convertisseur", "vers_kelvin", lambda v: v.update(access="private")),
     "[Main / m3] : « vers_kelvin » est une méthode privée de la classe « Convertisseur » : seuls ses membres l'appellent."),
    ("assembler_de_classe", bloc_de_main(({"id": "zz", "type": "unbundle", "props": {"type": "Mesure", "items": ["f2"]}}, [{"id": "wz", "from": ["n1", "out"], "to": ["zz", "o"]}])),
     "[Main / zz] : « créées » est un attribut de la classe « Mesure », pas de chaque objet : « Propriétés » de la classe le lit et l'écrit."),
    ("masque_une_de_classe", lambda d: (change_types(d, lambda t, l: l.append({"id": "t9", "kind": "class", "name": "Sonde", "description": "", "base": "Mesure",
                                                                               "fields": []})),
                                        ecrit(d, "classes/Mesure/compter.vi.json", membre(static=True)()),
                                        ecrit(d, "classes/Sonde/compter.vi.json", membre()())),
     "[Sonde:compter] : « compter » porte le nom d'une méthode de classe de « Mesure » : elle la masquerait. Renommez l'une des deux."),
    ("comme_un_sous_vi", bloc_de_main(({"id": "zz", "type": "subvi", "props": {"vi": "Convertisseur:vers_kelvin"}}, [])),
     "[Main / zz] : « vers_kelvin » est une méthode de classe de la classe « Convertisseur » : il s'exécute par le nœud « Méthode », sans objet, "
     "et non comme un sous-VI."),
]


@pytest.mark.parametrize("cas, change, message", REGLES, ids=[r[0] for r in REGLES])
def test_ce_que_la_verification_refuse(tmp_path, cas, change, message):
    """Les règles des membres de classe, chacune dite là où elle est enfreinte."""
    d = copie_exemple(tmp_path)
    change(d)
    code, out = cli("check", d)
    assert code != 0 and message in out, out


# --- l'API ---------------------------------------------------------------------------------------------------------

def test_api_statiques(tmp_path):
    """Un attribut de classe n'a pas d'accesseur ; le getter que crée la case est constant ; une redéfinition d'une méthode
    constante l'est aussi. L'état du projet dit la sorte de chaque membre, et types.json celle des attributs et des classes."""
    d = copie_exemple(tmp_path)
    change_types(d, lambda t, l: (t["Mesure"]["fields"][0].update(access="protected"),
                                  l.append({"id": "t9", "kind": "class", "name": "Sonde", "description": "", "base": "Mesure", "fields": []})))
    change_membre("Mesure", "kelvin", lambda v: v.update(virtual=True))(d)
    with Server(workspace=str(tmp_path)) as srv:
        st, res = srv.post("/api/class/accessor", {"project": "DemoStatiques", "cls": "Mesure", "field": "f2", "kind": "get"})
        assert st == 400 and "« créées » est un attribut de la classe : « Propriétés » de la classe s'en sert, sans accesseur." in res["error"], res
        st, res = srv.post("/api/class/accessor", {"project": "DemoStatiques", "cls": "Mesure", "field": "f1", "kind": "get"})
        assert st == 200 and lit(d, "classes/Mesure/get_celsius.vi.json")["const"] is True, res
        st, res = srv.post("/api/class/accessor", {"project": "DemoStatiques", "cls": "Mesure", "field": "f1", "kind": "set"})
        assert st == 200 and "const" not in lit(d, "classes/Mesure/set_celsius.vi.json"), res
        st, res = srv.post("/api/class/override", {"project": "DemoStatiques", "cls": "Sonde", "method": "kelvin"})
        assert st == 200 and lit(d, "classes/Sonde/kelvin.vi.json")["const"] is True, res
        projet = next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "DemoStatiques")
        sortes = {f"{c}:{m['name']}": (m.get("static"), m.get("const")) for c, ms in projet["members"].items() for m in ms if m["role"] == "method"}
        assert sortes == {"Convertisseur:vers_kelvin": (True, None), "Mesure:kelvin": (None, True), "Mesure:get_celsius": (None, True),
                          "Mesure:set_celsius": (None, None), "Journal:écrire": (None, None), "Sonde:kelvin": (None, True)}, sortes
        st, res = srv.post("/api/check", {"project": "DemoStatiques"})
        assert res["vis"]["Convertisseur:vers_kelvin"]["static"] is True and res["vis"]["Mesure:kelvin"]["const"] is True, res
        assert res["types"]["Convertisseur"]["final"] is True and res["types"]["Journal"]["singleton"] is True, res["types"]
    code, out = cli("check", d)
    assert code == 0, out


def test_formats_33_et_3(tmp_path):
    """Le format 33 : une méthode de classe ou constante, « Propriétés de la classe » ; sans eux, celui d'avant. Une méthode
    seulement : un constructeur perd « static » et « const ». types.json : le format 3 pour un attribut ou une constante de
    classe, une classe finale ou à instance unique ; le format 2 sinon, s'il a de l'héritage."""
    d = copie_exemple(tmp_path)
    with Server(workspace=str(tmp_path)) as srv:
        data = lit(d, "classes/Mesure/kelvin.vi.json")
        data.pop("const")
        st, res = srv.post("/api/vi/save", {"project": "DemoStatiques", "vi": "Mesure:kelvin", "data": data})
        assert st == 200 and lit(d, "classes/Mesure/kelvin.vi.json")["format"] == 29, res
        data = lit(d, "classes/Journal/Constructeur.vi.json")
        data.update(static=True, const=True)
        st, res = srv.post("/api/vi/save", {"project": "DemoStatiques", "vi": "Journal:Constructeur", "data": data})
        saved = lit(d, "classes/Journal/Constructeur.vi.json")
        assert st == 200 and "static" not in saved and "const" not in saved and saved["format"] == 28, res
        types = types_de(d)["types"]
        for t in types:
            t.pop("final", None)
            t.pop("singleton", None)
            for f in t["fields"]:
                f.pop("static", None)
                f.pop("const", None)
        types.append({"id": "t9", "kind": "class", "name": "Sonde", "description": "", "base": "Mesure", "fields": []})
        st, res = srv.post("/api/project/types", {"project": "DemoStatiques", "types": types})
        assert st == 200 and types_de(d)["format"] == 2, res
        types[0]["fields"][0]["const"] = True
        st, res = srv.post("/api/project/types", {"project": "DemoStatiques", "types": types})
        texte = open(os.path.join(d, "types.json"), encoding="utf-8").read()
        assert st == 200 and types_de(d)["format"] == 3 and '"access": "public", "const": true}' in texte, texte
