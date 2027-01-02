"""Classes (0.41) : une classe du projet (types.json, « kind » : « class »), ses attributs, ses membres rangés dans
classes/<Classe>/ (méthodes, constructeur, destructeur), les nœuds « Instancier », « Méthode » (invoke), « Détruire » et
« Cet objet », « Assembler » et « Désassembler » sur un objet ; le C++ généré (une class de l'espace flt, des fonctions
membres, flrt::Ref) ; la durée de vie d'un objet ; ce que l'analyse refuse ; les membres dans l'API ; le format 28.
Le nœud « Propriétés » d'un objet (0.42), ses lignes lues ou écrites, les accesseurs reconnus ; le format 29. Les
accesseurs créés par l'API, qui suivent leur attribut renommé ou retypé ; l'accesseur d'abord, même public (0.43).

    python3 -m pytest tests/test_classes.py
"""
import json
import os
import re

from harness import Server
from test_arrays import strict
from test_core import cli, make_project, node, wire
from test_structures import generated, struct
from test_synchro import section, sequence, task
from test_variables import rd, var, wr
from test_web import Plan, lance, valeurs

COMPTEUR = {"id": "t1", "kind": "class", "name": "Compteur", "description": "un compteur qui avance d'un pas", "fields": [
    {"id": "f1", "name": "valeur", "type": "i32", "default": 0, "access": "public"},
    {"id": "f2", "name": "pas", "type": "i32", "default": 1, "description": "ce qu'ajoute « incrementer »"}]}


def projet(root, vis, types, membres=(), **kw):
    """Un projet, ses types, et les membres de ses classes : (classe, nom, (nœuds, fils, variables), réglages)."""
    d = make_project(str(root), vis, **kw)
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "types": types}, f, ensure_ascii=False)
    for cls, nom, contenu, *reglages in membres:
        membre(d, cls, nom, contenu, **(reglages[0] if reglages else {}))
    return d


