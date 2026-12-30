"""Clusters (0.38) : les types nommés du projet (types.json), les nœuds « Assembler » et « Désassembler », ce
que les blocs génériques en font, les variables, les bornes, les globales, les files ; le code C++ généré
(fl_types.h, fl_types.cpp), le format 25 des VI ; ce que l'analyse refuse ; l'API des types. Le champ d'un champ
dans « Assembler » et « Désassembler », à toute profondeur, et le format 27 (0.40).

    python3 -m pytest tests/test_clusters.py
"""
import json
import os

from harness import Server
from test_arrays import strict
from test_core import check, cli, make_project, node, program_output, wire
from test_structures import generated, struct
from test_synchro import task
from test_variables import const, rd, show, var, wr
from test_web import Plan, lance, valeurs

POINT = {"id": "t1", "kind": "cluster", "name": "Point", "fields": [
    {"id": "x", "name": "x", "type": "f64"},
    {"id": "y", "name": "y", "type": "f64", "default": -1}]}
MESURE = {"id": "t2", "kind": "cluster", "name": "Mesure", "description": "une mesure et son contexte", "fields": [
    {"id": "f1", "name": "valeur", "type": "f64", "default": 1.5},
    {"id": "f2", "name": "unité", "type": "string", "default": "V", "description": "unité affichée"},
    {"id": "f3", "name": "points", "type": "f64[]", "default": [1, 2]},
    {"id": "f4", "name": "origine", "type": "Point"},
    {"id": "f5", "name": "ok", "type": "bool", "default": True},
    {"id": "f6", "name": "n", "type": "i32", "default": 3}]}
# Mesure avant Point, qu'elle contient : l'ordre du fichier n'est pas celui des structs.
TYPES = [MESURE, POINT]
DEFAUT = '{valeur: 1.5, unité: "V", points: [1, 2], origine: {x: 0, y: -1}, ok: true, n: 3}'


def types_json(d, types):
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "types": types}, f, ensure_ascii=False)
    return d


def projet(root, vis, types=TYPES, **kw):
    return types_json(make_project(str(root), vis, **kw), types)


def verifie(root, vis, types=TYPES, **kw):
    code, out = cli("check", projet(root, vis, types, **kw))
    return code, out


def mesure(p, items=(), **pins):
    """Un « Assembler Mesure » : ses champs montrés sont ceux que l'on câble, plus items."""
    return p.bloc("bundle", {"type": "Mesure", "items": list(pins) + [i for i in items if i not in pins]},
                  **{k: v for k, v in pins.items()})


# --- l'exemple livré ------------------------------------------------------------------------------------------

def test_exemple_clusters(tmp_path):
    """DemoClusters : trois relevés d'un banc, chacun dans un cluster « Mesure » qui en contient un autre, vérifiés
    par un sous-VI ; le programme les affiche, les compte, et rend le relevé entier, un tableau de clusters."""
    import shutil
    from harness import ROOT
    d = str(tmp_path / "DemoClusters")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoClusters"), d)
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    u = '{voie: "U_alim", valeur: 5.02, unité: "V", limites: {min: 4.75, max: 5.25}, conforme: true}'
    i = '{voie: "I_repos", valeur: 0.31, unité: "A", limites: {min: 0.1, max: 0.25}, conforme: false}'
    t = '{voie: "T_carte", valeur: 71.5, unité: "°C", limites: {min: 0, max: 70}, conforme: false}'
    assert lignes == [u, i, t, f"relevé = [{u}, {i}, {t}]", "conformes = 1"], out
    # Le fichier des types est celui que l'outil écrirait lui-même : l'enregistrer par l'éditeur ne le change pas.
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        avant = f.read()
    with Server(workspace=str(tmp_path)) as srv:
        types = [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "DemoClusters"][0]["types"]
        assert srv.post("/api/project/types", {"project": "DemoClusters", "types": types})[0] == 200
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        assert f.read() == avant
    verifier = generated(d, "vi_Verifier.cpp")
    assert "    flt::Mesure bundle_b1 = mesure;\n    bundle_b1.conforme = " in verifier, verifier
    # Un seul « Désassembler » lit la valeur et les deux bornes, champs du champ « limites » (0.40).
    assert "    const double limites_min_u1 = mesure.limites.min_;\n    const double limites_max_u1 = mesure.limites.max_;\n" in verifier, verifier
    strict(d)


# --- assembler, désassembler, afficher ------------------------------------------------------------------------

def test_assembler_desassembler_afficher(tmp_path):
    """« Assembler » part des valeurs initiales du type et range ce que reçoivent ses champs montrés ;
    « Désassembler » rend les champs ; un cluster s'affiche, se compare, se range dans une variable ; ses champs
    peuvent être des clusters. Le code généré se compile sans avertissement."""
    p = Plan()
    m = mesure(p, f1=2.5, f2="mV")
    p.affiche((m, "out"))
    p.fil((m, "out"), (p.pose(wr(p.suivant(), "m", 0, 0)), "in"))
    u = p.bloc("unbundle", {"type": "Mesure", "items": ["f1", "f2", "f3", "f4", "f5", "f6"]}, o=(m, "out"))
    for champ, nom in (("f1", "valeur"), ("f2", "unité"), ("f3", "points"), ("f4", "origine"), ("f5", "ok"), ("f6", "n")):
        p.sortie(nom, (u, champ))
    y = p.bloc("unbundle", {"type": "Point", "items": ["y"]}, o=(u, "f4"))
    p.sortie("y", (y, "y"))
    vide = p.bloc("bundle", {"type": "Mesure", "items": []})
    p.sortie("défaut", (vide, "out"))
    p.sortie("égales", (p.bloc("cmp.eq", x=(m, "out"), y=(vide, "out")), "out"))
    p.sortie("la même", (p.bloc("cmp.eq", x=(m, "out"), y=(p.pose(rd(p.suivant(), "m", 0, 0)), "out")), "out"))
    # « à partir de » : la mesure, dont un seul champ change ; un entier câblé sur un champ flottant est converti.
    suite = p.bloc("bundle", {"type": "Mesure", "items": ["f1"]}, o=(m, "out"), f1=7)
    p.sortie("suite", (suite, "out"))
    nodes, wires, variables = p.vi()
    d = projet(tmp_path, {"Main": (nodes, wires, variables + [var("m", "m", "Mesure")])})
    lignes, out = lance(d)
    assert lignes[0] == '{valeur: 2.5, unité: "mV", points: [1, 2], origine: {x: 0, y: -1}, ok: true, n: 3}', out
    v = valeurs(lignes)
    assert v == {"valeur": "2.5", "unité": "mV", "points": "[1, 2]", "origine": "{x: 0, y: -1}", "ok": "true", "n": "3", "y": "-1",
                 "défaut": DEFAUT, "égales": "false", "la même": "true",
                 "suite": '{valeur: 7, unité: "mV", points: [1, 2], origine: {x: 0, y: -1}, ok: true, n: 3}'}, out
    code = generated(d)
    # Le cluster se déclare à ses valeurs initiales, puis reçoit ses champs ; ou part d'un autre.
    assert "    flt::Mesure bundle_n3{};\n    bundle_n3.valeur = 2.5;\n    bundle_n3.unite = std::string(\"mV\");\n" in code, code
    assert "    const flt::Mesure bundle_n15{};\n" in code, code
    assert "    flt::Mesure bundle_n23 = bundle_n3;\n    bundle_n23.valeur = static_cast<double>(7);\n" in code, code
    # Une sortie de « Désassembler » porte le nom de son champ.
    assert "const double valeur_n" in code and "const std::string unite_n" in code and "const flt::Point origine_n" in code, code
    assert '#include "fl_types.h"' in code
    header = generated(d, "fl_types.h")
    # Point avant Mesure, qui le contient ; les valeurs initiales sont celles des champs.
    assert header.index("struct Point {") < header.index("struct Mesure {"), header
    assert "// Mesure : une mesure et son contexte\nstruct Mesure {\n    double valeur = 1.5;\n" in header, header
    assert '    std::string unite = "V";   // « unité » : unité affichée\n' in header, header
    assert "    std::vector<double> points{1.0, 2.0};\n    flt::Point origine{};\n    bool ok = true;\n    int32_t n = 3;\n};" in header, header
    assert "fl_types.cpp" in generated(d, "CMakeLists.txt")
    strict(d)


