"""L'héritage (0.44) : une classe dérivée, sur plusieurs niveaux, ses méthodes virtuelles et virtuelles pures, les classes
abstraites, les interfaces, la portée protégée, « Méthode parente », et un objet dérivé accepté là où sa base est
attendue. Le code généré se compile sans avertissement, avec g++ et clang++."""
import json
import os
import shutil

import pytest

from harness import Server
from test_arrays import strict
from test_classes import cet_objet, entree, projet
from test_core import cli, node
from test_structures import generated
from test_variables import rd, var, wr
from test_web import Plan, lance, valeurs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoHeritage")


def membre(d, cls, nom, contenu, **reglages):
    """classes/<cls>/<nom>.vi.json, avec ses réglages tels qu'ils s'écrivent : role, access, virtual, pure."""
    nodes, wires, variables = contenu
    data = {"format": 30, "description": "", **reglages, "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}
    os.makedirs(os.path.join(d, "classes", cls), exist_ok=True)
    with open(os.path.join(d, "classes", cls, nom + ".vi.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def sortie(p, nom, typ, source):
    """Une sortie typée du diagramme, écrite par source."""
    vid = f"{p.prefixe}v{len(p.variables) + 1}"
    p.variables.append(var(vid, nom, typ, "out"))
    p.fil(source, (p.pose(wr(p.suivant(), vid, 0, 0)), "in"))


def copie_exemple(tmp_path):
    d = str(tmp_path / "DemoHeritage")
    shutil.copytree(EXEMPLE, d)
    return d


def lit(d, rel):
    with open(os.path.join(d, rel), encoding="utf-8") as f:
        return json.load(f)


def ecrit(d, rel, data):
    with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_heritage(tmp_path):
    """DemoHeritage : un voltmètre et un thermocouple, deux classes dérivées d'« Instrument », abstraite, passent par le
    même VI « Relever », qui attend un « Instrument » ; « Régler » attend une « Étalonnable », que le voltmètre implémente.
    Chacun mesure à sa façon ; les destructeurs de la chaîne s'exécutent, de la classe de l'objet à sa base."""
    d = copie_exemple(tmp_path)
    lignes, out = lance(d)
    assert lignes[:5] == ["instrument TC1", "instrument V1 (voltmètre, étalonnable)", "Instrument V1 rangé après 2 relevés",
                          "Thermocouple débranché", "Instrument TC1 rangé après 1 relevés"], out
    assert valeurs(lignes) == {"V1": "3", "V1 réglé": "3.25", "TC1": "19.6"}, out
    types = generated(d, "fl_types.h")
    assert "class Etalonnable {\npublic:\n    virtual ~Etalonnable() = default;\n    virtual void etalonner(double decalage) = 0;   //" in types, types
    assert "class Instrument : public flrt::Object {" in types and "class Voltmetre : public Instrument, public Etalonnable {" in types, types
    assert "protected:\n    virtual void mesurer(double brut, double& mesure) = 0;   //" in types   # protégée, virtuelle pure
    assert "    void mesurer(double brut, double& mesure) override;" in types
    assert "    virtual void decrire(std::string& texte);" in types and "    void decrire(std::string& texte) override;" in types
    assert types.index("class Etalonnable {") < types.index("class Instrument :") < types.index("class Voltmetre :")
    # Le constructeur de la base par « Méthode parente » ; un objet dérivé passé à sa base, sans marque.
    assert "    flt::Instrument::fl_construire(nom);" in generated(d, "cls_Voltmetre_fl_construire.cpp")
    assert "flrt::Ref<flt::Instrument>(" in generated(d, "vi_Main.cpp") and "flrt::Ref<flt::Etalonnable>(" in generated(d, "vi_Main.cpp")
    # Une méthode virtuelle pure, une méthode d'interface : rien à compiler.
    assert not os.path.exists(os.path.join(d, "build", "gen", "cls_Instrument_mesurer.cpp"))
    assert not os.path.exists(os.path.join(d, "build", "gen", "cls_Etalonnable_etalonner.cpp"))
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    strict(d)


# --- les erreurs ---------------------------------------------------------------------------------------------------

def _noeud(data, nid):
    return next(n for n in data["diagram"]["nodes"] if n["id"] == nid)


def _types(d, fn):
    data = lit(d, "types.json")
    fn(data["types"])
    ecrit(d, "types.json", data)


def _vi(d, rel, fn):
    data = lit(d, rel)
    fn(data)
    ecrit(d, rel, data)


def _ajoute(d, rel, nodes, wires=()):
    def f(data):
        data["diagram"]["nodes"].extend(nodes)
        data["diagram"]["wires"].extend(wires)
    _vi(d, rel, f)


def _sans_parent(d):
    def f(data):
        data["diagram"]["nodes"] = [n for n in data["diagram"]["nodes"] if n["id"] != "p1"]
        data["diagram"]["wires"] = [w for w in data["diagram"]["wires"] if "p1" not in (w["from"][0], w["to"][0])]
    _vi(d, "classes/Voltmètre/Constructeur.vi.json", f)


def _thermocouple_etalonne(d):
    def f(data):
        for w in data["diagram"]["wires"]:
            if w["to"] == ["s3", "v1"]:
                w["from"] = ["n2", "out"]
    _vi(d, "Main.vi.json", f)


ERREURS = [
    ("abstraite", lambda d: _vi(d, "Main.vi.json", lambda v: _noeud(v, "n2")["props"].update(type="Instrument")),
     "[Main / n2] : La classe « Instrument » est abstraite : « mesurer » est virtuelle pure, et rien ne la redéfinit."),
    ("interface", lambda d: _vi(d, "Main.vi.json", lambda v: _noeud(v, "n2")["props"].update(type="Étalonnable")),
     "[Main / n2] : « Étalonnable » est une interface : elle ne s'instancie pas. Instanciez une classe qui l'implémente."),
    ("thermocouple_abstrait", lambda d: os.remove(os.path.join(d, "classes", "Thermocouple", "mesurer.vi.json")),
     "La classe « Thermocouple » est abstraite : « mesurer » (de « Instrument ») est virtuelle pure, et rien ne la redéfinit."),
    ("protege_dehors", lambda d: _ajoute(d, "Main.vi.json", [node("u9", "objprop", 0, 0, type="Voltmètre", items=["t2/f1"])],
                                          [{"id": "z1", "from": ["n1", "out"], "to": ["u9", "o"]}]),
     "[Main / u9] : « nom » est un attribut protégé de la classe « Instrument » : hors de ses membres et de ceux des classes qui en dérivent"),
    ("methode_protegee_dehors", lambda d: _ajoute(d, "Main.vi.json", [node("i9", "invoke", 0, 0, type="Voltmètre", method="mesurer")],
                                                   [{"id": "z1", "from": ["n1", "out"], "to": ["i9", "o"]}]),
     "[Main / i9] : « mesurer » est une méthode protégée de la classe « Voltmètre »"),
    ("masque_non_virtuelle", lambda d: _vi(d, "classes/Instrument/décrire.vi.json", lambda v: v.pop("virtual")),
     "[Voltmètre:décrire] : « décrire » porte le nom d'une méthode de « Instrument » qui n'est pas virtuelle : elle la masquerait."),
    ("signature", lambda d: _vi(d, "classes/Thermocouple/mesurer.vi.json", lambda v: v["variables"][1].update(type="i32")),
     "[Thermocouple:mesurer] : « mesurer » redéfinit la méthode de même nom de « Instrument » : elle doit avoir les mêmes entrées et les mêmes sorties"),
    ("boucle", lambda d: _types(d, lambda ts: ts[1].update(base="Thermocouple")),
     ("héritent les unes des autres en boucle", "« Instrument »", "« Thermocouple »")),
    ("base_interface", lambda d: _types(d, lambda ts: ts[3].update(base="Étalonnable")),
     "La classe « Thermocouple » hérite de « Étalonnable », qui est une interface"),
    ("base_absente", lambda d: _types(d, lambda ts: ts[3].update(base="Sonde")),
     "La classe « Thermocouple » hérite de « Sonde », que le projet n'a pas."),
    ("interface_attribut", lambda d: _types(d, lambda ts: ts[0]["fields"].append({"id": "f1", "name": "x", "type": "f64"})),
     "L'interface « Étalonnable » a des attributs : une interface n'en a pas"),
    ("attribut_masque", lambda d: _types(d, lambda ts: ts[2]["fields"].append({"id": "f3", "name": "nom", "type": "string"})),
     "L'attribut « nom » de la classe « Voltmètre » porte le nom d'un attribut de « Instrument », dont elle hérite"),
    ("constructeur_sans_parent", _sans_parent,
     "[Voltmètre:Constructeur] : Le constructeur de « Voltmètre » doit exécuter celui de « Instrument », qui a des entrées"),
    ("deux_parents", lambda d: _ajoute(d, "classes/Voltmètre/Constructeur.vi.json", [node("p9", "parent", 0, 300)]),
     "Le constructeur de la classe de base s'exécute une seule fois : un seul « Méthode parente » dans ce diagramme, hors de toute structure."),
    ("parent_destructeur", lambda d: _ajoute(d, "classes/Thermocouple/Destructeur.vi.json", [node("p9", "parent", 0, 300)]),
     "[Thermocouple:Destructeur / p9] : Le destructeur de la classe de base s'exécute de lui-même, après celui-ci"),
    ("parent_sans_base", lambda d: _ajoute(d, "classes/Instrument/relever.vi.json", [node("p9", "parent", 0, 300)]),
     "[Instrument:relever / p9] : La classe « Instrument » n'hérite d'aucune classe : « Méthode parente » n'a rien à exécuter."),
    ("parent_pure", lambda d: _ajoute(d, "classes/Voltmètre/mesurer.vi.json", [node("p9", "parent", 0, 300)]),
     "[Voltmètre:mesurer / p9] : « mesurer » est virtuelle pure dans « Instrument » : elle n'a pas de code à exécuter."),
    ("parent_d_interface", lambda d: _ajoute(d, "classes/Voltmètre/étalonner.vi.json", [node("p9", "parent", 0, 300)]),
     "[Voltmètre:étalonner / p9] : « étalonner » est déclarée par l'interface « Étalonnable » : elle n'y a pas de code"),
    ("pas_etalonnable", _thermocouple_etalonne,
     "[Main / s3] : Types incompatibles sur l'entrée « appareil » du sous-VI « Régler » : attendu objet « Étalonnable », reçu objet « Thermocouple »."),
    ("interface_privee", lambda d: _vi(d, "classes/Étalonnable/étalonner.vi.json", lambda v: v.update(access="private")),
     "[Étalonnable:étalonner] : Les méthodes d'une interface sont publiques"),
    ("interface_deja_heritee", lambda d: _types(d, lambda ts: ts[1].update(interfaces=["Étalonnable"])),
     "La classe « Voltmètre » implémente « Étalonnable », que sa classe de base « Instrument » implémente déjà : elle l'implémente par elle."),
]


@pytest.mark.parametrize("cas", ERREURS, ids=[c[0] for c in ERREURS])
def test_erreurs_de_l_heritage(tmp_path, cas):
    """Chaque règle de l'héritage, enfreinte une à une sur DemoHeritage, est dite par la vérification du projet. Un message
    en plusieurs morceaux : tous sur une même ligne."""
    _, change, message = cas
    d = copie_exemple(tmp_path)
    change(d)
    code, out = cli("check", d)
    parts = message if isinstance(message, tuple) else (message,)
    assert code != 0 and any(all(p in line for p in parts) for line in out.splitlines()), out


# --- trois niveaux --------------------------------------------------------------------------------------------------

def _dire(cls, base_dit):
    """« dire » : le texte de la base (« Méthode parente »), puis le nom de la classe ; « A » seule n'a pas de base."""
    p = Plan("d")
    texte = (p.bloc("parent"), "dv1") if base_dit else None
    p.variables.append(var("dv1", "texte", "string", "out"))
    source = (p.bloc("str.concat", a=texte, b=cls), "out") if texte else p.k(cls)
    p.fil(source, (p.pose(wr(p.suivant(), "dv1", 0, 0)), "in"))
    return p.vi()


def _fin(cls):
    p = Plan("f")
    p.affiche(p.k("fin " + cls))
    return p.vi()


def test_trois_niveaux(tmp_path):
    """A ← B ← C. « Instancier » C prend le constructeur de A, le plus proche qui en ait un, et ses entrées. « dire »,
    redéfinie à chaque niveau, appelle celle de sa base : appelée par un VI qui ne connaît que A, elle rend « ABC ». Une
    variable de type A garde l'objet C ; « Sélectionner » entre un B et un C rend un B. Quand l'objet disparaît, les
    destructeurs de la chaîne s'exécutent, de B (C n'en a pas) à A."""
    a = {"id": "t1", "kind": "class", "name": "A", "fields": [{"id": "f1", "name": "nom", "type": "string", "access": "protected"}]}
    b = {"id": "t2", "kind": "class", "name": "B", "base": "A", "fields": []}
    c = {"id": "t3", "kind": "class", "name": "C", "base": "B", "fields": []}
    ctor = Plan("c")
    nom = entree(ctor, "nom", "string")
    ctor.bloc("objprop", {"type": "A", "items": ["=f1"]}, o=(cet_objet(ctor, "A"), "out"), **{"=f1": nom})
    # Le nom, protégé dans A, se lit dans un membre de C, sur « Cet objet » : un attribut hérité, « t1/f1 ».
    nomme = Plan("n")
    u = nomme.bloc("objprop", {"type": "C", "items": ["t1/f1"]}, o=(cet_objet(nomme, "C"), "out"))
    sortie(nomme, "nom", "string", (u, "t1/f1"))
    parle = Plan("p")
    parle.variables.append(var("pv1", "objet", "A", "in"))
    i = parle.bloc("invoke", {"type": "A", "method": "dire"}, o=(parle.pose(rd(parle.suivant(), "pv1", 0, 0)), "out"))
    sortie(parle, "texte", "string", (i, "dv1"))
    main = Plan()
    objet = (main.bloc("new", {"type": "C"}, cv1="trois"), "out")
    autre = (main.bloc("new", {"type": "B"}, cv1="deux"), "out")
    main.sortie("par A", (main.bloc("subvi", {"vi": "Parle"}, pv1=objet), "pv2"))
    main.fil(objet, (main.pose(wr(main.suivant(), "mv9", 0, 0)), "in"))
    lu = (main.pose(rd(main.suivant(), "mv9", 0, 0)), "out")
    main.sortie("par la variable", (main.bloc("invoke", {"type": "A", "method": "dire"}, o=lu), "dv1"))
    choisi = main.bloc("cmp.select", s=True, t=autre, f=objet)
    main.sortie("choisi", (main.bloc("invoke", {"type": "B", "method": "dire"}, o=(choisi, "out")), "dv1"))
    main.sortie("nom", (main.bloc("invoke", {"type": "C", "method": "nommer"}, o=objet), "nv1"))
    nodes, wires, variables = main.vi()
    variables.append(var("mv9", "gardé", "A"))
    d = projet(tmp_path, {"Main": (nodes, wires, variables), "Parle": parle.vi()}, [a, b, c])
    membre(d, "A", "Constructeur", ctor.vi(), role="constructor")
    membre(d, "A", "Destructeur", _fin("A"), role="destructor")
    membre(d, "A", "dire", _dire("A", False), virtual=True)
    membre(d, "B", "dire", _dire("B", True))
    membre(d, "B", "Destructeur", _fin("B"), role="destructor")
    membre(d, "C", "dire", _dire("C", True))
    membre(d, "C", "nommer", nomme.vi())
    lignes, out = lance(d)
    assert valeurs(lignes) == {"par A": "ABC", "par la variable": "ABC", "choisi": "AB", "nom": "trois"}, out
    assert [l for l in lignes if l.startswith("fin")] == ["fin B", "fin A", "fin B", "fin A"], out
    types = generated(d, "fl_types.h")
    assert "class B : public A {" in types and "class C : public B {" in types, types
    assert "flt::B::fl_fermer();" not in generated(d, "cls_B_fl_detruire.cpp") and "flt::A::fl_fermer();" in generated(d, "cls_B_fl_detruire.cpp")
    strict(d)


# --- interfaces ----------------------------------------------------------------------------------------------------

def test_interface_et_detruire(tmp_path):
    """Une classe qui implémente deux interfaces va là où l'une ou l'autre est attendue. « Détruire » sur une référence
    à une interface exécute le destructeur de la classe de l'objet."""
    i1 = {"id": "t1", "kind": "class", "name": "Doubleur", "interface": True, "fields": []}
    i2 = {"id": "t2", "kind": "class", "name": "Nommé", "interface": True, "fields": []}
    k = {"id": "t3", "kind": "class", "name": "Machine", "interfaces": ["Doubleur", "Nommé"], "fields": []}
    sig = Plan("s")
    sig.pose(rd(sig.suivant(), "sv1", 0, 0))
    sig.variables.append(var("sv1", "x", "f64", "in"))
    sig.variables.append(var("sv2", "y", "f64", "out"))
    doubler = Plan("m")
    x = entree(doubler, "x", "f64")
    sortie(doubler, "y", "f64", (doubler.bloc("num.mul", x=x, y=2.0), "out"))
    nom_sig = Plan("q")
    nom_sig.variables.append(var("qv1", "nom", "string", "out"))
    nom = Plan("r")
    sortie(nom, "nom", "string", nom.k("machine"))
    appel = Plan("a")
    appel.variables.append(var("av1", "objet", "Doubleur", "in"))
    o = (appel.pose(rd(appel.suivant(), "av1", 0, 0)), "out")
    j = appel.bloc("invoke", {"type": "Doubleur", "method": "doubler"}, o=o, sv1=21.0)   # les broches de la méthode de l'interface
    sortie(appel, "y", "f64", (j, "sv2"))
    appel.bloc("delete", {"type": "Doubleur"}, o=(j, "out"))
    main = Plan()
    m = (main.bloc("new", {"type": "Machine"}), "out")
    main.sortie("y", (main.bloc("subvi", {"vi": "Appel"}, av1=m), "av2"))
    main.affiche(main.k("après"))
    d = projet(tmp_path, {"Main": main.vi(), "Appel": appel.vi()}, [i1, i2, k])
    membre(d, "Doubleur", "doubler", sig.vi())
    membre(d, "Nommé", "nom", nom_sig.vi())
    membre(d, "Machine", "doubler", doubler.vi())
    membre(d, "Machine", "nom", nom.vi())
    membre(d, "Machine", "Destructeur", _fin("Machine"), role="destructor")
    lignes, out = lance(d)
    assert lignes[:2] == ["fin Machine", "après"] and valeurs(lignes) == {"y": "42"}, out
    assert "class Machine : public flrt::Object, public Doubleur, public Nomme {" in generated(d, "fl_types.h")
    strict(d)


# --- par l'éditeur : redéfinir, renommer -------------------------------------------------------------------------------

def test_redefinir_et_renommer():
    """« Redéfinir » crée une méthode de même nom, aux mêmes entrées et sorties, qui exécute celle de la base par « Méthode
    parente » ; une deuxième fois, elle existe déjà. Renommer la méthode de la base emmène ses redéfinitions et les nœuds
    qui l'appellent, sur un objet de toute classe qui en hérite. Renommer la classe de base, la base des autres la suit."""
    with Server() as srv:
        st, res = srv.post("/api/class/override", {"project": "DemoHeritage", "cls": "Thermocouple", "method": "décrire"})
        assert st == 200 and res["name"] == "décrire", res
        d = os.path.join(srv.workspace, "DemoHeritage")
        cree = lit(d, "classes/Thermocouple/décrire.vi.json")
        assert cree["format"] == 30 and [v["id"] for v in cree["variables"]] == ["v1"] and cree["variables"][0]["type"] == "string"
        assert {n["type"] for n in cree["diagram"]["nodes"]} == {"parent", "var"}
        assert [w["from"] + w["to"] for w in cree["diagram"]["wires"]] == [["p1", "v1", "o1", "in"]]
        st, res = srv.post("/api/class/override", {"project": "DemoHeritage", "cls": "Thermocouple", "method": "décrire"})
        assert st == 400 and "a déjà un membre « décrire »" in res["error"], res
        st, res = srv.post("/api/class/override", {"project": "DemoHeritage", "cls": "Thermocouple", "method": "peser"})
        assert st == 400 and "n'hérite d'aucune méthode « peser »" in res["error"], res
        # Renommer « décrire » d'« Instrument » : ses deux redéfinitions la suivent, les appels aussi.
        st, res = srv.post("/api/vi/rename", {"project": "DemoHeritage", "vi": "Instrument:décrire", "newName": "Instrument:présenter"})
        assert st == 200 and res["moved"] == {"Thermocouple:décrire": "Thermocouple:présenter", "Voltmètre:décrire": "Voltmètre:présenter"}, res
        assert os.path.exists(os.path.join(d, "classes", "Voltmètre", "présenter.vi.json"))
        main = lit(d, "Main.vi.json")
        assert {n["id"]: n["props"]["method"] for n in main["diagram"]["nodes"] if n["type"] == "invoke"} == {"i1": "présenter", "i2": "présenter"}
        # Renommer « Instrument » : la base des deux autres classes suit.
        st, types = srv.get("/api/state")
        liste = next(p for p in types["projects"] if p["name"] == "DemoHeritage")["types"]
        for t in liste:
            if t["name"] == "Instrument":
                t["name"] = "Appareil"
        st, res = srv.post("/api/project/types", {"project": "DemoHeritage", "types": liste})
        assert st == 200, res
        ecrits = lit(d, "types.json")
        assert ecrits["format"] == 2 and [t.get("base") for t in ecrits["types"]] == [None, None, "Appareil", "Appareil"], ecrits
        code, out = cli("run", d)
        assert code == 0 and "instrument TC1" in out and "V1 réglé = 3.25" in out, out