def membre(d, cls, nom, contenu, role=None, prive=False, description=""):
    """Écrit classes/<cls>/<nom>.vi.json."""
    nodes, wires, variables = contenu
    data = {"format": 28, "description": description, "variables": variables, "diagram": {"nodes": nodes, "wires": wires}}
    if role:
        data["role"] = role
    if prive:
        data["access"] = "private"
    os.makedirs(os.path.join(d, "classes", cls), exist_ok=True)
    with open(os.path.join(d, "classes", cls, nom + ".vi.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def cet_objet(p, cls="Compteur"):
    return p.pose(node(p.suivant(), "self", type=cls))


def entree(p, nom, typ, defaut=None):
    """Une entrée du diagramme, et le nœud qui la lit."""
    vid = f"{p.prefixe}v{len(p.variables) + 1}"
    p.variables.append(var(vid, nom, typ, "in", defaut))
    return (p.pose(rd(p.suivant(), vid, 0, 0)), "out")


def constructeur_pas():
    """Le constructeur de « Compteur » : son entrée « pas » devient l'attribut privé du même nom."""
    p = Plan("c")
    pas = entree(p, "pas", "i32", 1)
    p.bloc("bundle", {"type": "Compteur", "items": ["f2"]}, o=(cet_objet(p), "out"), f2=pas)
    return p.vi()


def incrementer():
    """« incrementer » : valeur ← valeur + pas, et la rend. Les nœuds d'objet s'enchaînent par leur sortie « objet »."""
    p = Plan("m")
    u = p.bloc("unbundle", {"type": "Compteur", "items": ["f1", "f2"]}, o=(cet_objet(p), "out"))
    a = p.bloc("num.add", x=(u, "f1"), y=(u, "f2"))
    p.bloc("bundle", {"type": "Compteur", "items": ["f1"]}, o=(u, "out"), f1=(a, "out"))
    p.sortie("valeur", (a, "out"))
    return p.vi()


MEMBRES = [("Compteur", "Constructeur", constructeur_pas(), {"role": "constructor"}),
           ("Compteur", "incrementer", incrementer(), {"description": "ajoute le pas"})]


def compteur_main(pas=5, appels=2):
    """Main : instancie un compteur de ce pas, l'incrémente, lit sa valeur, le détruit."""
    p = Plan()
    objet = (p.bloc("new", {"type": "Compteur"}, cv1=pas), "out")
    rendu = None
    for _ in range(appels):
        i = p.bloc("invoke", {"type": "Compteur", "method": "incrementer"}, o=objet)
        objet, rendu = (i, "out"), (i, "mv1")
    u = p.bloc("unbundle", {"type": "Compteur", "items": ["f1"]}, o=objet)
    p.bloc("delete", {"type": "Compteur"}, o=(u, "out"))
    p.sortie("rendu", rendu)
    p.sortie("valeur", (u, "f1"))
    return p.vi()


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_classes(tmp_path):
    """DemoClasses : deux capteurs étalonnés différemment mesurent les mêmes valeurs ; une méthode publique appelle une
    méthode privée sur « Cet objet » ; le premier capteur est détruit, le second l'est tout seul, et chacun dit alors
    son nombre de lectures."""
    import shutil
    from harness import ROOT
    d = str(tmp_path / "DemoClasses")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoClasses"), d)
    code, out = cli("check", d)
    assert code == 0 and "6 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes[:2] == ["Capteur T1 fermé après 3 lectures", "Capteur T2 fermé après 3 lectures"], out
    assert valeurs(lignes) == {"lectures T1": "3", "gain T1": "2", "mesures T1": "[2.5, 4.5, 6.5]", "mesures T2": "[-0.5, 0, 0.5]"}, out
    # Le fichier des types est celui que l'outil écrirait lui-même.
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        avant = f.read()
    with Server(workspace=str(tmp_path)) as srv:
        types = [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "DemoClasses"][0]["types"]
        assert srv.post("/api/project/types", {"project": "DemoClasses", "types": types})[0] == 200
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        assert f.read() == avant
    types = generated(d, "fl_types.h")
    assert ("    void corriger(double brut, double& valeur);   // « corriger » : Applique l'étalonnage : gain × brut + décalage. "
            "Privée : seuls les membres de la classe l'appellent.\n") in types, types
    assert "    std::string nom_;   // « nom »\n    int32_t lectures_ = 0;   // « lectures » : nombre de mesures faites\n" in types, types
    mesurer = generated(d, "cls_Capteur_mesurer.cpp")
    assert "    corriger(brut, corriger_i1_valeur);\n" in mesurer, mesurer
    assert "    lectures_ = inc_p1;\n" in mesurer, mesurer
    # « gain », privé, se lit hors de la classe par son getter, lire_gain (0.42).
    main = generated(d, "vi_Main.cpp")
    assert "    double gain_u1{};\n    object_u1->lire_gain(gain_u1);\n" in main, main
    strict(d)


# --- une classe, de bout en bout --------------------------------------------------------------------------------

def test_compteur(tmp_path):
    """Instancier avec le constructeur, appeler deux fois une méthode, lire un attribut public, détruire : le C++ est
    une class de l'espace flt, ses membres des fonctions membres, son fil un flrt::Ref ; il se compile sans
    avertissement."""
    d = projet(tmp_path, {"Main": compteur_main()}, [COMPTEUR], MEMBRES)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"rendu": "10", "valeur": "10"}, out
    types = generated(d, "fl_types.h")
    assert "class Compteur;\n" in types, types
    assert ("class Compteur : public flrt::Object {\npublic:\n    static constexpr const char* fl_name = \"Compteur\";\n"
            "    void fl_construct(int32_t pas);   // « Constructeur » : constructeur\n"
            "    void incrementer(int32_t& valeur);   // « incrementer » : ajoute le pas\n"
            "    int32_t valeur_ = 0;   // « valeur »\n\nprivate:\n"
            "    int32_t pas_ = 1;   // « pas » : ce qu'ajoute « incrementer »\n};\n") in types, types
    assert '#include "fl_object.h"\n' in types, types
    methode = generated(d, "cls_Compteur_incrementer.cpp")
    # Sur « Cet objet », le membre nomme ses attributs sans détour, même après un premier nœud d'objet.
    assert ("void flt::Compteur::incrementer(int32_t& valeur)\n{\n    // Désassembler Compteur [m2]\n"
            "    const int32_t valeur_m2 = valeur_;\n    const int32_t pas_m2 = pas_;\n") in methode, methode
    assert "    valeur_ = add_m3;\n" in methode, methode
    main = generated(d)
    assert ("const flrt::Ref<flt::Compteur> compteur_n2 = flrt::make<flt::Compteur>([&](flt::Compteur& fresh_n2) "
            "{ fresh_n2.fl_construct(5); }, \"VI « Main », bloc n2\");") in main, main
    assert 'flrt::use(compteur_n2, "VI « Main », bloc n3")->incrementer(incrementer_n3_valeur);' in main, main
    assert 'flrt::destroy(compteur_n2, "VI « Main », bloc n6");' in main, main
    strict(d)


def test_sans_constructeur_et_valeurs_initiales(tmp_path):
    """Une classe sans constructeur : « Instancier » n'a pas d'entrée, l'objet part des valeurs initiales de ses
    attributs. Une classe peut n'avoir aucun attribut. Un objet s'affiche par sa classe et son numéro."""
    vide = {"id": "t2", "kind": "class", "name": "Vide", "fields": []}
    p = Plan()
    a = p.bloc("new", {"type": "Compteur"})
    b = p.bloc("new", {"type": "Compteur"})
    p.affiche((b, "out"))
    p.sortie("valeur", (p.bloc("unbundle", {"type": "Compteur", "items": ["f1"]}, o=(a, "out")), "f1"))
    p.sortie("vide", (p.bloc("new", {"type": "Vide"}), "out"))
    d = projet(tmp_path, {"Main": p.vi()}, [COMPTEUR, vide], MEMBRES[1:])
    lignes, out = lance(d)
    assert lignes[0] == "Compteur n° 2" and valeurs(lignes) == {"valeur": "0", "vide": "Vide n° 1"}, out
    assert "flrt::make<flt::Compteur>(\"VI « Main », bloc n1\")" in generated(d), generated(d)
    strict(d)


# --- la durée de vie d'un objet ---------------------------------------------------------------------------------

RESSOURCE = {"id": "t3", "kind": "class", "name": "Ressource", "fields": [{"id": "f1", "name": "nom", "type": "string", "access": "public"}]}


def ressource_membres(destructeur=None):
    c = Plan("c")
    nom = entree(c, "nom", "string")
    c.bloc("bundle", {"type": "Ressource", "items": ["f1"]}, o=(cet_objet(c, "Ressource"), "out"), f1=nom)
    d = Plan("d")
    u = d.bloc("unbundle", {"type": "Ressource", "items": ["f1"]}, o=(cet_objet(d, "Ressource"), "out"))
    d.affiche((d.bloc("str.concat", a="libérée : ", b=(u, "f1")), "out"))
    return [("Ressource", "Créer", c.vi(), {"role": "constructor"}), ("Ressource", "Libérer", destructeur or d.vi(), {"role": "destructor"})]


def test_detruire_et_destruction_implicite(tmp_path):
    """« Détruire » exécute le destructeur ; un objet qu'aucun fil ni aucune variable ne désigne plus est détruit
    seul, son destructeur exécuté : à la fin du sous-VI qui l'a créé, à la fin du programme pour une variable de Main."""
    def instancie(p, nom, vid):
        p.fil((p.bloc("new", {"type": "Ressource"}, cv1=nom), "out"), (p.pose(wr(p.suivant(), vid, 0, 0)), "in"))
    t = Plan("t")
    t.bloc("new", {"type": "Ressource"}, cv1="C")
    un = Plan("a")
    instancie(un, "A", "v1")
    instancie(un, "B", "v2")
    deux = Plan("b")
    deux.bloc("delete", {"type": "Ressource"}, o=(deux.pose(rd(deux.suivant(), "v1", 0, 0)), "out"))
    trois = Plan("e")
    trois.pose(node(trois.suivant(), "subvi", vi="Temporaire"))
    quatre = Plan("f")
    quatre.affiche(quatre.k("fin"))
    cadres = [pl.vi()[:2] for pl in (un, deux, trois, quatre)]
    main = ([sequence("s1", 40, 40, 900, 300, cadres)], [], [var("v1", "a", "Ressource"), var("v2", "b", "Ressource")])
    d = projet(tmp_path, {"Main": main, "Temporaire": t.vi()}, [RESSOURCE], ressource_membres())
    lignes, out = lance(d)
    assert lignes == ["libérée : A", "libérée : C", "fin", "libérée : B"], out
    # Depuis la 0.44, le destructeur C++ et « Détruire » passent par fl_close, virtuelle : les destructeurs de la chaîne.
    detruire = generated(d, "cls_Ressource_fl_destruct.cpp")
    assert "flt::Ressource::~Ressource()\n{\n    if (fl_closed_) return;\n    fl_closed_ = true;\n    try {\n        fl_close();\n" in detruire, detruire
    assert "void flt::Ressource::fl_close()\n{\n    fl_destruct();\n}\n" in detruire, detruire
    assert "    ~Ressource() override;\n    void fl_close() override;\n" in generated(d, "fl_types.h")
    assert 'flrt::destroy(v1_' not in generated(d)
    assert re.search(r'flrt::destroy\(\w+, "VI « Main », bloc \w+"\);', generated(d)), generated(d)
    strict(d)


def test_un_objet_detruit_leve_une_erreur(tmp_path):
    """Se servir d'un objet détruit, ou d'une variable où rien n'a été instancié, lève une erreur de code −12 ; le
    détruire deux fois aussi. Une gestion d'erreur l'attrape."""
    un = Plan("a")
    un.fil((un.bloc("new", {"type": "Compteur"}), "out"), (un.pose(wr(un.suivant(), "v1", 0, 0)), "in"))
    deux = Plan("b")
    deux.bloc("delete", {"type": "Compteur"}, o=(deux.pose(rd(deux.suivant(), "v1", 0, 0)), "out"))
    trois = Plan("c")
    trois.bloc("invoke", {"type": "Compteur", "method": "incrementer"}, o=(trois.pose(rd(trois.suivant(), "v1", 0, 0)), "out"))
    cadres = [pl.vi()[:2] for pl in (un, deux, trois)]
    main = ([sequence("s1", 40, 40, 900, 300, cadres)], [], [var("v1", "c", "Compteur")])
    d = projet(tmp_path, {"Main": main}, [COMPTEUR], MEMBRES[1:])
    code, out = cli("run", d)
    assert code != 0 and "Erreur -12 : objet « Compteur » n° 1 détruit : « Détruire » l'a libéré (VI « Main », bloc c2)" in out, out
    # Aucun objet : la variable n'a rien reçu.
    p = Plan()
    p.bloc("invoke", {"type": "Compteur", "method": "incrementer"}, o=(p.pose(rd(p.suivant(), "v1", 0, 0)), "out"))
    nodes, wires, _ = p.vi()
    d = projet(tmp_path / "vide", {"Main": (nodes, wires, [var("v1", "c", "Compteur")])}, [COMPTEUR], MEMBRES[1:])
    code, out = cli("run", d)
    assert code != 0 and "Erreur -12 : aucun objet : rien n'a été instancié sur ce fil (VI « Main », bloc n2)" in out, out


def test_erreurs_du_constructeur_et_du_destructeur(tmp_path):
    """Un constructeur qui lève une erreur : « Instancier » la laisse remonter, et l'objet perdu n'exécute pas son
    destructeur. Un destructeur qui lève une erreur alors que l'objet disparaît seul : elle est écrite sur la sortie
    d'erreur, et le programme continue."""
    c = Plan("c")
    c.bloc("err.raise", code=7, message="refusé")
    d_ = Plan("d")
    d_.affiche(d_.k("jamais"))
    rebelle = {"id": "t4", "kind": "class", "name": "Rebelle", "fields": []}
    p = Plan()
    p.bloc("new", {"type": "Rebelle"})
    d = projet(tmp_path, {"Main": p.vi()}, [rebelle],
               [("Rebelle", "Constructeur", c.vi(), {"role": "constructor"}), ("Rebelle", "Destructeur", d_.vi(), {"role": "destructor"})])
    code, out = cli("run", d)
    assert code != 0 and "Erreur 7 : refusé (membre « Constructeur » de « Rebelle », bloc c3)" in out and "jamais" not in out, out
    f = Plan("d")
    f.bloc("err.raise", code=9, message="cassé")
    fragile = {"id": "t5", "kind": "class", "name": "Fragile", "fields": []}
    p = Plan()
    p.bloc("new", {"type": "Fragile"})
    p.affiche(p.k("après"))
    d = projet(tmp_path / "f", {"Main": p.vi()}, [fragile], [("Fragile", "Destructeur", f.vi(), {"role": "destructor"})])
    lignes, out = lance(d)
    assert "après" in lignes and "Erreur 9 dans le destructeur d'un objet « Fragile », ignorée : cassé (membre « Destructeur » de « Fragile », bloc d3)" in out, out


# --- cet objet, la portée, les objets en variables -------------------------------------------------------------------

def test_cet_objet_methode_privee_et_attribut_objet(tmp_path):
    """Une méthode appelle une méthode privée de sa classe sur « Cet objet » ; un attribut peut être un objet, de sa
    propre classe même (une chaîne d'objets) ; un objet passe par un sous-VI, une variable, un registre."""
    noeud = {"id": "t6", "kind": "class", "name": "Maillon", "fields": [
        {"id": "f1", "name": "rang", "type": "i32", "access": "public"},
        {"id": "f2", "name": "suivant", "type": "Maillon", "access": "public"}]}
    # « doubler » (privée) : rang ← 2 × rang ; « avancer » (publique) : l'appelle sur cet objet, puis lit le rang.
    dbl = Plan("p")
    u = dbl.bloc("unbundle", {"type": "Maillon", "items": ["f1"]}, o=(cet_objet(dbl, "Maillon"), "out"))
    dbl.bloc("bundle", {"type": "Maillon", "items": ["f1"]}, o=(u, "out"), f1=(dbl.bloc("num.mul", x=(u, "f1"), y=2), "out"))
    av = Plan("a")
    i = av.bloc("invoke", {"type": "Maillon", "method": "doubler"}, o=(cet_objet(av, "Maillon"), "out"))
    av.sortie("rang", (av.bloc("unbundle", {"type": "Maillon", "items": ["f1"]}, o=(i, "out")), "f1"))
    membres = [("Maillon", "doubler", dbl.vi(), {"prive": True}), ("Maillon", "avancer", av.vi())]
    # Un sous-VI qui reçoit un maillon et le chaîne à un autre, qu'il rend.
    s = Plan("s")
    premier = entree(s, "premier", "Maillon")
    second = s.bloc("new", {"type": "Maillon"})
    s.bloc("bundle", {"type": "Maillon", "items": ["f1"]}, o=(second, "out"), f1=3)
    s.bloc("bundle", {"type": "Maillon", "items": ["f2"]}, o=premier, f2=(second, "out"))
    s.sortie("même", premier)
    p = Plan()
    m = p.bloc("new", {"type": "Maillon"})
    p.bloc("bundle", {"type": "Maillon", "items": ["f1"]}, o=(m, "out"), f1=5)
    appel = p.bloc("subvi", {"vi": "Chainer"}, sv1=(m, "out"))
    a = p.bloc("invoke", {"type": "Maillon", "method": "avancer"}, o=(appel, "sv2"))
    p.sortie("rang", (a, "av1"))
    suite = p.bloc("unbundle", {"type": "Maillon", "items": ["f2"]}, o=(a, "out"))
    p.sortie("suivant", (p.bloc("unbundle", {"type": "Maillon", "items": ["f1"]}, o=(suite, "f2")), "f1"))
    p.sortie("le même", (p.bloc("cmp.eq", x=(m, "out"), y=(appel, "sv2")), "out"))
    d = projet(tmp_path, {"Main": p.vi(), "Chainer": s.vi()}, [noeud], membres)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"rang": "10", "suivant": "3", "le même": "true"}, out
    avancer = generated(d, "cls_Maillon_avancer.cpp")
    assert "    doubler();\n" in avancer, avancer
    types = generated(d, "fl_types.h")
    assert "    flrt::Ref<flt::Maillon> suivant_;   // « suivant »\n" in types, types
    assert "\nprivate:\n    void doubler();\n" in types, types
    assert "void vi_Chainer(const flrt::Ref<flt::Maillon>& premier, flrt::Ref<flt::Maillon>& meme)" in generated(d, "vi_Chainer.h")
    strict(d)