def test_les_blocs_generiques(tmp_path):
    """Un cluster est une valeur : les blocs des tableaux, la comparaison, « Sélectionner », le texte d'un
    tableau, « Joindre » le prennent comme un nombre ou une chaîne."""
    p = Plan()
    a = mesure(p, f1=1.0)
    b = mesure(p, f1=2.0, f2="A")
    c = mesure(p, f1=3.0)
    t = p.bloc("arr.build", {"repeat": 2}, e=(a, "out"), e2=(b, "out"))
    p.sortie("taille", (p.bloc("arr.size", a=(t, "out")), "out"))
    valeur = lambda source: (p.bloc("unbundle", {"type": "Mesure", "items": ["f1"]}, o=source), "f1")
    p.sortie("second", valeur((p.bloc("arr.index", a=(t, "out"), i=1), "out")))
    # Hors du tableau : les valeurs initiales du type. (Le rang vient d'une entrée du VI : écrit en constante sur
    # un tableau lui-même constant, g++ 13 croit à tort l'accès possible, clusters ou chaînes, sous -Warray-bounds.)
    p.sortie("au-delà", (p.bloc("arr.index", a=(t, "out"), i=(p.pose(rd(p.suivant(), "loin", 0, 0)), "out")), "out"))
    plus = p.bloc("arr.append", a=(t, "out"), x=(c, "out"))
    p.sortie("ajouté", (p.bloc("arr.size", a=(plus, "out")), "out"))
    p.sortie("cherché", (p.bloc("arr.search", a=(plus, "out"), x=(c, "out")), "out"))
    p.sortie("absent", (p.bloc("arr.search", a=(t, "out"), x=(c, "out")), "out"))
    rempl = p.bloc("arr.replace", a=(t, "out"), i=0, x=(c, "out"))
    p.sortie("remplacé", valeur((p.bloc("arr.index", a=(rempl, "out"), i=0), "out")))
    renv = p.bloc("arr.reverse", a=(plus, "out"))
    p.sortie("renversé", valeur((p.bloc("arr.index", a=(renv, "out"), i=0), "out")))
    deux = p.bloc("arr.concat", a=(t, "out"), b=(plus, "out"))
    p.sortie("réunis", (p.bloc("arr.size", a=(deux, "out")), "out"))
    part = p.bloc("arr.subset", a=(deux, "out"), start=1, count=2)
    p.sortie("partie", (p.bloc("arr.size", a=(part, "out")), "out"))
    trois = p.bloc("arr.init", x=(b, "out"), n=3)
    p.sortie("initialisé", (p.bloc("arr.size", a=(trois, "out")), "out"))
    p.sortie("différents", (p.bloc("cmp.ne", x=(a, "out"), y=(b, "out")), "out"))
    p.sortie("un à un", (p.bloc("cmp.eq_each", x=(t, "out"), y=(rempl, "out")), "out"))
    choisi = p.bloc("cmp.select", t=(a, "out"), s=False, f=(b, "out"))
    p.sortie("choisi", valeur((choisi, "out")))
    points = p.bloc("arr.build", {"repeat": 2}, e=(p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=1.0), "out"),
                    e2=(p.bloc("bundle", {"type": "Point", "items": ["x", "y"]}, x=2.0, y=3.0), "out"))
    p.sortie("texte", (p.bloc("arr.to_string", a=(points, "out")), "out"))
    p.sortie("joints", (p.bloc("str.join", a=(points, "out"), sep=" ; "), "out"))
    p.fil((points, "out"), (p.pose(node(p.suivant(), "console.write", 0, 0)), "x"))
    nodes, wires, variables = p.vi()
    d = projet(tmp_path, {"Main": (nodes, wires, variables + [var("loin", "loin", "i32", "in", 9)])})
    lignes, out = lance(d)
    # « Écrire » ne passe pas à la ligne : son texte précède la première sortie.
    ecrit = "[{x: 1, y: -1}, {x: 2, y: 3}]"
    assert lignes[0].startswith(ecrit), out
    v = valeurs([lignes[0][len(ecrit):]] + lignes[1:])
    assert v == {"taille": "2", "second": "2", "au-delà": DEFAUT, "ajouté": "3", "cherché": "2", "absent": "-1", "remplacé": "3",
                 "renversé": "3", "réunis": "5", "partie": "2", "initialisé": "3", "différents": "true", "un à un": "[false, true]",
                 "choisi": "2", "texte": "[{x: 1, y: -1}, {x: 2, y: 3}]", "joints": "{x: 1, y: -1} ; {x: 2, y: 3}"}, out
    strict(d)


def test_ce_que_les_blocs_refusent(tmp_path):
    """Un cluster n'a pas d'ordre : ni tri, ni « plus grand ». Il n'est pas un nombre, ni une valeur simple
    qu'un fichier INI ou JSON sache écrire. Deux clusters de types différents ne se mélangent pas."""
    p = Plan()
    a = mesure(p)
    t = p.bloc("arr.build", {"repeat": 1}, e=(a, "out"))
    tri = p.bloc("arr.sort", a=(t, "out"))
    grand = p.bloc("cmp.gt", x=(a, "out"), y=(a, "out"))
    somme = p.bloc("num.add", x=(a, "out"), y=1.0)
    ini = p.bloc("ini.write", p="a.ini", section="s", key="k", value=(a, "out"))
    point = p.bloc("bundle", {"type": "Point", "items": []})
    melange = p.bloc("cmp.eq", x=(a, "out"), y=(point, "out"))
    dans = p.bloc("unbundle", {"type": "Point", "items": ["x"]}, o=(a, "out"))
    nodes, wires, variables = p.vi()
    code, out = verifie(tmp_path, {"Main": (nodes, wires, variables)})
    assert code == 1
    assert f"erreur [Main / {tri}] : « Trier » ne s'applique pas à des clusters : ils n'ont pas d'ordre." in out, out
    assert f"erreur [Main / {grand}] : « Supérieur ? » ne s'applique pas à des clusters : ils n'ont pas d'ordre." in out, out
    assert f"erreur [Main / {somme}] : Types incompatibles" in out and "reçu cluster « Mesure »" in out, out
    assert f"erreur [Main / {ini}] : Types incompatibles" in out and "attendu une chaîne, un flottant, un entier ou un booléen, reçu cluster « Mesure »" in out, out
    assert f"erreur [Main / {melange}] : Types incompatibles : les entrées de ce bloc doivent être de même nature (cluster « Mesure » et cluster « Point » reçus)." in out, out
    assert f"erreur [Main / {dans}] : Types incompatibles" in out and "attendu cluster « Point », reçu cluster « Mesure »" in out, out


