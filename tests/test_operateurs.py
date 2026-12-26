"""Les opérateurs des classes (0.46) : une méthode qui porte « operator » (+, -, *, /, == ou <) définit cet opérateur pour
les objets de sa classe. « Additionner », « Soustraire », « Multiplier », « Diviser », « Égal ? » et « Inférieur ? »
l'appliquent quand leur entrée x reçoit un tel objet ; « Différent ? » par ==, « Supérieur ? », « Inférieur ou égal ? » et
« Supérieur ou égal ? » par <. Le C++ généré a de vrais opérateurs, qui rendent leur résultat, et se compile sans
avertissement avec g++ et clang++. Ce que la vérification refuse ; l'API (« Ajouter un opérateur », surcharge, copie,
redéfinition) ; le format 32.

    python3 -m pytest tests/test_operateurs.py
"""
import json
import os
import shutil

import pytest

from harness import Server
from test_arrays import strict
from test_core import cli
from test_structures import generated
from test_web import lance, valeurs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoOperateurs")


def copie_exemple(tmp_path):
    d = str(tmp_path / "DemoOperateurs")
    shutil.copytree(EXEMPLE, d)
    return d


def lit(d, rel):
    with open(os.path.join(d, rel), encoding="utf-8") as f:
        return json.load(f)


def ecrit(d, rel, data):
    os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
    with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