def test_objets_dans_les_structures_et_les_globales(tmp_path):
    """Un objet passe par le registre à décalage d'une boucle While, se range dans une globale qu'un sous-VI relit, et
    s'affiche à la fin du programme comme une sortie du VI principal : sa classe et son numéro."""
    boucle = struct("w1", "while", 300, 40, 420, 200, tunnels=[("t1", "shift", 40)], frames=[([
        node("i1", "invoke", 80, 20, type="Compteur", method="incrementer"),
        node("k1", "const.i32", 200, 120, value=3),
        node("c1", "cmp.ge", 280, 80),
    ], [
        wire("a", ("w1", "t1"), ("i1", "o")), wire("b", ("i1", "out"), ("w1", "t1")), wire("c", ("i1", "mv1"), ("c1", "x")),
        wire("d", ("k1", "out"), ("c1", "y")), wire("e", ("c1", "out"), ("w1", "stop")),
    ])])
    nodes = [node("n1", "new", 40, 40, type="Compteur"), boucle, node("g1", "var", 800, 40, var="g", access="write"),
             node("s1", "subvi", 950, 40, vi="Lire"), node("o1", "var", 1150, 40, var="v1", access="write"),
             node("o2", "var", 1150, 120, var="v2", access="write")]
    wires = [wire("m1", ("n1", "out"), ("w1", "t1")), wire("m2", ("w1", "t1"), ("g1", "in")), wire("m3", ("w1", "t1"), ("o2", "in")),
             wire("m4", ("s1", "lv1"), ("o1", "in"))]
    lire = Plan("l")
    lire.sortie("valeur", (lire.bloc("unbundle", {"type": "Compteur", "items": ["f1"]}, o=(lire.pose(rd(lire.suivant(), "g", 0, 0)), "out")), "f1"))
    d = projet(tmp_path, {"Main": (nodes, wires, [var("v1", "valeur", "i32", "out"), var("v2", "objet", "Compteur", "out")]), "Lire": lire.vi()},
               [COMPTEUR], MEMBRES, globals=[{"id": "g", "name": "compteur", "type": "Compteur"}])
    lignes, out = lance(d)
    assert valeurs(lignes) == {"valeur": "3", "objet": "Compteur n° 1"}, out
    assert "flrt::Ref<flt::Compteur> compteur;" in generated(d, "fl_globals.cpp"), generated(d, "fl_globals.cpp")
    strict(d)
    # Une globale constante ne recevrait jamais d'objet.
    d = projet(tmp_path / "c", {"Main": Plan().vi()}, [COMPTEUR], MEMBRES, globals=[{"id": "g", "name": "compteur", "type": "Compteur", "const": True}])
    assert "La variable globale « compteur » ne peut pas être une constante : un objet se crée pendant l'exécution, par « Instancier »." in erreurs(d)