# --- variables, bornes, globales, structures ------------------------------------------------------------------

def test_sous_vi_globales_et_bornes(tmp_path):
    """Un cluster passe par les bornes d'un sous-VI, par référence constante en entrée ; il se range dans une
    globale, constante ou non ; une entrée du VI principal part des valeurs initiales du type."""
    # Le sous-VI : une mesure et un gain en entrée ; la mesure, sa valeur multipliée, en sortie.
    enfant = Plan("c")
    lu = enfant.pose(rd(enfant.suivant(), "e", 0, 0))
    u = enfant.bloc("unbundle", {"type": "Mesure", "items": ["f1"]}, o=(lu, "out"))
    produit = enfant.bloc("num.mul", x=(u, "f1"), y=(enfant.pose(rd(enfant.suivant(), "g", 0, 0)), "out"))
    b = enfant.bloc("bundle", {"type": "Mesure", "items": ["f1"]}, o=(lu, "out"), f1=(produit, "out"))
    enfant.fil((b, "out"), (enfant.pose(wr(enfant.suivant(), "s", 0, 0)), "in"))
    nodes, wires, _ = enfant.vi()
    child = (nodes, wires, [var("e", "Entrée", "Mesure", "in"), var("g", "Gain", "f64", "in", 2.0), var("s", "Sortie", "Mesure", "out")])

    p = Plan()
    appel = p.bloc("subvi", {"vi": "Amplifier"}, e=(p.pose(rd(p.suivant(), "arg", 0, 0)), "out"), g=10.0)
    p.sortie("amplifiée", (appel, "s"))
    p.fil((appel, "s"), (p.pose(wr(p.suivant(), "gm", 0, 0)), "in"))
    relu = p.bloc("unbundle", {"type": "Mesure", "items": ["f1"]}, o=(p.pose(rd(p.suivant(), "gm", 0, 0)), "out"))
    p.sortie("globale", (relu, "f1"))
    p.sortie("constante", (p.pose(rd(p.suivant(), "gc", 0, 0)), "out"))
    p.sortie("tableau", (p.pose(rd(p.suivant(), "gt", 0, 0)), "out"))
    nodes, wires, variables = p.vi()
    main = (nodes, wires, variables + [var("arg", "mesure", "Mesure", "in")])
    d = projet(tmp_path, {"Main": main, "Amplifier": child},
               globals=[{"id": "gm", "name": "dernière", "type": "Mesure"}, {"id": "gc", "name": "repère", "type": "Point", "const": True},
                        {"id": "gt", "name": "suite", "type": "Point[]"}])
    lignes, out = lance(d)
    assert valeurs(lignes) == {"amplifiée": '{valeur: 15, unité: "V", points: [1, 2], origine: {x: 0, y: -1}, ok: true, n: 3}',
                               "globale": "15", "constante": "{x: 0, y: -1}", "tableau": "[]"}, out
    header = generated(d, "vi_Amplifier.h")
    assert '#include "fl_types.h"' in header and "void vi_Amplifier(const flt::Mesure& Entree, double Gain, flt::Mesure& Sortie);" in header, header
    gh, gc = generated(d, "fl_globals.h"), generated(d, "fl_globals.cpp")
    assert '#include "fl_types.h"' in gh and "extern flt::Mesure derniere;" in gh and "inline const flt::Point repere{};" in gh, gh
    assert "extern std::vector<flt::Point> suite;" in gh and "flt::Mesure derniere{};" in gc and "std::vector<flt::Point> suite;" in gc, gc
    # L'entrée du VI principal ne se lit pas sur la ligne de commande : elle part des valeurs initiales.
    assert "    const flt::Mesure mesure{};\n" in generated(d, "main.cpp"), generated(d, "main.cpp")
    code, aide = cli("run", d, "--", "--help")
    assert "--mesure" not in aide, aide
    strict(d)


def test_boucles_registres_et_conditions(tmp_path):
    """Un tunnel indexé parcourt un tableau de clusters et en construit un ; un registre à décalage garde un
    cluster d'un tour à l'autre ; une condition en rend un par ses deux cas."""
    # Pour chaque point du tableau : le point, dont y devient l'indice ; le registre garde celui d'abscisse la plus grande.
    corps = [
        node("u", "unbundle", 40, 40, type="Point", items=["x"]),
        node("b", "bundle", 160, 40, type="Point", items=["y"]),
        node("uk", "unbundle", 40, 140, type="Point", items=["x"]),
        node("gt", "cmp.gt", 160, 140),
        struct("si", "case", 280, 120, 200, 100, tunnels=[("a", "in", 30), ("b", "in", 60), ("r", "out", 40)],
               frames=[([], [wire("s1", ("si", "a"), ("si", "r"))]), ([], [wire("s2", ("si", "b"), ("si", "r"))])]),
    ]
    fils = [
        wire("l1", ("f", "tin"), ("u", "o")), wire("l2", ("f", "tin"), ("b", "o")), wire("l3", ("f", "i"), ("b", "y")),
        wire("l4", ("b", "out"), ("f", "tout")), wire("l5", ("f", "reg"), ("uk", "o")),
        wire("l6", ("u", "x"), ("gt", "x")), wire("l7", ("uk", "x"), ("gt", "y")), wire("l8", ("gt", "out"), ("si", "sel")),
        wire("l9", ("f", "tin"), ("si", "a")), wire("l10", ("f", "reg"), ("si", "b")), wire("l11", ("si", "r"), ("f", "reg")),
    ]
    boucle = struct("f", "for", 300, 40, 560, 280, tunnels=[("tin", "in", 40, "index"), ("tout", "out", 40, "index"), ("reg", "shift", 120)],
                    frames=[(corps, fils)])
    p = Plan()
    pts = p.bloc("arr.build", {"repeat": 3}, e=(p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=1.0), "out"),
                 e2=(p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=5.0), "out"),
                 e3=(p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=3.0), "out"))
    depart = p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=-1.0)
    nodes, wires, variables = p.vi()
    nodes = nodes + [boucle, wr("ws", "s", 1000, 60), wr("wm", "m", 1000, 160)]
    wires = wires + [wire("m1", (pts, "out"), ("f", "tin")), wire("m2", (depart, "out"), ("f", "reg")),
                     wire("m3", ("f", "tout"), ("ws", "in")), wire("m4", ("f", "reg"), ("wm", "in"))]
    d = projet(tmp_path, {"Main": (nodes, wires, variables + [var("s", "indexés", scope="out"), var("m", "le plus à droite", scope="out")])})
    lignes, out = lance(d)
    assert valeurs(lignes) == {"indexés": "[{x: 1, y: 0}, {x: 5, y: 1}, {x: 3, y: 2}]", "le plus à droite": "{x: 5, y: -1}"}, out
    code = generated(d)
    assert "std::vector<flt::Point>" in code and "flt::Point reg_f_reg = " in code, code
    strict(d)