class D:
    """Un diagramme : des nœuds aux identifiants donnés ou numérotés, des fils numérotés, ses variables."""

    def __init__(self):
        self.nodes, self.wires, self.variables = [], [], []

    def n(self, typ, nid=None, **props):
        nid = nid or f"n{len(self.nodes) + 1}"
        node = {"id": nid, "type": typ, "x": 40 + 130 * (len(self.nodes) % 8), "y": 40 + 60 * (len(self.nodes) // 8)}
        if props:
            node["props"] = props
        self.nodes.append(node)
        return nid

    def w(self, source, cible):
        self.wires.append({"id": f"w{len(self.wires) + 1}", "from": list(source), "to": list(cible)})

    def k(self, valeur):
        """Une constante : un nombre réel, ou une chaîne."""
        return (self.n("const.string" if isinstance(valeur, str) else "const.f64", value=valeur), "out")

    def bloc(self, typ, props=None, **pins):
        nid = self.n(typ, **(props or {}))
        for pin, source in pins.items():
            self.w(source if isinstance(source, tuple) else self.k(source), (nid, pin))
        return nid

    def var(self, vid, nom, typ, portee, defaut=None):
        v = {"id": vid, "name": nom, "type": typ, "scope": portee}
        if defaut is not None:
            v["default"] = defaut
        self.variables.append(v)

    def lis(self, vid):
        return (self.n("var", var=vid, access="read"), "out")

    def ecris(self, vid, source):
        self.w(source, (self.n("var", var=vid, access="write"), "in"))

    def sortie(self, nom, typ, source):
        """Une sortie du VI : le programme l'affiche à la fin, « nom = valeur »."""
        vid = f"v{len(self.variables) + 1}"
        self.var(vid, nom, typ, "out")
        self.ecris(vid, source)

    def vi(self, description="", **reglages):
        return {"format": 32, "description": description, **reglages, "variables": self.variables,
                "diagram": {"nodes": self.nodes, "wires": self.wires}}


def vecteur(d, x, y, cls="Vecteur"):
    """Un objet neuf, par le constructeur de sa classe : ses coordonnées."""
    return (d.bloc("new", {"type": cls}, v1=x, v2=y), "out")


def coordonnees(d, objet, cls="Vecteur", champs=("f1", "f2")):
    """« Propriétés », qui lit x et y d'un objet."""
    u = d.n("objprop", type=cls, items=list(champs))
    d.w(objet, (u, "o"))
    return [(u, c) for c in champs]


def neuf(d, cls, x, y, champs=("=f1", "=f2")):
    """Un objet neuf de la classe cls, ses coordonnées écrites par « Propriétés » : la sortie de celui-ci."""
    n = d.n("new", type=cls)
    b = d.n("objprop", type=cls, items=list(champs))
    d.w((n, "out"), (b, "o"))
    d.w(x, (b, champs[0]))
    d.w(y, (b, champs[1]))
    return (b, "out")


def projet(tmp_path, types, vis, main="Main"):
    """Un projet : ses types (une classe a « id », « name », « fields »…) et ses VI, par chemin relatif sans extension."""
    d = str(tmp_path / "P")
    ecrit(d, "project.json", {"format": 1, "name": "P", "type": "exe", "main": main})
    herite = any(t.get("base") or t.get("interfaces") or t.get("interface") for t in types)
    ecrit(d, "types.json", {"format": 2 if herite else 1, "types": [{"kind": "class", "description": "", "fields": [], **t} for t in types]})
    for rel, data in vis.items():
        ecrit(d, rel + ".vi.json", data)
    return d


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_operateurs(tmp_path):
    """DemoOperateurs : la classe Vecteur et ses opérateurs +, -, * (par un nombre, et par un vecteur : le produit scalaire),
    == et < ; « Supérieur ? » passe par <. Le C++ : de vrais opérateurs, déclarés dans la classe, qui rendent leur résultat,
    appelés sur l'objet de gauche, que l'appel tient."""
    d = copie_exemple(tmp_path)
    code, out = cli("check", d)
    assert code == 0 and "9 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes[:3] == ["a + b = (4 ; 6)", "b - a = (2 ; 2)", "a × 2,5 = (2.5 ; 5)"], out
    assert valeurs(lignes[3:]) == {"produit scalaire a · b": "11", "a égal à b": "false", "a égal à sa copie": "true", "a plus court que b": "true",
                                   "a plus long que b": "false"}, out
    t = generated(d, "fl_types.h")
    for decl in ("    flrt::Ref<flt::Vecteur> operator+(const flrt::Ref<flt::Vecteur>& autre);   // « Additionner » : La somme de deux vecteurs.",
                 "    flrt::Ref<flt::Vecteur> operator-(const flrt::Ref<flt::Vecteur>& autre);   // « Soustraire »",
                 "    flrt::Ref<flt::Vecteur> operator*(double k);   // « Multiplier »",
                 "    double operator*(const flrt::Ref<flt::Vecteur>& autre);   // « Multiplier (2) »",
                 "    bool operator==(const flrt::Ref<flt::Vecteur>& autre);   // « Égal »",
                 "    bool operator<(const flrt::Ref<flt::Vecteur>& autre);   // « Inférieur »"):
        assert decl in t, t
    main = generated(d)
    for call in ('const flrt::Ref<flt::Vecteur> add_a1 = (*flrt::use(vecteur_n1, "VI « Main », bloc a1")) + vecteur_n2;',
                 'const flrt::Ref<flt::Vecteur> sub_a2 = (*flrt::use(vecteur_n2, "VI « Main », bloc a2")) - vecteur_n1;',
                 'const flrt::Ref<flt::Vecteur> mul_a3 = (*flrt::use(vecteur_n1, "VI « Main », bloc a3")) * 2.5;',
                 'const double mul_m1 = (*flrt::use(vecteur_n1, "VI « Main », bloc m1")) * vecteur_n2;',
                 'const bool eq_e2 = (*flrt::use(vecteur_n1, "VI « Main », bloc e2")) == vecteur_n3;',
                 'const bool gt_c4 = (*flrt::use(vecteur_n2, "VI « Main », bloc c4")) < vecteur_n1;'):
        assert call in main, main
    plus = generated(d, "cls_Vecteur_operateur_plus.cpp")
    assert ("flrt::Ref<flt::Vecteur> flt::Vecteur::operator+(const flrt::Ref<flt::Vecteur>& autre)\n{\n    // Son résultat, que rend l'opérateur\n"
            "    flrt::Ref<flt::Vecteur> resultat;\n") in plus, plus
    assert plus.rstrip().endswith("    return resultat;\n}"), plus
    assert "double flt::Vecteur::operator*(const flrt::Ref<flt::Vecteur>& autre)" in generated(d, "cls_Vecteur_operateur_fois_2.cpp")
    strict(d)


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """Les VI de l'exemple portent le format que l'outil écrirait : enregistrés tels quels, aucun ne change de numéro, et
    chaque opérateur garde son symbole."""
    d = copie_exemple(tmp_path)
    fichiers = []
    for racine, _, noms in os.walk(d):
        fichiers += [os.path.relpath(os.path.join(racine, n), d) for n in noms if n.endswith(".vi.json")]
    assert len(fichiers) == 9
    with Server(workspace=str(tmp_path)) as srv:
        for rel in fichiers:
            avant = lit(d, rel)
            parts = rel[:-len(".vi.json")].split(os.sep)
            cle = f"{parts[1]}:{parts[2]}" if parts[0] == "classes" else parts[0]
            st, res = srv.post("/api/vi/save", {"project": "DemoOperateurs", "vi": cle, "data": avant})
            assert st == 200, res
            assert lit(d, rel)["format"] == avant["format"], rel
            assert lit(d, rel).get("operator") == avant.get("operator"), rel
    assert sorted(lit(d, f"classes/Vecteur/{n}.vi.json")["operator"] for n in ("Additionner", "Soustraire", "Multiplier", "Multiplier (2)", "Égal", "Inférieur")) == \
        sorted(["+", "-", "*", "*", "==", "<"])


# --- les comparaisons --------------------------------------------------------------------------------------------

def test_les_six_comparaisons(tmp_path):
    """« Égal ? » et « Inférieur ? » appliquent == et < ; « Différent ? » nie == ; « Supérieur ? » est y < x, « Inférieur ou
    égal ? » non (y < x), « Supérieur ou égal ? » non (x < y) : sur a, b, et sur a et sa copie."""
    d = copie_exemple(tmp_path)
    m = D()
    a, b, c = vecteur(m, 1, 2), vecteur(m, 3, 4), vecteur(m, 1, 2)
    attendu = {}
    for (gauche, droite, nom), vrais in (((a, b, "a, b"), {"ne", "lt", "le"}), ((b, a, "b, a"), {"ne", "gt", "ge"}), ((a, c, "a, copie"), {"eq", "le", "ge"})):
        for blk in ("eq", "ne", "lt", "gt", "le", "ge"):
            m.sortie(f"{blk} {nom}", "bool", (m.bloc("cmp." + blk, x=gauche, y=droite), "out"))
            attendu[f"{blk} {nom}"] = "true" if blk in vrais else "false"
    ecrit(d, "Main.vi.json", m.vi())
    lignes, out = lance(d)
    assert valeurs(lignes) == attendu, out
    main = generated(d)
    assert main.count("== vecteur_") == 6 and main.count("!((*flrt::use(") == 9, main
    strict(d)


def test_egal_sans_operateur_compare_les_references(tmp_path):
    """Sans opérateur ==, « Égal ? » et « Différent ? » disent si deux fils désignent le même objet, comme depuis la 0.41 :
    a et sa copie, deux objets, ne sont pas égaux."""
    d = copie_exemple(tmp_path)
    os.remove(os.path.join(d, "classes", "Vecteur", "Égal.vi.json"))
    m = D()
    a, c = vecteur(m, 1, 2), vecteur(m, 1, 2)
    m.sortie("a égal à a", "bool", (m.bloc("cmp.eq", x=a, y=a), "out"))
    m.sortie("a égal à sa copie", "bool", (m.bloc("cmp.eq", x=a, y=c), "out"))
    m.sortie("a différent de sa copie", "bool", (m.bloc("cmp.ne", x=a, y=c), "out"))
    ecrit(d, "Main.vi.json", m.vi())
    lignes, out = lance(d)
    assert valeurs(lignes) == {"a égal à a": "true", "a égal à sa copie": "false", "a différent de sa copie": "true"}, out
    assert "use(" not in generated(d), generated(d)


def test_inferieur_sans_operateur(tmp_path):
    """Sans opérateur <, « Inférieur ? » et les comparaisons qui passent par lui sont refusées sur des objets (avant la 0.46,
    le C++ généré ne se compilait pas)."""
    d = copie_exemple(tmp_path)
    os.remove(os.path.join(d, "classes", "Vecteur", "Inférieur.vi.json"))
    code, out = cli("check", d)
    assert code != 0, out
    for bloc, nom in (("c3", "Inférieur ?"), ("c4", "Supérieur ?")):
        assert (f"[Main / {bloc}] : La classe « Vecteur » n'a pas d'opérateur < : « {nom} » ne s'applique pas à ses objets. Ajoutez-le sur sa "
                "carte, page des types (« Ajouter un opérateur »).") in out, out


def test_de_proche_en_proche(tmp_path):
    """« Additionner » à trois entrées : (a + b) + a, l'opérateur appliqué deux fois. Le résultat d'une étape qui n'est pas un
    objet arrête la chaîne : a · b × 2 est refusé."""
    d = copie_exemple(tmp_path)
    m = D()
    a, b = vecteur(m, 1, 2), vecteur(m, 3, 4)
    s = m.bloc("num.add", {"repeat": 2}, x=a, y=b, y2=a)
    x, y = coordonnees(m, (s, "out"))
    m.sortie("x", "f64", x)
    m.sortie("y", "f64", y)
    ecrit(d, "Main.vi.json", m.vi())
    lignes, out = lance(d)
    assert valeurs(lignes) == {"x": "5", "y": "8"}, out
    main = generated(d)
    assert ("const flrt::Ref<flt::Vecteur> add_n7_1 = (*flrt::use(vecteur_n1, \"VI « Main », bloc n7\")) + vecteur_n4;" in main and
            "const flrt::Ref<flt::Vecteur> add_n7 = (*flrt::use(add_n7_1, \"VI « Main », bloc n7\")) + vecteur_n1;" in main), main
    strict(d)
    m = D()
    a, b = vecteur(m, 1, 2), vecteur(m, 3, 4)
    m.sortie("r", "f64", (m.bloc("num.mul", {"repeat": 2}, x=a, y=b, y2=2.0), "out"))
    ecrit(d, "Main.vi.json", m.vi())
    code, out = cli("check", d)
    assert ("« Multiplier » sur des objets : ce que donnent ses entrées jusqu'à « y2 » est de type flottant (DBL), pas un objet ; son opérateur * "
            "ne s'applique pas.") in out, out


# --- l'héritage ----------------------------------------------------------------------------------------------------

def operateur_somme(cls, entree="Vecteur", sortie="Vecteur", champs=("f1", "f2")):
    """+ : (x1 + x2, y1 + y2), dans un objet neuf de la classe sortie ; champs : ceux de x et y dans cls."""
    m = D()
    m.var("v1", "autre", entree, "in")
    m.var("v2", "résultat", sortie, "out")
    gx, gy = coordonnees(m, (m.n("self", type=cls), "out"), cls, champs)
    dx, dy = coordonnees(m, m.lis("v1"), entree, champs if entree == cls else ("f1", "f2"))
    m.ecris("v2", neuf(m, sortie, (m.bloc("num.add", x=gx, y=dx), "out"), (m.bloc("num.add", x=gy, y=dy), "out"),
                       tuple("=" + c for c in (champs if sortie == cls else ("f1", "f2")))))
    return m


def mesure(d, valeur):
    """Un objet « Mesure » neuf, de cette valeur."""
    n = d.n("new", type="Mesure")
    b = d.bloc("objprop", {"type": "Mesure", "items": ["=f1"]}, o=(n, "out"), **{"=f1": valeur})
    return (b, "out")


def test_heritage_interface_et_methode_parente(tmp_path):
    """Une interface déclare < (virtuel pur) ; une classe l'implémente, et le redéfinit. Une classe dérivée hérite du + de
    sa base, et lui ajoute une surcharge pour un nombre : le C++ garde visible celle de la base (« using »). Une autre la
    redéfinit (il est virtuel) et exécute celle de la base par « Méthode parente »."""
    types = [
        {"id": "t1", "name": "Comparable", "interface": True},
        {"id": "t2", "name": "Mesure", "interfaces": ["Comparable"], "fields": [{"id": "f1", "name": "valeur", "type": "f64", "access": "public"}]},
        {"id": "t3", "name": "Vecteur", "fields": [{"id": "f1", "name": "x", "type": "f64", "access": "public"},
                                                   {"id": "f2", "name": "y", "type": "f64", "access": "public"}]},
        {"id": "t4", "name": "Plus", "base": "Vecteur"},
        {"id": "t5", "name": "Trace", "base": "Vecteur"},
    ]
    vis = {}
    # Comparable : valeur et <, virtuels purs ; Mesure les définit.
    m = D()
    m.var("v1", "v", "f64", "out", 0)
    vis["classes/Comparable/valeur"] = m.vi(pure=True)
    m = D()
    m.var("v1", "autre", "Comparable", "in")
    m.var("v2", "résultat", "bool", "out", False)
    vis["classes/Comparable/Inférieur"] = m.vi(pure=True, operator="<")
    m = D()
    m.var("v1", "v", "f64", "out", 0)
    (valeur,) = coordonnees(m, (m.n("self", type="Mesure"), "out"), "Mesure", ("f1",))
    m.ecris("v1", valeur)
    vis["classes/Mesure/valeur"] = m.vi()
    m = D()
    m.var("v1", "autre", "Comparable", "in")
    m.var("v2", "résultat", "bool", "out", False)
    (mienne,) = coordonnees(m, (m.n("self", type="Mesure"), "out"), "Mesure", ("f1",))
    sienne = m.bloc("invoke", {"type": "Comparable", "method": "valeur"}, o=m.lis("v1"))
    m.ecris("v2", (m.bloc("cmp.lt", x=mienne, y=(sienne, "v1")), "out"))
    vis["classes/Mesure/Inférieur"] = m.vi(operator="<")
    # Vecteur : + virtuel ; Plus lui ajoute + (f64) ; Trace le redéfinit, et dit son nom.
    vis["classes/Vecteur/Additionner"] = operateur_somme("Vecteur").vi(operator="+", virtual=True)
    m = D()
    m.var("v1", "k", "f64", "in", 0)
    m.var("v2", "résultat", "Plus", "out")
    x, y = coordonnees(m, (m.n("self", type="Plus"), "out"), "Plus", ("t3/f1", "t3/f2"))
    m.ecris("v2", neuf(m, "Plus", (m.bloc("num.add", x=x, y=m.lis("v1")), "out"), (m.bloc("num.add", x=y, y=m.lis("v1")), "out"), ("=t3/f1", "=t3/f2")))
    vis["classes/Plus/Additionner (2)"] = m.vi(operator="+")
    m = D()
    m.var("v1", "autre", "Vecteur", "in")
    m.var("v2", "résultat", "Vecteur", "out")
    p = m.bloc("parent", v1=m.lis("v1"))
    m.ecris("v2", (p, "v2"))
    m.bloc("console.print", x="+ de Trace")
    vis["classes/Trace/Additionner"] = m.vi(operator="+")
    # Main
    m = D()
    m1, m2 = mesure(m, 3.0), mesure(m, 5.0)
    m.sortie("m1 < m2", "bool", (m.bloc("cmp.lt", x=m1, y=m2), "out"))
    m.sortie("m1 >= m2", "bool", (m.bloc("cmp.ge", x=m1, y=m2), "out"))
    p = neuf(m, "Plus", m.k(1.0), m.k(2.0), ("=t3/f1", "=t3/f2"))
    x, y = coordonnees(m, (m.bloc("num.add", x=p, y=p), "out"))
    m.sortie("p + p", "f64", x)
    x, y = coordonnees(m, (m.bloc("num.add", x=p, y=10.0), "out"), "Plus", ("t3/f1", "t3/f2"))
    m.sortie("p + 10", "f64", y)
    t = neuf(m, "Trace", m.k(1.0), m.k(1.0), ("=t3/f1", "=t3/f2"))
    x, y = coordonnees(m, (m.bloc("num.add", x=t, y=t), "out"))
    m.sortie("t + t", "f64", y)
    vis["Main"] = m.vi()
    d = projet(tmp_path, types, vis)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    lignes, out = lance(d)
    assert "+ de Trace" in lignes, out
    assert valeurs(lignes) == {"m1 < m2": "true", "m1 >= m2": "false", "p + p": "2", "p + 10": "12", "t + t": "2"}, out
    t = generated(d, "fl_types.h")
    assert "    virtual bool operator<(const flrt::Ref<flt::Comparable>& autre) = 0;   // « Inférieur »" in t, t
    assert "    bool operator<(const flrt::Ref<flt::Comparable>& autre) override;   // « Inférieur »" in t, t
    assert "    virtual flrt::Ref<flt::Vecteur> operator+(const flrt::Ref<flt::Vecteur>& autre);   // « Additionner »" in t, t
    assert ("class Plus : public Vecteur {\npublic:\n    static constexpr const char* fl_name = \"Plus\";\n"
            "    using Vecteur::operator+;   // les surcharges de « opérateur + » héritées de « Vecteur »\n"
            "    flrt::Ref<flt::Plus> operator+(double k);   // « Additionner (2) »") in t, t
    assert "    flrt::Ref<flt::Vecteur> operator+(const flrt::Ref<flt::Vecteur>& autre) override;   // « Additionner »" in t, t
    assert "const flrt::Ref<flt::Vecteur> parent_n2_resultat = flt::Vecteur::operator+(autre);" in generated(d, "cls_Trace_operateur_plus.cpp")
    strict(d)


# --- ce que la vérification refuse ---------------------------------------------------------------------------------

def change_membre(rel, change):
    def f(d):
        data = lit(d, f"classes/Vecteur/{rel}.vi.json")
        change(data)
        ecrit(d, f"classes/Vecteur/{rel}.vi.json", data)
    return f


def bloc_de_main(typ, x, y, **props):
    """Un bloc de plus dans Main, sur deux sorties de ses nœuds (ou une constante)."""
    def f(d):
        data = lit(d, "Main.vi.json")
        nodes, wires = data["diagram"]["nodes"], data["diagram"]["wires"]
        sources = []
        for k, s in enumerate((x, y)):
            if not isinstance(s, tuple):
                nodes.append({"id": f"zk{k}", "type": "const.f64", "x": 900, "y": 900 + 40 * k, "props": {"value": s}})
                s = (f"zk{k}", "out")
            sources.append(s)
        nodes.append({"id": "zz", "type": typ, "x": 1000, "y": 900, **({"props": props} if props else {})})
        wires += [{"id": "wz1", "from": list(sources[0]), "to": ["zz", "x"]}, {"id": "wz2", "from": list(sources[1]), "to": ["zz", "y"]}]
        ecrit(d, "Main.vi.json", data)
    return f


def recursion(data):
    data["diagram"]["nodes"].append({"id": "zz", "type": "num.add", "x": 900, "y": 900})
    data["diagram"]["wires"] += [{"id": "wz1", "from": ["s1", "out"], "to": ["zz", "x"]}, {"id": "wz2", "from": ["r1", "out"], "to": ["zz", "y"]}]


def ambigu(d):
    """Deux surcharges de * pour un nombre, en I64 et en DBL : un I32 ne choisit pas."""
    data = lit(d, "classes/Vecteur/Multiplier.vi.json")
    data["variables"][0]["type"] = "i64"
    ecrit(d, "classes/Vecteur/Multiplier (3).vi.json", data)
    data = lit(d, "Main.vi.json")
    data["diagram"]["nodes"] += [{"id": "zk", "type": "const.i32", "x": 900, "y": 900, "props": {"value": 2}},
                                 {"id": "zz", "type": "num.mul", "x": 1000, "y": 900}]
    data["diagram"]["wires"] += [{"id": "wz1", "from": ["n1", "out"], "to": ["zz", "x"]}, {"id": "wz2", "from": ["zk", "out"], "to": ["zz", "y"]}]
    ecrit(d, "Main.vi.json", data)


def nom_reserve(d):
    """Une méthode ordinaire nommée comme la fonction d'un opérateur."""
    data = lit(d, "classes/Vecteur/texte.vi.json")
    ecrit(d, "classes/Vecteur/opérateur +.vi.json", data)


REGLES = [
    ("deux_entrees", change_membre("Additionner", lambda v: v["variables"].append({"id": "v9", "name": "encore", "type": "f64", "scope": "in"})),
     "[Vecteur:Additionner] : « Additionner » définit l'opérateur + de « Vecteur » : un opérateur a une seule entrée, ce qui est à droite de l'opérateur "
     "(y dans x + y) ; il en a 2. L'objet de gauche est « Cet objet »."),
    ("deux_sorties", change_membre("Égal", lambda v: v["variables"].append({"id": "v9", "name": "encore", "type": "f64", "scope": "out"})),
     "[Vecteur:Égal] : « Égal » définit l'opérateur == de « Vecteur » : un opérateur a une seule sortie, son résultat ; il en a 2."),
    ("entree_et_sortie", change_membre("Soustraire", lambda v: v["variables"][0].update(scope="inout")),
     "[Vecteur:Soustraire] : « Soustraire » définit l'opérateur - de « Vecteur » : un opérateur ne modifie pas ce qu'il reçoit."),
    ("sortie_automatique", change_membre("Additionner", lambda v: v["variables"][1].update(type="auto")),
     "[Vecteur:Additionner] : « Additionner » définit l'opérateur + de « Vecteur » : sa sortie « résultat » a un type déclaré, pas « automatique »"),
    ("egal_pas_booleen", change_membre("Égal", lambda v: v["variables"][1].update(type="f64", default=0)),
     "[Vecteur:Égal] : « Égal » définit l'opérateur == de « Vecteur » : il rend un booléen, vrai si les deux valeurs sont égales ; sa sortie "
     "« résultat » est de type flottant (DBL)."),
    ("prive", change_membre("Inférieur", lambda v: v.update(access="private")),
     "[Vecteur:Inférieur] : « Inférieur » définit l'opérateur < de « Vecteur » : un opérateur est public"),
    ("son_erreur_aux_blocs", change_membre("Inférieur", lambda v: v.update(access="private")),
     "[Main / c3] : L'opérateur < de « Vecteur » (« Inférieur ») a une erreur : « Inférieur ? » ne peut pas l'appliquer. Voyez ce membre."),
    ("recursion", change_membre("Additionner", recursion),
     "[Vecteur:Additionner / zz] : Appel récursif : « Additionner » applique ici l'opérateur + de « Vecteur », qui revient à ce membre"),
    ("par_methode", lambda d: (lambda data: (data["diagram"]["nodes"].append({"id": "zz", "type": "invoke", "x": 900, "y": 900,
                                                                              "props": {"type": "Vecteur", "method": "Additionner"}}),
                                             data["diagram"]["wires"].append({"id": "wz", "from": ["n1", "out"], "to": ["zz", "o"]}),
                                             ecrit(d, "Main.vi.json", data)))(lit(d, "Main.vi.json")),
     "[Main / zz] : « Additionner » définit l'opérateur + de la classe « Vecteur » : c'est le bloc « Additionner » qui l'applique à ses objets, "
     "pas « Méthode »."),
    ("sans_operateur", bloc_de_main("num.div", ("n1", "out"), ("n2", "out")),
     "[Main / zz] : La classe « Vecteur » n'a pas d'opérateur / : « Diviser » ne s'applique pas à ses objets."),
    ("objet_a_droite", bloc_de_main("num.add", 2.0, ("n1", "out")),
     "[Main / zz] : « Additionner » sur un objet applique l'opérateur + de sa classe, l'objet à gauche : x reçoit flottant (DBL), pas un objet. "
     "Câblez l'objet sur x."),
    ("superieur_echange", bloc_de_main("cmp.gt", ("n1", "out"), 2.0),
     "[Main / zz] : « Supérieur ? » sur des objets passe par l'opérateur < de leur classe, entrées échangées (y < x) : y reçoit flottant (DBL), "
     "pas un objet."),
    ("type_refuse", bloc_de_main("cmp.eq", ("n1", "out"), 2.0),
     "[Main / zz] : L'opérateur == de « Vecteur » ne prend pas ce que reçoit « y » (flottant (DBL)) : il prend objet « Vecteur »."),
    ("ambigu", ambigu,
     "[Main / zz] : Plusieurs surcharges de l'opérateur * de « Vecteur » acceptent ce que reçoit « y » (entier (I32)) : « Multiplier » (flottant (DBL)), "
     "« Multiplier (3) » (entier (I64)). Convertissez-le au type de l'une d'elles."),
    ("nom_reserve", nom_reserve,
     "[Vecteur:opérateur +] : « opérateur + » est le nom de fonction des opérateurs + de la classe : donnez un autre nom à cette méthode."),
]


@pytest.mark.parametrize("cas, change, message", REGLES, ids=[r[0] for r in REGLES])
def test_ce_que_la_verification_refuse(tmp_path, cas, change, message):
    """Un opérateur est public, a une seule entrée et une seule sortie, d'un type déclaré, booléenne pour == et < ; il ne
    s'applique pas à lui-même, ni par « Méthode ». Un bloc applique l'opérateur de l'objet de gauche, s'il en a un pour ce
    que reçoit l'entrée de droite, et un seul."""
    d = copie_exemple(tmp_path)
    change(d)
    code, out = cli("check", d)
    assert code != 0 and message in out, out


# --- l'API ---------------------------------------------------------------------------------------------------------

def test_api_operateurs(tmp_path):
    """« Ajouter un opérateur » : un membre nommé d'après le bloc qui l'applique, libre dans la famille de la classe, une
    entrée « autre » et une sortie « résultat » de la classe (booléenne pour == et <) ; dans une interface, virtuel pur.
    « Ajouter une surcharge » d'un opérateur en est une autre ; « Dupliquer » en fait une méthode ordinaire ; « Redéfinir »
    garde l'opérateur. L'état du projet dit le symbole de chaque opérateur."""
    d = copie_exemple(tmp_path)
    types = lit(d, "types.json")
    types["format"] = 2
    types["types"] += [{"id": "t2", "kind": "class", "name": "Vecteur3", "base": "Vecteur", "description": "", "fields": []},
                       {"id": "t3", "kind": "class", "name": "Ordonnable", "interface": True, "description": "", "fields": []}]
    ecrit(d, "types.json", types)
    with Server(workspace=str(tmp_path)) as srv:
        st, res = srv.post("/api/class/operator", {"project": "DemoOperateurs", "cls": "Vecteur", "op": "/"})
        assert st == 200 and res["name"] == "Vecteur:Diviser", res
        cree = lit(d, "classes/Vecteur/Diviser.vi.json")
        assert cree["format"] == 32 and cree["operator"] == "/" and cree["variables"] == [
            {"id": "v1", "name": "autre", "type": "Vecteur", "scope": "in"}, {"id": "v2", "name": "résultat", "type": "Vecteur", "scope": "out"}], cree
        assert [n["type"] for n in cree["diagram"]["nodes"]] == ["self", "var", "var"]
        # Le nom est pris dans la famille de la classe : celle qui en dérive prend le suivant.
        st, res = srv.post("/api/class/operator", {"project": "DemoOperateurs", "cls": "Vecteur3", "op": "+"})
        assert st == 200 and res["name"] == "Vecteur3:Additionner (2)", res
        st, res = srv.post("/api/class/operator", {"project": "DemoOperateurs", "cls": "Ordonnable", "op": "<"})
        assert st == 200 and res["name"] == "Ordonnable:Inférieur", res
        pur = lit(d, "classes/Ordonnable/Inférieur.vi.json")
        assert pur["pure"] is True and pur["diagram"]["nodes"] == [] and pur["variables"][1] == {"id": "v2", "name": "résultat", "type": "bool",
                                                                                                  "scope": "out", "default": False}, pur
        st, res = srv.post("/api/class/operator", {"project": "DemoOperateurs", "cls": "Vecteur", "op": "%"})
        assert st == 400 and "Opérateur inconnu : « % »" in res["error"], res
        # Une surcharge d'un opérateur : son nom, et son symbole, sans « overload ».
        st, res = srv.post("/api/vi/overload", {"project": "DemoOperateurs", "vi": "Vecteur:Soustraire"})
        assert st == 200 and res["name"] == "Vecteur:Soustraire (2)", res
        copie = lit(d, "classes/Vecteur/Soustraire (2).vi.json")
        assert copie["operator"] == "-" and "overload" not in copie, copie
        # Une copie : une méthode ordinaire.
        st, res = srv.post("/api/vi/duplicate", {"project": "DemoOperateurs", "vi": "Vecteur:Égal", "newName": "Vecteur:pareil"})
        assert st == 200 and "operator" not in lit(d, "classes/Vecteur/pareil.vi.json"), res
        # Une redéfinition garde l'opérateur.
        st, res = srv.post("/api/class/override", {"project": "DemoOperateurs", "cls": "Vecteur3", "method": "Additionner"})
        assert st == 200 and lit(d, "classes/Vecteur3/Additionner.vi.json")["operator"] == "+", res
        # Renommé, un opérateur le reste.
        st, res = srv.post("/api/vi/rename", {"project": "DemoOperateurs", "vi": "Vecteur:Diviser", "newName": "Vecteur:Quotient"})
        assert st == 200 and lit(d, "classes/Vecteur/Quotient.vi.json")["operator"] == "/", res
        projet = next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "DemoOperateurs")
        ops = {m["name"]: m.get("op") for m in projet["members"]["Vecteur"]}
        assert ops == {"Additionner": "+", "Constructeur": None, "Inférieur": "<", "Multiplier": "*", "Multiplier (2)": "*", "Quotient": "/",
                       "Soustraire": "-", "Soustraire (2)": "-", "pareil": None, "texte": None, "Égal": "=="}, ops
    # Ce que la vérification en dit : la copie de « - » a les entrées de l'original.
    code, out = cli("check", d)
    assert "[Vecteur:Soustraire (2)] : Une autre surcharge de « opérateur - » a les mêmes entrées" in out, out


def test_format_32(tmp_path):
    """Le format 32 : une méthode qui porte « operator » ; sans lui, celui d'avant. Un symbole inconnu est refusé à la
    lecture ; un constructeur ne définit pas d'opérateur."""
    d = copie_exemple(tmp_path)
    with Server(workspace=str(tmp_path)) as srv:
        data = lit(d, "classes/Vecteur/Égal.vi.json")
        data.pop("operator")
        st, res = srv.post("/api/vi/save", {"project": "DemoOperateurs", "vi": "Vecteur:Égal", "data": data})
        assert st == 200 and lit(d, "classes/Vecteur/Égal.vi.json")["format"] == 29, res
        data["operator"] = "!="
        st, res = srv.post("/api/vi/save", {"project": "DemoOperateurs", "vi": "Vecteur:Égal", "data": data})
        assert st == 400 and "opérateur inconnu : « != » (+, -, *, /, == ou <)" in res["error"], res
        data = lit(d, "classes/Vecteur/Constructeur.vi.json")
        data["operator"] = "+"
        st, res = srv.post("/api/vi/save", {"project": "DemoOperateurs", "vi": "Vecteur:Constructeur", "data": data})
        assert st == 200 and "operator" not in lit(d, "classes/Vecteur/Constructeur.vi.json"), res