def test_noeud_de_code_qui_recoit_un_objet(tmp_path):
    """Une broche d'un nœud de code C++ peut être un objet : son texte reçoit la référence, et s'en sert par flrt::use."""
    p = Plan()
    i = p.bloc("invoke", {"type": "Compteur", "method": "incrementer"}, o=(p.bloc("new", {"type": "Compteur"}, cv1=2), "out"))
    c = p.bloc("code", {"text": 'v = flrt::use(c, "nœud de code")->valeur_ * 10;', "inputs": [{"id": "p1", "name": "c", "type": "Compteur"}],
                        "outputs": [{"id": "p2", "name": "v", "type": "i32"}]}, p1=(i, "out"))
    p.sortie("dix", (c, "p2"))
    d = projet(tmp_path, {"Main": p.vi()}, [COMPTEUR], MEMBRES)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"dix": "20"}, out


def test_objet_partage_entre_des_taches(tmp_path):
    """Deux tâches reçoivent le même objet par un tunnel, et appellent la même méthode : avec des tâches, chaque lecture
    et chaque écriture d'un attribut passe par le verrou des variables partagées, comme celles d'une globale ; une
    section exclusive garde l'appel entier. Le tunnel fait attendre l'objet aux tâches, qui sinon partent les premières.
    Le sous-VI qui les lance les attend avant de rendre l'objet."""
    p = Plan("s")
    objet = p.bloc("new", {"type": "Compteur"}, cv1=3)
    p.sortie("compteur", (objet, "out"))
    nodes, wires, variables = p.vi()
    for k in range(2):
        inner = [node(f"i{k}", "invoke", 120, 40, type="Compteur", method="incrementer")]
        sec = section(f"x{k}", 20, 20, 300, 120, inner, [wire(f"e{k}", (f"x{k}", f"v{k}"), (f"i{k}", "o"))], tunnels=[(f"v{k}", "in", 40)])
        nodes.append(task(f"t{k}", 400, 40 + 200 * k, 360, 170, [sec], [wire(f"f{k}", (f"t{k}", f"u{k}"), (f"x{k}", f"v{k}"))],
                          tunnels=[(f"u{k}", "in", 60)]))
        wires.append(wire(f"g{k}", (objet, "out"), (f"t{k}", f"u{k}")))
    travail = (nodes, wires, variables)
    m = Plan()
    appel = m.bloc("subvi", {"vi": "Travail"})
    m.sortie("valeur", (m.bloc("unbundle", {"type": "Compteur", "items": ["f1"]}, o=(appel, "sv1")), "f1"))
    d = projet(tmp_path, {"Main": m.vi(), "Travail": travail}, [COMPTEUR], MEMBRES)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"valeur": "6"}, out
    methode = generated(d, "cls_Compteur_incrementer.cpp")
    assert "flrt::shared_get(valeur_)" in methode and "flrt::shared_set(valeur_, add_m3);" in methode, methode
    strict(d)


# --- ce que l'analyse refuse ---------------------------------------------------------------------------------------

def erreurs(d):
    code, out = cli("check", d)
    assert code != 0, out
    return out


def test_ce_que_l_analyse_refuse(tmp_path):
    """Les règles des membres et des nœuds d'une classe, chacune dite là où elle est enfreinte."""
    # Un constructeur qui rend quelque chose, un destructeur qui reçoit quelque chose, un membre répétable.
    c = Plan("c")
    c.sortie("rendu", c.k(1))
    dd = Plan("d")
    entree(dd, "x", "i32")
    r = Plan("r")
    r.variables.append(dict(var("rv1", "liste", "i32[]", "in"), repeat=True))
    p = Plan()
    p.bloc("new", {"type": "Compteur"})
    d = projet(tmp_path / "a", {"Main": p.vi()}, [COMPTEUR],
               [("Compteur", "Créer", c.vi(), {"role": "constructor"}), ("Compteur", "Finir", dd.vi(), {"role": "destructor"}),
                ("Compteur", "répéter", r.vi())])
    out = erreurs(d)
    assert "Un constructeur ne rend rien : « rendu » ne peut pas en être une sortie." in out, out
    assert "Un destructeur n'a ni entrée ni sortie : « x » ne peut en être une." in out, out
    assert "« liste » ne peut pas être répétable : un membre de classe n'a ni entrée ni sortie répétable." in out, out
    # Deux constructeurs aux mêmes entrées (depuis la 0.45, une classe en a autant qu'il faut, aux entrées différentes).
    d = projet(tmp_path / "b", {"Main": p.vi()}, [COMPTEUR],
               [("Compteur", "Un", Plan("u").vi(), {"role": "constructor"}), ("Compteur", "Deux", Plan("v").vi(), {"role": "constructor"})])
    assert "Un autre constructeur de « Compteur » a les mêmes entrées, des mêmes types dans le même ordre (aucune) : « Un »." in erreurs(d)
    # Les nœuds : une méthode qui n'existe pas, le constructeur appelé comme une méthode, une méthode privée appelée
    # d'ailleurs, un attribut privé lu d'ailleurs, « Cet objet » hors de sa classe, une classe inconnue, un membre
    # appelé comme un sous-VI, un objet non câblé.
    p = Plan()
    o = (p.bloc("new", {"type": "Compteur"}), "out")
    p.bloc("invoke", {"type": "Compteur", "method": "absente"}, o=o)
    p.bloc("invoke", {"type": "Compteur", "method": "Constructeur"}, o=o)
    p.bloc("invoke", {"type": "Compteur", "method": "secrète"}, o=o)
    p.bloc("unbundle", {"type": "Compteur", "items": ["f2"]}, o=o)
    p.bloc("bundle", {"type": "Compteur", "items": ["f2"]}, o=o, f2=4)
    p.bloc("self", {"type": "Compteur"})
    p.bloc("new", {"type": "Inconnue"})
    p.bloc("subvi", {"vi": "Compteur:incrementer"})
    p.bloc("delete", {"type": "Compteur"})
    secrete = ("Compteur", "secrète", Plan("s").vi(), {"prive": True})
    d = projet(tmp_path / "c", {"Main": p.vi()}, [COMPTEUR], MEMBRES + [secrete])
    out = erreurs(d)
    for attendu in ("La classe « Compteur » n'a pas de méthode « absente » : choisissez-en une autre.",
                    "« Constructeur » est le constructeur de la classe « Compteur » : « Instancier » l'exécute.",
                    "« secrète » est une méthode privée de la classe « Compteur » : seuls ses membres l'appellent.",
                    "« pas » est un attribut privé de la classe « Compteur » : seuls ses membres le lisent.",
                    "« pas » est un attribut privé de la classe « Compteur » : seuls ses membres le changent.",
                    "« Cet objet » ne sert que dans un membre de la classe « Compteur »",
                    "Le projet n'a pas de classe « Inconnue »",
                    "« incrementer » est un membre de la classe « Compteur » : il s'exécute par le nœud « Méthode », sur un objet, et non comme un sous-VI.",
                    "L'entrée « Compteur » de « Détruire Compteur » n'est pas câblée."):
        assert attendu in out, (attendu, out)
    # Le VI principal ne peut pas être un membre.
    d = projet(tmp_path / "e", {}, [COMPTEUR], MEMBRES, main="Compteur:incrementer")
    assert "Le VI principal ne peut pas être un membre de classe (« incrementer » de « Compteur ») : choisissez un VI." in erreurs(d)