def test_file_d_attente_et_variable_partagee(tmp_path):
    """Une file d'attente de clusters ; un cluster dans une variable que deux tâches mettent à jour, sous une
    section exclusive : aucune mise à jour ne se perd."""
    p = Plan()
    q = p.bloc("sync.queue_obtain", element=(p.bloc("bundle", {"type": "Point", "items": []}), "out"), max=4)
    d1 = p.bloc("sync.queue_put", queue=(q, "out"), value=(p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=1.0), "out"))
    d2 = p.bloc("sync.queue_put", queue=(d1, "out"), value=(p.bloc("bundle", {"type": "Point", "items": ["x"]}, x=2.0), "out"))
    r = p.bloc("sync.queue_take", queue=(d2, "out"))
    p.sortie("retiré", (r, "value"))
    reste = p.bloc("sync.queue_flush", queue=(r, "out"))
    p.sortie("reste", (reste, "items"))
    # Un notificateur de clusters, de même.
    n = p.bloc("sync.notifier_obtain", element=(p.bloc("bundle", {"type": "Point", "items": []}), "out"))
    envoi = p.bloc("sync.notifier_send", notifier=(n, "out"), value=(p.bloc("bundle", {"type": "Point", "items": ["y"]}, y=4.0), "out"))
    p.sortie("notifié", (p.bloc("sync.notifier_latest", notifier=(envoi, "out")), "value"))
    nodes, wires, variables = p.vi()
    d = projet(tmp_path / "file", {"Main": (nodes, wires, variables + [var("vq", "file", "queue<Point>"), var("vn", "avis", "notifier<Point[]>")])})
    lignes, out = lance(d)
    assert valeurs(lignes) == {"retiré": "{x: 1, y: -1}", "reste": "[{x: 2, y: -1}]", "notifié": "{x: 0, y: 4}"}, out
    assert "flrt::notifier_obtain<flt::Point>(" in generated(d), generated(d)
    assert "flrt::queue_obtain<flt::Point>(4," in generated(d) and "flrt::Queue<flt::Point>" in generated(d), generated(d)
    strict(d)

    def tache(nid, y, n=500):
        dedans = [rd(nid + "r", "m", 10, 30), node(nid + "u", "unbundle", 90, 30, type="Mesure", items=["f6"]), node(nid + "i", "num.inc", 190, 30),
                  node(nid + "b", "bundle", 280, 30, type="Mesure", items=["f6"]), wr(nid + "w", "m", 400, 30)]
        fils = [wire(nid + "1", (nid + "r", "out"), (nid + "u", "o")), wire(nid + "2", (nid + "u", "f6"), (nid + "i", "x")),
                wire(nid + "3", (nid + "r", "out"), (nid + "b", "o")), wire(nid + "4", (nid + "i", "out"), (nid + "b", "f6")),
                wire(nid + "5", (nid + "b", "out"), (nid + "w", "in"))]
        sec = struct(nid + "s", "exclusive", 30, 30, 500, 120, frames=[(dedans, fils)])
        boucle = struct(nid + "f", "for", 30, 30, 580, 180, frames=[([sec], [])])
        return task(nid, 30, y, 660, 240, [const(nid + "n", "i32", n, 5, 60), boucle], [wire(nid + "6", (nid + "n", "out"), (nid + "f", "n"))])

    fin = [rd("s2", "m", 20, 40), node("s3", "unbundle", 120, 40, type="Mesure", items=["f6"]), wr("s4", "t", 260, 40)]
    seq = struct("s1", "sequence", 10, 10, 800, 640, frames=[([tache("a", 20), tache("b", 280)], []),
                                                             (fin, [wire("s5", ("s2", "out"), ("s3", "o")), wire("s6", ("s3", "f6"), ("s4", "in"))])])
    d = projet(tmp_path / "partage", {"Main": ([seq], [], [var("m", "commune", "Mesure"), var("t", "total", scope="out")])})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes == ["total = 1003"], out
    assert "const flt::Mesure commune_ar = flrt::shared_get(commune);" in generated(d), generated(d)
    strict(d)


def test_noeud_de_code_matrice_et_complexe(tmp_path):
    """Un nœud de code C++ reçoit et rend des clusters : il en lit et en écrit les membres par leur nom. Un champ
    peut être une matrice ou un complexe : fl_types.h amène alors ce qu'il leur faut, tâches comprises."""
    types = [{"id": "t1", "kind": "cluster", "name": "Étalonnage", "fields": [
        {"id": "g", "name": "gain", "type": "mat", "default": [[1, 0], [0, 2]]},
        {"id": "z", "name": "impédance", "type": "c64", "default": [50, -1]},
        {"id": "s", "name": "série", "type": "string[]", "default": ["a", "b"]},
        {"id": "c", "name": "class", "type": "bool"},        # un mot du C++
        {"id": "m", "name": "min", "type": "i32", "default": 4},   # une macro de <windows.h>
        {"id": "e", "name": "é", "type": "f64"}, {"id": "e2", "name": "e", "type": "f64", "default": 2}]}]   # deux noms, un même identifiant
    code_node = node("k", "code", 300, 40, title="Doubler", text="r = e;\nr.min_ = e.min_ * 2;\nr.gain = e.gain * 2.0;\nr.e_2 = r.e + 1.0;",
                     inputs=[{"id": "i1", "name": "e", "type": "Étalonnage"}], outputs=[{"id": "o1", "name": "r", "type": "Étalonnage"}])
    tache = task("t", 40, 300, 300, 120, [const("tc", "i32", 1, 20, 30), show("tp", 120, 30)], [wire("tw", ("tc", "out"), ("tp", "x"))])
    nodes = [node("b", "bundle", 40, 40, type="Étalonnage", items=[]), code_node, wr("w", "s", 600, 40),
             node("u", "unbundle", 600, 140, type="Étalonnage", items=["g", "z", "m", "e2"]), wr("wz", "z", 800, 140), tache]
    wires = [wire(1, ("b", "out"), ("k", "i1")), wire(2, ("k", "o1"), ("w", "in")), wire(3, ("k", "o1"), ("u", "o")), wire(4, ("u", "z"), ("wz", "in"))]
    d = projet(tmp_path, {"Main": (nodes, wires, [var("s", "doublé", scope="out"), var("z", "z", scope="out")])}, types)
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert v["doublé"] == '{gain: [[2, 0], [0, 4]], impédance: 50-1i, série: ["a", "b"], class: false, min: 8, é: 0, e: 1}', out
    assert v["z"] == "50-1i", out
    header = generated(d, "fl_types.h")
    assert "struct Etalonnage {" in header and "    flrt::Matrix gain{{1.0, 0.0}, {0.0, 2.0}};\n" in header, header
    assert "    flrt::Complex impedance = flrt::Complex(50.0, -1.0);   // « impédance »\n" in header, header
    assert "    bool class_ = false;   // « class »\n    int32_t min_ = 4;   // « min »\n    double e = 0.0;   // « é »\n    double e_2 = 2.0;   // « e »\n" in header, header
    # La matrice est entière dans la struct : son en-tête, sous les réglages des fichiers des VI (ici, des tâches).
    assert '#ifndef FLRT_TASKS\n#define FLRT_TASKS' in header and '#include "fl_algebra.h"' in header and "#include <complex>" in header, header
    assert "void code_k(const flt::Etalonnage& e, flt::Etalonnage& r)" in generated(d), generated(d)
    strict(d)


# --- ce que l'analyse refuse ----------------------------------------------------------------------------------

def test_noeuds_et_types_declares_en_erreur(tmp_path):
    """Un type que le projet n'a pas, sur une variable, une globale, une broche de nœud de code, un nœud ; un
    champ que le type n'a pas, ou montré deux fois ; un champ montré d'« Assembler » sans fil."""
    code_node = node("k", "code", 300, 300, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "Absent"}], outputs=[])
    nodes = [
        node("a", "bundle", 40, 40, type="Mesure", items=["f1", "f9", "f2", "f2"]),
        node("b", "unbundle", 40, 200, type="Mesure", items=[]),
        node("c", "bundle", 40, 300, type="", items=[]),
        node("d", "unbundle", 40, 400, type="Parti", items=["f1"]),
        node("e", "unbundle", 40, 500, type="Mesure[]", items=["f1"]),
        code_node, rd("r", "v", 400, 40), show("s", 500, 40),
    ]
    wires = [wire(1, ("r", "out"), ("s", "x"))]
    code, out = verifie(tmp_path, {"Main": (nodes, wires, [var("v", "v", "Inconnu[]"), var("q", "q", "queue<Perdu>")])},
                        globals=[{"id": "g", "name": "g", "type": "Ailleurs"}])
    assert code == 1
    assert "erreur [Main / a] : Ce nœud montre un champ que le type « Mesure » n'a pas, ou n'a plus (« f9 ») : retirez-le du nœud." in out, out
    assert "erreur [Main / a] : Le champ « unité » figure deux fois sur ce nœud." in out, out
    assert "erreur [Main / a] : L'entrée « valeur » de « Assembler Mesure » n'est pas câblée." in out, out
    assert "erreur [Main / a] : L'entrée « unité » de « Assembler Mesure » n'est pas câblée." in out, out
    assert "à partir de" not in out, out   # cette entrée-là est facultative
    assert "erreur [Main / b] : Ce nœud ne montre aucun champ : choisissez-en un." in out, out
    assert "erreur [Main / b] : L'entrée « Mesure » de « Désassembler Mesure » n'est pas câblée." in out, out
    assert "erreur [Main / c] : Ce nœud ne désigne aucun type : choisissez un type du projet, ou créez-en un dans la page des types." in out, out
    assert "erreur [Main / d] : Le projet n'a pas de type « Parti » : choisissez-en un autre, ou créez-le dans la page des types." in out, out
    assert "erreur [Main / e] : Le projet n'a pas de type « Mesure[] »" in out, out
    assert "erreur [Main / k] : La broche « e » de ce nœud de code est d'un type que le projet n'a pas : « Absent »." in out, out
    assert "La variable « v » est d'un type que le projet n'a pas : « Inconnu ». Créez-le dans la page des types, ou choisissez-en un autre." in out, out
    assert "La variable « q » est d'un type que le projet n'a pas : « Perdu »." in out, out
    assert "La variable globale « g » est d'un type que le projet n'a pas : « Ailleurs »." in out, out