def test_types_refuses(tmp_path):
    """Un cluster ne contient pas d'objet ; un attribut n'est ni une file d'attente ni un tableau d'objets ; une variable
    n'est pas un tableau d'objets. Une classe dont les types ont une erreur ne génère rien."""
    p = Plan()
    p.bloc("new", {"type": "Compteur"})
    cluster = {"id": "t7", "kind": "cluster", "name": "Boîte", "fields": [{"id": "f1", "name": "c", "type": "Compteur"}]}
    d = projet(tmp_path / "a", {"Main": p.vi()}, [COMPTEUR, cluster], MEMBRES)
    out = erreurs(d)
    assert "Le champ « c » du type « Boîte » : un objet ne se range pas dans un cluster, dont les champs sont des valeurs." in out, out
    mauvaise = {"id": "t8", "kind": "class", "name": "Mauvaise", "fields": [
        {"id": "f1", "name": "file", "type": "queue<f64>"}, {"id": "f2", "name": "liste", "type": "Compteur[]"}]}
    d = projet(tmp_path / "b", {"Main": p.vi()}, [COMPTEUR, mauvaise], MEMBRES)
    out = erreurs(d)
    assert "L'attribut « file » de la classe « Mauvaise » : une file d'attente n'est pas encore permise comme attribut" in out, out
    assert "L'attribut « liste » de la classe « Mauvaise » : un tableau d'objets n'est pas encore permis." in out, out
    code, out = cli("gen", d)
    assert code != 0 and "Les types du projet contiennent des erreurs" in out, out


# --- l'API : créer, renommer, dupliquer, retirer des membres et des classes -------------------------------------------

def test_api_des_membres(tmp_path):
    """Les membres se créent, se renomment, se dupliquent et se retirent par l'API ; renommer une classe renomme son
    dossier et tous les nœuds qui la nomment ; retirer une classe met son dossier à la corbeille."""
    d = projet(tmp_path, {"Main": compteur_main()}, [COMPTEUR], MEMBRES)
    with Server(workspace=str(tmp_path)) as srv:
        state = lambda: [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "P"][0]
        s = state()
        assert s["vis"] == ["Main"], s
        assert s["members"] == {"Compteur": [{"name": "Constructeur", "role": "constructor"},
                                             {"name": "incrementer", "role": "method", "description": "ajoute le pas"}]}, s
        # Un destructeur ; un second est refusé, pas un second constructeur (0.45), retiré aussitôt ; un membre d'une classe qui
        # n'existe pas non plus.
        assert srv.post("/api/vi/create", {"project": "P", "vi": "Compteur:Fin", "role": "destructor"})[0] == 200
        st, r = srv.post("/api/vi/create", {"project": "P", "vi": "Compteur:Fin bis", "role": "destructor"})
        assert st == 400 and r["error"] == "La classe « Compteur » a déjà un destructeur : « Fin ». Elle n'en a qu'un.", r
        assert srv.post("/api/vi/create", {"project": "P", "vi": "Compteur:Encore", "role": "constructor"})[0] == 200
        assert srv.post("/api/vi/delete", {"project": "P", "vi": "Compteur:Encore"})[0] == 200
        st, r = srv.post("/api/vi/create", {"project": "P", "vi": "Absente:m"})
        assert st == 400 and r["error"] == "Le projet n'a pas de classe « Absente ».", r
        assert os.path.isfile(os.path.join(d, "classes", "Compteur", "Fin.vi.json"))
        with open(os.path.join(d, "classes", "Compteur", "Fin.vi.json"), encoding="utf-8") as f:
            fin = json.load(f)
        assert fin["format"] == 28 and fin["role"] == "destructor", fin
        st, texte = srv.get("/api/vi?project=P&vi=" + "Compteur%3Aincrementer")
        assert st == 200 and json.loads(texte)["format"] == 28 if isinstance(texte, str) else texte["format"] == 28
        # L'onglet du code d'un membre montre sa fonction, puis la classe telle que fl_types.h la déclare.
        _, res = srv.post("/api/codegen", {"project": "P", "vi": "Compteur:incrementer", "overrides": {}})
        assert res["ok"] and [f["name"] for f in res["files"]] == ["cls_Compteur_incrementer.cpp", "fl_types.h"], res
        assert "class Compteur : public flrt::Object {" in res["files"][1]["content"], res["files"][1]["content"]
        # Renommer une méthode : les nœuds qui l'appellent suivent.
        assert srv.post("/api/vi/rename", {"project": "P", "vi": "Compteur:incrementer", "newName": "Compteur:avancer"})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert '"method": "avancer"' in f.read()
        st, r = srv.post("/api/vi/rename", {"project": "P", "vi": "Compteur:avancer", "newName": "Autre:avancer"})
        assert st == 400 and r["error"] == "Un membre se renomme dans sa classe.", r
        # Dupliquer : une méthode, oui ; le destructeur, non (depuis la 0.45, un constructeur se duplique).
        assert srv.post("/api/vi/duplicate", {"project": "P", "vi": "Compteur:avancer", "newName": "Compteur:avancer encore"})[0] == 200
        st, r = srv.post("/api/vi/duplicate", {"project": "P", "vi": "Compteur:Fin", "newName": "Compteur:Bis"})
        assert st == 400 and "n'a qu'un destructeur" in r["error"], r
        code, out = cli("run", d)
        assert code == 0 and "rendu = 10" in out, out
        # Renommer la classe : son dossier, les nœuds, les membres.
        types = state()["types"]
        types[0]["name"] = "Totaliseur"
        assert srv.post("/api/project/types", {"project": "P", "types": types})[0] == 200
        assert sorted(os.listdir(os.path.join(d, "classes"))) == ["Totaliseur"]
        assert sorted(os.listdir(os.path.join(d, "classes", "Totaliseur"))) == [
            "Constructeur.vi.json", "Fin.vi.json", "avancer encore.vi.json", "avancer.vi.json"]
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            main = f.read()
        assert '"type": "Totaliseur"' in main and "Compteur" not in main, main
        with open(os.path.join(d, "classes", "Totaliseur", "avancer.vi.json"), encoding="utf-8") as f:
            assert '"type": "Totaliseur"' in f.read()
        code, out = cli("run", d)
        assert code == 0 and "rendu = 10" in out, out
        # Une classe ne change pas de sorte ; elle ne prend pas un nom de dossier réservé.
        types = state()["types"]
        st, r = srv.post("/api/project/types", {"project": "P", "types": [dict(types[0], kind="cluster")]})
        assert st == 400 and r["error"] == "Le type « Totaliseur » ne change pas de sorte : créez-en un autre.", r
        st, r = srv.post("/api/project/types", {"project": "P", "types": [dict(types[0], name="Con")]})
        assert st == 400 and "nom de classe, qui est aussi celui d'un dossier" in r["error"], r
        # Retirer la classe : refusé tant que Main s'en sert ; sinon son dossier va dans la corbeille.
        st, r = srv.post("/api/project/types", {"project": "P", "types": []})
        assert st == 400 and r["error"] == "Le type « Totaliseur » est encore employé par le VI « Main ».", r
        assert srv.post("/api/vi/delete", {"project": "P", "vi": "Main"})[0] == 200
        assert srv.post("/api/vi/delete", {"project": "P", "vi": "Totaliseur:avancer encore"})[0] == 200
        corbeille = os.listdir(os.path.join(str(tmp_path), ".corbeille"))
        assert any(n.startswith("P - Totaliseur - avancer encore (") for n in corbeille), corbeille
        assert srv.post("/api/project/types", {"project": "P", "types": []})[0] == 200
        assert not os.path.exists(os.path.join(d, "classes", "Totaliseur"))
        corbeille = os.listdir(os.path.join(str(tmp_path), ".corbeille"))
        assert any(n.startswith("P - classe Totaliseur (") for n in corbeille), corbeille