def test_types_json_en_erreur(tmp_path):
    """Ce qu'un types.json écrit à la main peut avoir de faux : l'analyse le dit, type par type, sans rien
    générer."""
    F = lambda fid, name, typ="f64", **kw: dict({"id": fid, "name": name, "type": typ}, **kw)
    T = lambda tid, name, fields, **kw: dict({"id": tid, "kind": "cluster", "name": name, "fields": fields}, **kw)
    cas = [
        ([T("t1", "mesure", [F("a", "a")])], "Le type « mesure » ne peut pas porter ce nom : un nom de type commence par une majuscule"),
        ([T("t1", "A<b>", [F("a", "a")])], "Le type « A<b> » ne peut pas porter ce nom"),
        ([T("t1", "", [F("a", "a")])], "Un type du projet n'a pas de nom."),
        ([T("t1", "A", [F("a", "a")]), T("t2", "A", [F("a", "a")])], "Deux types du projet portent le nom « A »."),
        ([T("t1", "Point 2D", [F("a", "a")]), T("t2", "Point_2D", [F("a", "a")])],
         "Les types « Point 2D » et « Point_2D » s'écrivent tous deux « Point_2D » en C++ : donnez-leur des noms plus différents."),
        ([T("t1", "A", [])], "Le type « A » n'a aucun champ : un cluster en a au moins un."),
        ([T("t1", "A", [F("a", "")])], "Un champ du type « A » n'a pas de nom."),
        ([T("t1", "A", [F("a", "x"), F("b", "x")])], "Deux champs du type « A » portent le nom « x »."),
        ([T("t1", "A", [F("a", "x", "flottant")])], "Le champ « x » du type « A » n'a pas de type valide (« flottant »)."),
        ([T("t1", "A", [F("a", "x", "auto")])], "Le champ « x » du type « A » n'a pas de type valide (« auto »)."),
        ([T("t1", "A", [F("a", "x", "Absent[]")])], "Le champ « x » du type « A » est d'un type que le projet n'a pas : « Absent »."),
        ([T("t1", "A", [F("a", "file", "queue<f64>")])],
         "Le champ « file » du type « A » : une file d'attente ne se range pas dans un cluster, dont les champs sont des valeurs."),
        ([T("t1", "A", [F("a", "verrou", "mutex")])], "Le champ « verrou » du type « A » : un verrou ne se range pas dans un cluster"),
        ([T("t1", "A", [F("a", "lui", "A")])], "Le type « A » se contient lui-même, par le champ « lui » : un cluster ne peut pas être l'un de ses propres champs."),
        ([T("t1", "A", [F("a", "b", "B[]")]), T("t2", "B", [F("a", "retour", "A")])],
         "Le type « A » se contient lui-même, par le champ « retour » du type « B »"),
        ([T("t1", "A", [F("o", "x")])], "Le champ « x » du type « A » a un identifiant qui ne convient pas (« o »)"),
        ([T("t1", "A", [F("un champ", "x")])], "Le champ « x » du type « A » a un identifiant qui ne convient pas (« un champ »)"),
        ([T("t1", "A", [F("a", "m", "mat", default=[[1, 2], [3]])])],
         "La valeur initiale du champ « m » du type « A » n'est pas une matrice : ses lignes doivent avoir la même longueur."),
    ]
    for k, (types, message) in enumerate(cas):
        code, out = verifie(tmp_path / str(k), {"Main": ([], [])}, types)
        assert code == 1 and "erreur : " + message in out, (message, out)
    # Rien ne se génère tant que les types sont en faute, même pour un VI qui ne s'en sert pas : le champ fautif
    # aurait un type de remplacement, que le programme ne doit pas prendre pour le bon.
    code, out = cli("gen", projet(tmp_path / "gen", {"Main": ([], [])}, [T("t1", "A", [F("a", "x", "flottant")])]))
    assert code != 0 and "Les types du projet contiennent des erreurs : corrigez-les avant de générer le code." in out, out
    assert not os.path.exists(tmp_path / "gen" / "P" / "build" / "gen" / "fl_types.h")

    # Une macro du projet du nom d'une struct ou d'un membre remplacerait ce nom dans le code des VI.
    d = projet(tmp_path / "macros", {"Main": ([], [])}, [T("t1", "Seuil", [F("a", "limite")])])
    with open(os.path.join(d, "macros.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "macros": [{"name": "Seuil", "value": "3"}, {"name": "limite", "value": "4"}]}, f)
    code, out = cli("check", d)
    assert code == 1, out
    assert "Le type « Seuil » s'écrit « Seuil » en C++, comme une macro du projet : le #define le remplacerait dans le code. Renommez l'un ou l'autre." in out, out
    assert "Le champ « limite » du type « Seuil » s'écrit « limite » en C++, comme une macro du projet" in out, out

    # Un fichier d'une version à venir, une sorte de type que cette version ne connaît pas, un type sans
    # identifiant : écartés, et dits.
    d = types_json(make_project(str(tmp_path / "futur"), {"Main": ([], [])}), [])
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 7, "types": [MESURE]}, f)   # 6 : un champ de dictionnaire (0.56)
    code, out = cli("check", d)
    assert "types.json : format plus récent que cette version de l'outil" in out, out
    d = projet(tmp_path / "sortes", {"Main": ([], [])}, [dict(POINT, kind="union"), {"kind": "cluster", "name": "Sans", "fields": []}, POINT])
    code, out = cli("check", d)
    assert code == 0, out
    assert "types.json : le type « Point » est d'une sorte que cette version de l'outil ne connaît pas (« union »), il est écarté" in out, out
    assert "types.json : type sans identifiant, ou identifiant en double" in out, out

    # Un bloc du projet ne peut pas déclarer une broche d'un type du projet.
    bloc = {"format": 1, "library": "p", "blocks": [{"id": "p.lire", "name": "Lire", "category": "Projet",
                                                       "inputs": [{"id": "m", "name": "m", "type": "Mesure"}], "outputs": [], "code": [";"]}]}
    d = projet(tmp_path / "bloc", {"Main": ([], [])}, blocs={"p.blocks.json": bloc})
    code, out = cli("check", d)
    assert "type inconnu « Mesure » pour la broche « m »" in out, out


def test_format_25(tmp_path):
    """Une variable d'un type du projet, une broche de nœud de code de ce type, un nœud « Assembler » ou
    « Désassembler » font un VI au format 25 ; sans eux, le format reste celui d'avant."""
    d = projet(tmp_path, {"Main": ([], [])})
    lu = lambda: json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))["format"]
    with Server(workspace=str(tmp_path)) as srv:
        save = lambda data: srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": dict({"format": 18, "description": ""}, **data)})[0]
        vide = {"nodes": [], "wires": []}
        for variable in ("Mesure", "Mesure[]", "queue<Point>"):
            assert save({"diagram": vide, "variables": [var("v1", "v", variable)]}) == 200 and lu() == 25, variable
        assert save({"diagram": vide, "variables": [var("v1", "v", "f64[]")]}) == 200 and lu() < 22
        for n in (node("n1", "bundle", 0, 0, type="Mesure", items=["f1"]), node("n1", "unbundle", 0, 0, type="Point", items=["x"]),
                  node("n1", "code", 0, 0, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "Point"}], outputs=[])):
            assert save({"diagram": {"nodes": [n], "wires": []}}) == 200 and lu() == 25, n
        assert save({"diagram": {"nodes": [node("n1", "code", 0, 0, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "f64"}], outputs=[])],
                                 "wires": []}}) == 200 and lu() < 22
    # Un fichier d'une version à venir n'est pas lu.
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- le champ d'un champ (0.40) -----------------------------------------------------------------------------------

RELEVE = {"id": "t3", "kind": "cluster", "name": "Relevé", "fields": [
    {"id": "a", "name": "mesure", "type": "Mesure"},
    {"id": "b", "name": "rang", "type": "i32", "default": 1},
    {"id": "c", "name": "points", "type": "Point[]"}]}


def test_champs_de_champs(tmp_path):
    """« Désassembler » lit le champ d'un champ d'un seul coup, à toute profondeur (« mesure.origine.y ») ;
    « Assembler » n'écrit que ce membre, le reste du cluster venant de « à partir de », ou des valeurs initiales.
    Un même « Désassembler » peut montrer un champ et l'un de ses sous-champs. Le code généré écrit le chemin des
    membres, et se compile sans avertissement."""
    p = Plan()
    neuf = p.bloc("bundle", {"type": "Relevé", "items": ["a.f4.x", "a.f2", "b"]}, **{"a.f4.x": 3.5, "a.f2": "mV", "b": 7})
    p.affiche((neuf, "out"))
    u = p.bloc("unbundle", {"type": "Relevé", "items": ["a.f4.y", "a.f4.x", "a.f2", "a.f4", "b"]}, o=(neuf, "out"))
    for champ, nom in (("a.f4.y", "y"), ("a.f4.x", "x"), ("a.f2", "unité"), ("a.f4", "origine"), ("b", "rang")):
        p.sortie(nom, (u, champ))
    # « à partir de » : le relevé, dont seule la valeur de la mesure change.
    suite = p.bloc("bundle", {"type": "Relevé", "items": ["a.f1"]}, o=(neuf, "out"), **{"a.f1": 9.25})
    p.sortie("suite", (suite, "out"))
    nodes, wires, variables = p.vi()
    d = projet(tmp_path, {"Main": (nodes, wires, variables)}, types=[RELEVE, MESURE, POINT])
    lignes, out = lance(d)
    m = '{valeur: 1.5, unité: "mV", points: [1, 2], origine: {x: 3.5, y: -1}, ok: true, n: 3}'
    assert lignes[0] == "{mesure: " + m + ", rang: 7, points: []}", out
    assert valeurs(lignes) == {"y": "-1", "x": "3.5", "unité": "mV", "origine": "{x: 3.5, y: -1}", "rang": "7",
                               "suite": "{mesure: " + m.replace("valeur: 1.5", "valeur: 9.25") + ", rang: 7, points: []}"}, out
    code = generated(d)
    assert f"    flt::Releve bundle_{neuf}{{}};\n    bundle_{neuf}.mesure.origine.x = 3.5;\n" in code, code
    assert f"    bundle_{neuf}.mesure.unite = std::string(\"mV\");\n    bundle_{neuf}.rang = 7;\n" in code, code
    assert f"    flt::Releve bundle_{suite} = bundle_{neuf};\n    bundle_{suite}.mesure.valeur = 9.25;\n" in code, code
    assert f"const double mesure_origine_y_{u} = bundle_{neuf}.mesure.origine.y;" in code, code
    assert f"const flt::Point mesure_origine_{u} = bundle_{neuf}.mesure.origine;" in code, code
    strict(d)


def test_ce_qu_un_chemin_refuse(tmp_path):
    """Un chemin ne descend que dans un cluster : ni dans un nombre, ni dans une énumération, ni dans un tableau
    de clusters, dont il faudrait un élément. Un champ que le type n'a plus est dit avec le chemin qui y mène.
    « Assembler » refuse un champ et l'un de ses sous-champs ; « Désassembler » les montre tous deux."""
    etat = {"id": "t4", "kind": "enum", "name": "État", "values": [{"id": "v1", "name": "Arrêt", "value": 0}]}
    suivi = {"id": "t5", "kind": "cluster", "name": "Suivi", "fields": [{"id": "e", "name": "état", "type": "État"}]}
    nodes = [
        node("a", "unbundle", 40, 40, type="Relevé", items=["a.f4.z"]),
        node("b", "unbundle", 40, 140, type="Relevé", items=["a.f1.x"]),
        node("c", "unbundle", 40, 240, type="Relevé", items=["c.x"]),
        node("d", "bundle", 40, 340, type="Relevé", items=["a.f4", "a.f4.x"]),
        node("e", "unbundle", 40, 440, type="Relevé", items=["a.f4", "a.f4.x"]),
        node("f", "unbundle", 40, 540, type="Relevé", items=["a.f4.x", "a.f4.x"]),
        node("g", "unbundle", 40, 640, type="Suivi", items=["e.v1"]),
        node("h", "unbundle", 40, 740, type="Relevé", items=["a.f9"]),
    ]
    code, out = verifie(tmp_path, {"Main": (nodes, [])}, types=[RELEVE, MESURE, POINT, etat, suivi])
    assert code == 1
    assert "erreur [Main / a] : Ce nœud montre un champ que le type « Point » n'a pas, ou n'a plus (« z », dans « mesure.origine.z ») : retirez-le du nœud." in out, out
    assert "erreur [Main / b] : « mesure.valeur » n'est pas un cluster : « mesure.valeur.x » ne désigne rien. Retirez-le du nœud." in out, out
    assert ("erreur [Main / c] : « points » est un tableau de clusters : ses champs ne se désignent pas sans un indice. "
            "Retirez « points.x » du nœud, ou indexez le tableau d'abord.") in out, out
    assert ("erreur [Main / d] : « mesure.origine » et « mesure.origine.x » se recouvrent : « Assembler » ne peut pas écrire un champ "
            "et l'un de ses sous-champs. Gardez l'un des deux.") in out, out
    assert "[Main / e] : « " not in out and "erreur [Main / e] : L'entrée « Relevé » de « Désassembler Relevé » n'est pas câblée." in out, out
    assert "erreur [Main / f] : Le champ « mesure.origine.x » figure deux fois sur ce nœud." in out, out
    assert "erreur [Main / g] : « état » n'est pas un cluster : « état.v1 » ne désigne rien. Retirez-le du nœud." in out, out
    assert "erreur [Main / h] : Ce nœud montre un champ que le type « Mesure » n'a pas, ou n'a plus (« f9 », dans « mesure.f9 ») : retirez-le du nœud." in out, out


def test_format_27(tmp_path):
    """Un « Assembler » ou un « Désassembler » qui montre le champ d'un champ fait un VI au format 27 ; qui ne
    montre que des champs du type lui-même, le format reste 25."""
    d = projet(tmp_path, {"Main": ([], [])}, types=[RELEVE, MESURE, POINT])
    lu = lambda: json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))["format"]
    with Server(workspace=str(tmp_path)) as srv:
        save = lambda n: srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": {"format": 18, "description": "", "diagram": {"nodes": [n], "wires": []}}})[0]
        for typ in ("bundle", "unbundle"):
            assert save(node("n1", typ, 0, 0, type="Relevé", items=["b", "a.f4.x"])) == 200 and lu() == 27, typ
            assert save(node("n1", typ, 0, 0, type="Relevé", items=["b", "a"])) == 200 and lu() == 25, typ


# --- l'API des types ------------------------------------------------------------------------------------------