# --- le format 28 -----------------------------------------------------------------------------------------------

def test_format_28(tmp_path):
    """Un VI qui instancie, appelle, détruit, ou un membre de classe : le format 28 ; un VI sans nœud de classe garde
    le sien. Un VI d'un format à venir (36) n'est pas lu."""
    d = projet(tmp_path, {"Main": compteur_main(), "Autre": Plan().vi()}, [COMPTEUR], MEMBRES)
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Autre", "Compteur:incrementer"):
            st, texte = srv.get("/api/vi?project=P&vi=" + vi.replace(":", "%3A"))
            data = texte if isinstance(texte, dict) else json.loads(texte)
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": data})[0] == 200
    lit = lambda rel: json.load(open(os.path.join(d, rel), encoding="utf-8"))
    assert lit("Main.vi.json")["format"] == 28
    assert lit("Autre.vi.json")["format"] == 1
    assert lit("classes/Compteur/incrementer.vi.json")["format"] == 28
    assert lit("classes/Compteur/Constructeur.vi.json")["role"] == "constructor"
    with open(os.path.join(d, "Autre.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 58, "diagram": {"nodes": [], "wires": []}}, f)   # 57 : un cadre web sans variable sur la face-avant
    code, out = cli("check", d)
    assert "Autre.vi.json : format de VI plus récent que cette version de l'outil" in out, out


# --- « Propriétés » d'un objet (0.42) ---------------------------------------------------------------------------------

AVEC_PAS = {"id": "t1", "kind": "class", "name": "Compteur", "fields": [
    {"id": "f1", "name": "valeur", "type": "i32", "default": 0, "access": "public"},
    {"id": "f2", "name": "pas", "type": "i32", "default": 1},
    {"id": "f3", "name": "étiquette", "type": "string", "default": "c"},
    {"id": "f4", "name": "actif", "type": "bool", "default": True}]}


def lit_attribut(cls, prefixe, champ, typ=None):
    """Un getter : « Propriétés » lit champ sur « Cet objet », et le rend sur la seule sortie, du type typ (automatique
    si None). prefixe : celui des identifiants de ses nœuds."""
    p = Plan(prefixe)
    u = p.bloc("objprop", {"type": cls, "items": [champ]}, o=(cet_objet(p, cls), "out"))
    p.sortie("valeur", (u, champ))
    nodes, wires, variables = p.vi()
    if typ:
        for v in variables:
            if v["scope"] == "out":
                v["type"] = typ
    return (nodes, wires, variables)


def ecrit_attribut(cls, prefixe, champ, typ):
    """Un setter : « Propriétés » écrit champ sur « Cet objet », d'après sa seule entrée."""
    p = Plan(prefixe)
    x = entree(p, "nouvelle valeur", typ)
    p.bloc("objprop", {"type": cls, "items": ["=" + champ]}, o=(cet_objet(p, cls), "out"), **{"=" + champ: x})
    return p.vi()


def test_proprietes_lues_et_ecrites(tmp_path):
    """« Propriétés » (0.42) : ses lignes s'exécutent dans l'ordre, l'écriture d'un attribut public puis sa relecture,
    tels quels ; un attribut privé hors de sa classe, par son getter et son setter, reconnus à leur nom (« getPas »,
    « écrire_pas », « est_actif » pour un booléen) et à leur forme ; dans un membre, sur « Cet objet », tout attribut tel
    quel ; l'objet ressort en tête et se passe à « Méthode »."""
    membres = MEMBRES[:1] + [
        ("Compteur", "incrementer", incrementer()),
        ("Compteur", "getPas", lit_attribut("Compteur", "ga", "f2")),           # sortie automatique
        ("Compteur", "écrire_pas", ecrit_attribut("Compteur", "sa", "f2", "i32")),
        ("Compteur", "est_actif", lit_attribut("Compteur", "gb", "f4", "bool")),
    ]
    p = Plan()
    o = p.bloc("new", {"type": "Compteur"}, cv1=2)
    a = p.bloc("objprop", {"type": "Compteur", "items": ["=f1", "f1", "f2", "=f2", "f4"]}, o=(o, "out"), **{"=f1": p.k(10), "=f2": p.k(5)})
    i = p.bloc("invoke", {"type": "Compteur", "method": "incrementer"}, o=(a, "out"))
    b = p.bloc("objprop", {"type": "Compteur", "items": ["f1", "f2"]}, o=(i, "out"))
    p.sortie("valeur écrite", (a, "f1"))
    p.sortie("pas lu", (a, "f2"))
    p.sortie("actif", (a, "f4"))
    p.sortie("valeur", (b, "f1"))
    p.sortie("pas", (b, "f2"))
    d = projet(tmp_path, {"Main": p.vi()}, [AVEC_PAS], membres)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"valeur écrite": "10", "pas lu": "2", "actif": "true", "valeur": "15", "pas": "5"}, out
    main = generated(d, "vi_Main.cpp")
    for attendu in (f"    object_{a}->valeur_ = 10;\n    const int32_t valeur_{a} = object_{a}->valeur_;\n    int32_t pas_{a}{{}};\n    object_{a}->getPas(pas_{a});\n",
                    f"    object_{a}->ecrire_pas(5);\n    bool actif_{a}{{}};\n    object_{a}->est_actif(actif_{a});\n"):
        assert attendu in main, main
    # Dans un membre, sur « Cet objet » : l'attribut privé tel quel, sans détour.
    assert "    const int32_t pas_ga2 = pas_;\n" in generated(d, "cls_Compteur_getPas.cpp"), generated(d, "cls_Compteur_getPas.cpp")
    strict(d)
    # L'analyse dit les accesseurs reconnus, par attribut.
    with Server(workspace=str(tmp_path)) as srv:
        _, rapport = srv.post("/api/check", {"project": "P", "overrides": {}})
    assert rapport["types"]["Compteur"]["accessors"] == {"f2": {"get": "getPas", "set": "écrire_pas"}, "f4": {"get": "est_actif"}}, rapport["types"]


def test_ce_que_proprietes_refuse(tmp_path):
    """Un attribut privé sans getter ou sans setter, hors de sa classe ; un accesseur d'un autre type que l'attribut ;
    un attribut que la classe n'a pas ; une ligne en double ; un nœud sans ligne ; une méthode privée, ou qui n'a pas la
    forme d'un accesseur, n'en est pas un ; un getter qui se lirait lui-même, par un sous-VI hors de la classe."""
    def getter_prive():
        return lit_attribut("Compteur", "ge", "f3", "string")

    def faux_getter():
        p = Plan("x")
        x = entree(p, "n", "i32")
        u = p.bloc("objprop", {"type": "Compteur", "items": ["f4"]}, o=(cet_objet(p), "out"))
        p.bloc("console.print", {}, x=x)
        p.sortie("actif", (u, "f4"))
        return p.vi()

    membres = MEMBRES + [("Compteur", "get_pas", lit_attribut("Compteur", "gp", "f2", "f64")),
                         ("Compteur", "get_etiquette", getter_prive(), {"prive": True}),
                         ("Compteur", "isActif", faux_getter())]

    def avec(items, **fils):
        p = Plan()
        o = p.bloc("new", {"type": "Compteur"}, cv1=2)
        p.bloc("objprop", {"type": "Compteur", "items": items}, o=(o, "out"), **fils)
        return p.vi()

    cas = [
        (["f2"], {}, "La sortie du getter « get_pas » de la classe « Compteur » est de type flottant (DBL), l'attribut « pas » de type entier (I32) : donnez-lui le type de l'attribut."),
        (["=f2"], {}, "« pas » est un attribut privé de la classe « Compteur » : hors de ses membres, il s'écrit par son setter, une méthode publique comme « set_pas »"),
        (["f3"], {}, "« étiquette » est un attribut privé de la classe « Compteur » : hors de ses membres, il se lit par son getter, une méthode publique comme « get_etiquette »"),
        (["f4"], {}, "« actif » est un attribut privé de la classe « Compteur »"),
        (["f9"], {}, "Ce nœud montre un attribut que la classe « Compteur » n'a pas, ou n'a plus (« f9 ») : retirez-le du nœud."),
        (["f1", "f1"], {}, "L'attribut « valeur » est lu deux fois par ce nœud : retirez l'une des deux lignes."),
        ([], {}, "Ce nœud ne montre aucun attribut : choisissez-en un."),
    ]
    for k, (items, fils, attendu) in enumerate(cas):
        d = projet(tmp_path / str(k), {"Main": avec(items, **fils)}, [AVEC_PAS], membres)
        assert attendu in erreurs(d), (items, erreurs(d))
    # Un getter qui passe « Cet objet » à un VI hors de la classe, lequel lit l'attribut par ce même getter : la boucle
    # d'appels est refusée sur la ligne, et sur l'appel du sous-VI.
    r = Plan("r")
    u = r.bloc("objprop", {"type": "Compteur", "items": ["f2"]}, o=entree(r, "o", "Compteur"))
    r.sortie("pas", (u, "f2"))
    g = Plan("gr")
    appel = g.bloc("subvi", {"vi": "Relire"}, rv1=(cet_objet(g), "out"))
    g.sortie("valeur", (appel, "rv2"))
    d = projet(tmp_path / "boucle", {"Main": avec(["f2"]), "Relire": r.vi()}, [AVEC_PAS], MEMBRES + [("Compteur", "get_pas", g.vi())])
    assert "Appel récursif : « get_pas » se sert de ce nœud, qui l'appelle pour lire « pas »." in erreurs(d), erreurs(d)
    # La classe : absente, ou qui n'en est pas une.
    p = Plan()
    p.bloc("objprop", {"type": "Mesure", "items": []})
    d = projet(tmp_path / "x", {"Main": p.vi()}, [AVEC_PAS], membres)
    assert "Le projet n'a pas de classe « Mesure »" in erreurs(d), erreurs(d)


def test_proprietes_et_taches(tmp_path):
    """Avec des tâches, une lecture et une écriture directes passent par le verrou des variables partagées ; un accesseur
    s'en charge lui-même. Le format 29 pour un VI qui a « Propriétés », le 28 pour un membre qui n'en a pas."""
    p = Plan("s")
    o = p.bloc("new", {"type": "Compteur"}, cv1=3)
    p.sortie("compteur", (o, "out"))
    nodes, wires, variables = p.vi()
    for k in range(2):
        inner = [node(f"a{k}", "objprop", 120, 40, type="Compteur", items=["f1"]), node(f"c{k}", "num.inc", 260, 60),
                 node(f"b{k}", "objprop", 340, 40, type="Compteur", items=["=f1"])]
        fils = [wire(f"e{k}", (f"x{k}", f"v{k}"), (f"a{k}", "o")), wire(f"h{k}", (f"a{k}", "f1"), (f"c{k}", "x")),
                wire(f"i{k}", (f"a{k}", "out"), (f"b{k}", "o")), wire(f"j{k}", (f"c{k}", "out"), (f"b{k}", "=f1"))]
        sec = section(f"x{k}", 20, 20, 460, 140, inner, fils, tunnels=[(f"v{k}", "in", 40)])
        nodes.append(task(f"t{k}", 400, 40 + 220 * k, 520, 190, [sec], [wire(f"f{k}", (f"t{k}", f"u{k}"), (f"x{k}", f"v{k}"))],
                          tunnels=[(f"u{k}", "in", 60)]))
        wires.append(wire(f"g{k}", (o, "out"), (f"t{k}", f"u{k}")))
    travail = (nodes, wires, variables)
    m = Plan()
    s = m.bloc("subvi", {"vi": "Travail"})
    m.sortie("valeur", (m.bloc("objprop", {"type": "Compteur", "items": ["f1"]}, o=(s, "sv1")), "f1"))
    d = projet(tmp_path, {"Main": m.vi(), "Travail": travail}, [COMPTEUR], MEMBRES)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"valeur": "2"}, out
    code = generated(d, "vi_Travail.cpp")
    assert "flrt::shared_get(object_a0->valeur_)" in code and "flrt::shared_set(object_b1->valeur_, " in code, code
    strict(d)
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Compteur:incrementer"):
            st, texte = srv.get("/api/vi?project=P&vi=" + vi.replace(":", "%3A"))
            data = texte if isinstance(texte, dict) else json.loads(texte)
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": data})[0] == 200
    lit = lambda rel: json.load(open(os.path.join(d, rel), encoding="utf-8"))
    assert lit("Main.vi.json")["format"] == 29
    assert lit("classes/Compteur/incrementer.vi.json")["format"] == 28