def test_api_des_types(tmp_path):
    """Les types appartiennent au projet : la liste entière s'enregistre dans types.json, un champ par ligne. Un
    type qui change de nom entraîne tout ce qui le désigne ; un type encore employé ne se retire pas."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    fichier = os.path.join(d, "types.json")
    with Server(workspace=str(tmp_path)) as srv:
        state = lambda: [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "P"][0]
        poste = lambda types: srv.post("/api/project/types", {"project": "P", "types": types})
        assert state()["types"] == [] and not os.path.exists(fichier)
        assert poste(TYPES)[0] == 200
        assert state()["types"] == TYPES
        assert open(fichier, encoding="utf-8").read() == (
            '{\n  "format": 1,\n  "types": [\n    {\n'
            '      "id": "t2", "kind": "cluster", "name": "Mesure", "description": "une mesure et son contexte",\n'
            '      "fields": [\n'
            '        {"id": "f1", "name": "valeur", "type": "f64", "default": 1.5},\n'
            '        {"id": "f2", "name": "unité", "type": "string", "default": "V", "description": "unité affichée"},\n'
            '        {"id": "f3", "name": "points", "type": "f64[]", "default": [1, 2]},\n'
            '        {"id": "f4", "name": "origine", "type": "Point"},\n'
            '        {"id": "f5", "name": "ok", "type": "bool", "default": true},\n'
            '        {"id": "f6", "name": "n", "type": "i32", "default": 3}\n'
            '      ]\n    },\n    {\n'
            '      "id": "t1", "kind": "cluster", "name": "Point",\n'
            '      "fields": [\n'
            '        {"id": "x", "name": "x", "type": "f64"},\n'
            '        {"id": "y", "name": "y", "type": "f64", "default": -1}\n'
            '      ]\n    }\n  ]\n}\n')

        # Listes incohérentes : refusées sans rien écrire.
        F = lambda fid, name, typ="f64": {"id": fid, "name": name, "type": typ}
        T = lambda tid, name, fields: {"id": tid, "kind": "cluster", "name": name, "fields": fields}
        for bad, message in (
            ("pas une liste", "Liste de types attendue."),
            ([T("t1", "A", [F("a", "a")]), T("t1", "B", [F("a", "a")])], "identifiant en double"),
            ([{"kind": "cluster", "name": "A", "fields": []}], "sans identifiant"),
            ([dict(T("t1", "A", [F("a", "a")]), kind="union")], "Cette version connaît trois sortes de types : le cluster, l'énumération et la classe."),
            ([T("t1", "  ", [F("a", "a")])], "Un type doit avoir un nom."),
            ([T("t1", "mesure", [F("a", "a")])], "« mesure » ne convient pas : un nom de type commence par une majuscule"),
            ([T("t1", "f64", [F("a", "a")])], "« f64 » ne convient pas"),
            ([T("t1", "A[]", [F("a", "a")])], "« A[] » ne convient pas"),
            ([T("t1", "A", [F("a", "a")]), T("t2", "A", [F("a", "a")])], "Un type nommé « A » existe déjà dans ce projet."),
            ([T("t1", "Point 2D", [F("a", "a")]), T("t2", "Point_2D", [F("a", "a")])], "porteraient le même nom dans le code C++ (Point_2D)"),
            ([T("t1", "A", [])], "Le type « A » n'a aucun champ : un cluster en a au moins un."),
            ([T("t1", "A", [F("a", " ")])], "Un champ du type « A » n'a pas de nom."),
            ([T("t1", "A", [F("a", "x"), F("b", "x")])], "Deux champs du type « A » portent le nom « x »."),
            ([T("t1", "A", [F("a", "x"), F("a", "y")])], "Un champ ou une valeur n'a pas d'identifiant, ou deux d'un même type ont le même."),
            ([T("t1", "A", [F("a", "x", "auto")])], "Le type du champ « x » (« A ») n'est pas valide."),
            ([T("t1", "A", [F("a", "x", "Absent")])], "Le type du champ « x » (« A ») n'est pas valide."),
            ([T("t1", "A", [F("a", "x", "queue<f64>")])], "Le champ « x » (« A ») : une file d'attente ne se range pas dans un cluster"),
            ([T("t1", "A", [F("a", "x", "A[]")])], "Le type « A » se contiendrait lui-même, par le champ « x »."),
            ([T("t1", "A", [F("a", "b", "B")]), T("t2", "B", [F("a", "x", "A")])], "Le type « A » se contiendrait lui-même, par le champ « x » du type « B »."),
        ):
            code, res = poste(bad)
            assert code == 400 and message in res["error"], (message, res)
        assert state()["types"] == TYPES

        # Un VI, une globale et un autre type emploient « Point » ; il change de nom, puis « Mesure » aussi.
        vi = {"format": 18, "description": "", "variables": [var("v1", "p", "Point"), var("v2", "t", "Point[]"), var("v3", "q", "queue<Point[]>"),
                                                              var("v4", "m", "Mesure"), var("v5", "x", "f64")],
              "diagram": {"nodes": [node("n1", "bundle", 0, 0, type="Point", items=["x"]), node("n2", "unbundle", 0, 100, type="Mesure", items=["f4"]),
                                    node("n3", "code", 0, 200, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "Point[]"}],
                                         outputs=[{"id": "o1", "name": "r", "type": "f64"}])], "wires": []}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})[0] == 200
        assert srv.post("/api/project/globals", {"project": "P", "globals": [{"id": "g1", "name": "repère", "type": "Point"},
                                                                                {"id": "g2", "name": "seuil", "type": "f64"}]})[0] == 200
        assert srv.post("/api/project/globals", {"project": "P", "globals": [{"id": "g1", "name": "g", "type": "Absent"}]})[0] == 400

        # Encore employés, ils ne se retirent pas.
        code, res = poste([MESURE])
        assert code == 400 and "n'est pas valide" in res["error"], res   # un champ de « Mesure » est un « Point »
        sans_point = dict(MESURE, fields=[f for f in MESURE["fields"] if f["id"] != "f4"])
        code, res = poste([sans_point])
        assert code == 400 and res["error"] == "Le type « Point » est encore employé par la variable globale « repère ».", res
        assert srv.post("/api/project/globals", {"project": "P", "globals": [{"id": "g2", "name": "seuil", "type": "f64"}]})[0] == 200
        code, res = poste([sans_point])
        assert code == 400 and res["error"] == "Le type « Point » est encore employé par le VI « Main ».", res
        assert srv.post("/api/project/globals", {"project": "P", "globals": [{"id": "g1", "name": "repère", "type": "Point"},
                                                                                {"id": "g2", "name": "seuil", "type": "f64"}]})[0] == 200

        sommet = dict(POINT, name="Sommet")
        assert poste([MESURE, sommet])[0] == 200   # « Mesure » dit encore « Point » : le serveur suit le nouveau nom
        types = state()["types"]
        assert types[1]["name"] == "Sommet" and [f["type"] for f in types[0]["fields"] if f["id"] == "f4"] == ["Sommet"], types
        saved = json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))
        assert [v["type"] for v in saved["variables"]] == ["Sommet", "Sommet[]", "queue<Sommet[]>", "Mesure", "f64"], saved
        props = {n["id"]: n["props"] for n in saved["diagram"]["nodes"]}
        assert props["n1"]["type"] == "Sommet" and props["n2"]["type"] == "Mesure" and props["n3"]["inputs"][0]["type"] == "Sommet[]", props
        assert props["n3"]["outputs"][0]["type"] == "f64" and props["n1"]["items"] == ["x"]
        assert [g["type"] for g in state()["globals"]] == ["Sommet", "f64"]
        assert srv.post("/api/check", {"project": "P", "overrides": {}})[1]["diagnostics"] != []   # les nœuds ne sont pas câblés…
        assert not [x for x in srv.post("/api/check", {"project": "P", "overrides": {}})[1]["diagnostics"] if "n'a pas" in x["message"] and "type" in x["message"]]

        # Deux noms échangés d'un coup ne se suivent pas : en deux temps.
        code, res = poste([dict(types[0], name="Sommet"), dict(types[1], name="Mesure")])
        assert code == 400 and "faites-le en deux temps" in res["error"], res

        # La page des types montre le code : les deux fichiers.
        code, res = srv.post("/api/codegen", {"project": "P", "vi": "Main", "overrides": {}, "types": True})
        assert code == 200 and [f["name"] for f in res["files"]] == ["fl_types.h", "fl_types.cpp"], res
        assert "struct Sommet {" in res["files"][0]["content"] and "bool operator==(const Sommet& a, const Sommet& b)" in res["files"][1]["content"]

        # Plus rien ne les emploie : ils se retirent, et le fichier avec le dernier.
        vide = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vide})[0] == 200
        assert srv.post("/api/project/globals", {"project": "P", "globals": []})[0] == 200
        assert poste([])[0] == 200 and not os.path.exists(fichier) and state()["types"] == []