def lit_json(d, rel):
    with open(os.path.join(d, rel), encoding="utf-8") as f:
        return json.load(f)


def test_accesseurs_crees(tmp_path):
    """Les cases « Getter » et « Setter » de la carte d'une classe (0.43) : l'API crée « get_pas » et « set_pas », des
    méthodes publiques dont le diagramme lit et écrit l'attribut sur « Cet objet » ; l'analyse les reconnaît aussitôt, et
    « Propriétés » s'en sert hors de la classe. Un second getter, un attribut, une classe ou une sorte inconnus : refusés."""
    p = Plan()
    o = p.bloc("new", {"type": "Compteur"}, cv1=3)
    a = p.bloc("objprop", {"type": "Compteur", "items": ["=f2", "f2", "f3"]}, o=(o, "out"), **{"=f2": p.k(7)})
    p.sortie("pas", (a, "f2"))
    p.sortie("étiquette", (a, "f3"))
    d = projet(tmp_path, {"Main": p.vi()}, [AVEC_PAS], MEMBRES[:1])
    assert "« pas » est un attribut privé de la classe « Compteur »" in erreurs(d)
    with Server(workspace=str(tmp_path)) as srv:
        creer = lambda champ, sorte, cls="Compteur": srv.post("/api/class/accessor", {"project": "P", "cls": cls, "field": champ, "kind": sorte})
        for champ, sorte, nom in (("f2", "get", "get_pas"), ("f2", "set", "set_pas"), ("f3", "get", "get_étiquette")):
            st, r = creer(champ, sorte)
            assert st == 200 and r["name"] == nom, r
        for args, message in ((("f2", "get"), "L'attribut « pas » a déjà un getter : « get_pas »."),
                              (("f9", "get"), "La classe « Compteur » n'a pas cet attribut (« f9 »)."),
                              (("f2", "lire"), "Accesseur inconnu : « lire » (« get » ou « set »)."),
                              (("f1", "get", "Absente"), "Le projet n'a pas de classe « Absente ».")):
            st, r = creer(*args)
            assert st == 400 and r["error"] == message, r
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
        assert res["types"]["Compteur"]["accessors"] == {"f2": {"get": "get_pas", "set": "set_pas"}, "f3": {"get": "get_étiquette"}}, res["types"]
    getter = lit_json(d, "classes/Compteur/get_pas.vi.json")
    # Un getter créé est une méthode constante (0.47), d'où le format 33 ; le setter, non, au format 29 de « Propriétés ».
    assert getter["format"] == 33 and getter["const"] is True and getter["variables"] == [{"id": "v1", "name": "pas", "type": "i32", "scope": "out"}], getter
    assert getter["description"].startswith("Rend « pas ». Getter créé par la case « Getter » de la carte de la classe"), getter
    assert [n["type"] for n in getter["diagram"]["nodes"]] == ["self", "objprop", "var"], getter
    setter = lit_json(d, "classes/Compteur/set_pas.vi.json")
    assert setter["format"] == 29 and "const" not in setter and setter["variables"] == [{"id": "v1", "name": "pas", "type": "i32", "scope": "in"}], setter
    assert [n["props"].get("items") for n in setter["diagram"]["nodes"] if n["type"] == "objprop"] == [["=f2"]], setter
    lignes, out = lance(d)
    assert valeurs(lignes) == {"pas": "7", "étiquette": "c"}, out
    code = generated(d)
    assert f"object_{a}->set_pas(" in code and f"object_{a}->get_pas(pas_{a});" in code and f"object_{a}->get_etiquette(" in code, code
    assert "    pas_ = pas;\n" in generated(d, "cls_Compteur_set_pas.cpp")
    strict(d)


def test_accesseurs_suivent_leur_attribut(tmp_path):
    """Un attribut renommé emmène ses accesseurs (0.43) : « get_pas » devient « get_incrément », « getValeur »
    « getTotal », les nœuds « Méthode » qui les appellent suivent, la broche qui porte l'attribut prend son nom. Retypé, il
    retype cette broche. Un accesseur dont le nom ne finit pas par celui de l'attribut reste, et le serveur le dit ; un
    nouveau nom déjà pris refuse le tout."""
    p = Plan()
    o = p.bloc("new", {"type": "Compteur"}, cv1=3)
    g = p.bloc("invoke", {"type": "Compteur", "method": "get_pas"}, o=(o, "out"))
    p.sortie("pas", (g, "gpv1"))
    pr = p.bloc("objprop", {"type": "Compteur", "items": ["=f2", "f1"]}, o=(g, "out"), **{"=f2": p.k(4)})
    p.sortie("valeur", (pr, "f1"))
    membres = MEMBRES[:1] + [
        ("Compteur", "get_pas", lit_attribut("Compteur", "gp", "f2", "i32")),
        ("Compteur", "set_pas", ecrit_attribut("Compteur", "sp", "f2", "i32")),
        ("Compteur", "getValeur", lit_attribut("Compteur", "gv", "f1", "i32")),
        ("Compteur", "get_etiquette", lit_attribut("Compteur", "ge", "f3", "string")),
        ("Compteur", "set_compte", ecrit_attribut("Compteur", "sc", "f1", "i32")),
    ]
    d = projet(tmp_path, {"Main": p.vi()}, [AVEC_PAS], membres)
    for nom, champ in (("get_pas", "pas"), ("set_pas", "pas"), ("getValeur", "valeur")):
        rel = f"classes/Compteur/{nom}.vi.json"
        data = lit_json(d, rel)
        data["variables"][0]["name"] = champ        # la broche porte le nom de l'attribut, comme celle d'un accesseur créé
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    dossier = os.path.join(d, "classes", "Compteur")
    with Server(workspace=str(tmp_path)) as srv:
        types = lambda: [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "P"][0]["types"]

        def change(champ, **patch):
            t = types()
            for f in t[0]["fields"]:
                if f["id"] == champ:
                    f.update(patch)
            return srv.post("/api/project/types", {"project": "P", "types": t})

        st, r = change("f2", name="incrément")
        assert st == 200 and r["accessors"] == {
            "renamed": {"Compteur:get_pas": "Compteur:get_incrément", "Compteur:set_pas": "Compteur:set_incrément"},
            "changed": ["Compteur:get_incrément", "Compteur:set_incrément"], "kept": []}, r
        assert sorted(os.listdir(dossier)) == ["Constructeur.vi.json", "getValeur.vi.json", "get_etiquette.vi.json", "get_incrément.vi.json",
                                               "set_compte.vi.json", "set_incrément.vi.json"]
        assert lit_json(d, "classes/Compteur/get_incrément.vi.json")["variables"][0]["name"] == "incrément"
        assert [n["props"].get("method") for n in lit_json(d, "Main.vi.json")["diagram"]["nodes"] if n["type"] == "invoke"] == ["get_incrément"]
        st, r = change("f2", type="f64", default=1.5)
        assert st == 200 and r["accessors"] == {"renamed": {}, "changed": ["Compteur:get_incrément", "Compteur:set_incrément"], "kept": []}, r
        assert lit_json(d, "classes/Compteur/set_incrément.vi.json")["variables"][0] == {"id": "spv1", "name": "incrément", "type": "f64", "scope": "in"}
        # « getValeur » suit en « camelCase » ; « get_etiquette », écrit sans accent, ne peut pas suivre « nom ».
        st, r = change("f1", name="total")
        assert st == 200 and r["accessors"]["renamed"] == {"Compteur:getValeur": "Compteur:getTotal"}, r
        st, r = change("f3", name="nom")
        assert st == 200 and r["accessors"] == {"renamed": {}, "changed": [], "kept": ["get_etiquette"]}, r
        # « set_incrément » deviendrait « set_compte », qui est déjà une méthode de la classe : rien ne change.
        st, r = change("f2", name="compte")
        assert st == 400 and r["error"] == ("Le setter « set_incrément » ne peut pas prendre le nom « set_compte » : la classe « Compteur » "
                                            "a déjà un membre « set_compte ». Renommez-le d'abord."), r
        assert [f["name"] for f in types()[0]["fields"]] == ["total", "incrément", "nom", "actif"]
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
        assert res["types"]["Compteur"]["accessors"] == {"f1": {"get": "getTotal"}, "f2": {"get": "get_incrément", "set": "set_incrément"}}, res["types"]
    lignes, out = lance(d)
    assert valeurs(lignes) == {"pas": "3", "valeur": "0"}, out


def test_l_accesseur_d_abord(tmp_path):
    """Hors de la classe, « Propriétés » passe par l'accesseur dès qu'il existe, même pour un attribut public (0.43) : le
    setter qui double ce qu'il reçoit n'est pas contourné ; sans getter, « valeur », public, se relit directement. Dans un
    membre de la classe, l'attribut lui-même."""
    s = Plan("sv")
    x = entree(s, "valeur", "i32")
    s.bloc("objprop", {"type": "Compteur", "items": ["=f1"]}, o=(cet_objet(s), "out"), **{"=f1": (s.bloc("num.mul", x=x, y=2), "out")})
    r = Plan("rz")
    r.bloc("objprop", {"type": "Compteur", "items": ["=f1"]}, o=(cet_objet(r), "out"), **{"=f1": r.k(1)})
    membres = MEMBRES[:1] + [("Compteur", "set_valeur", s.vi()), ("Compteur", "remettre", r.vi())]
    p = Plan()
    o = p.bloc("new", {"type": "Compteur"}, cv1=3)
    a = p.bloc("objprop", {"type": "Compteur", "items": ["=f1", "f1"]}, o=(o, "out"), **{"=f1": p.k(4)})
    p.sortie("doublée", (a, "f1"))
    m = p.bloc("invoke", {"type": "Compteur", "method": "remettre"}, o=(a, "out"))
    p.sortie("remise", (p.bloc("objprop", {"type": "Compteur", "items": ["f1"]}, o=(m, "out")), "f1"))
    d = projet(tmp_path, {"Main": p.vi()}, [AVEC_PAS], membres)
    lignes, out = lance(d)
    assert valeurs(lignes) == {"doublée": "8", "remise": "1"}, out
    code = generated(d)
    assert f"object_{a}->set_valeur(4);" in code and f"const int32_t valeur_{a} = object_{a}->valeur_;" in code, code
    assert "    valeur_ = 1;\n" in generated(d, "cls_Compteur_remettre.cpp")
    strict(d)
