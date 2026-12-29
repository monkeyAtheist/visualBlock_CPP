"""Un tableur et un arbre, dans le cœur : les deux formes d'éléments arrivées avec le format 8 de vue.ihm.json (« table »,
« tree »). Le tableur montre un tableau à une ou deux dimensions, une matrice, un dictionnaire, une valeur par case ; ce
que l'outil lit de sa fiche va tel quel à la page. L'arbre montre un texte, le nom d'une de ses branches : ce que l'outil
lit de celles que sa fiche dessine (« nodes »), ce qu'il en écarte et ce qu'il en refuse — les règles sont celles de
l'éditeur et de la page (branchesOf, web/js/tree.js), et l'essai les joue des deux côtés —, et la variable qui les donne
en marche (« more »). Puis le programme : une case réglée, une branche choisie sont des réglages comme les autres, que le
diagramme lit et que la structure d'événements entend, et ses réglages s'écrivent par un nœud « Propriétés ».

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. Ce que calculent les deux modules de la page est essayé par
tests/editeur.test.mjs ; la page dans un navigateur et les éditeurs, par tests/test_ui_vue_tableur.py et
tests/test_ui_vue_arbre.py. L'exemple DemoVueTableur est joué ici sans fenêtre, par ses variables.

    python3 -m pytest tests/test_vue_tableur.py
"""
import json
import os
import shutil
import subprocess

from harness import ROOT, Server
from test_core import cli, node, wire
from test_evenements import cadre, change, fin, plus_un, sorties_de, structure, tourne
from test_face_avant import genere, projet
from test_globales_ihm import globales
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI as PRIS
from test_proprietes import prop
from test_rappels import execute, quitter
from test_variables import const, rd, var, wr
from test_vue_ecrans import roles
from test_vue_web import lit, verifie, vue, vue_json

EXEMPLE = os.path.join(ROOT, "examples", "DemoVueTableur")
# Ce que mesure le banc d'essai : une voie a un nom, une valeur, un état, un mode (une énumération), un rang, et une
# origine — un cluster dans le cluster, que le tableur montre sans l'éditer.
TYPES = [
    {"id": "t1", "kind": "cluster", "name": "Voie", "fields": [
        {"id": "nom", "name": "nom", "type": "string", "default": "voie"}, {"id": "val", "name": "valeur", "type": "f64"}, {"id": "act", "name": "active", "type": "bool", "default": True},
        {"id": "mode", "name": "mode", "type": "Mode"}, {"id": "rang", "name": "rang", "type": "i32"}, {"id": "or", "name": "origine", "type": "Point"}]},
    {"id": "t2", "kind": "cluster", "name": "Point", "fields": [{"id": "x", "name": "x", "type": "f64"}, {"id": "y", "name": "y", "type": "f64"}]},
    {"id": "t3", "kind": "enum", "name": "Mode", "values": [{"id": "m0", "name": "Arrêt", "value": 0}, {"id": "m1", "name": "Manuel", "value": 1}, {"id": "m2", "name": "Auto", "value": 2}]},
]
# Les voies que l'essai donne au programme, telles que sa page les écrit : un tableau de clusters part toujours vide.
VOIES = [{"nom": "Moteur", "valeur": 12.5, "active": True, "mode": "Auto", "rang": 1, "origine": {"x": 1, "y": 2}},
         {"nom": "Pompe", "valeur": -3.25, "active": False, "mode": "Manuel", "rang": 2, "origine": {"x": 0, "y": 0}},
         {"nom": "Vanne", "valeur": 1000, "active": True, "mode": "Arrêt", "rang": 3, "origine": {"x": 5, "y": -1}}]
# Ce que le diagramme recopie à chaque tour, une entrée dans une sortie : [identifiant, nom, type, valeur de départ].
COPIES = [("voies", "voies", "Voie[]", None), ("grille", "grille", "f64[][]", [[1, 2, 3], [4, 5.5, 6]]), ("mots", "mots", "string[]", ["un", "deux"]),
          ("seuils", "seuils", "dict<string,f64>", {"bas": 1, "haut": 9.5}), ("choix", "choix", "string", ""), ("chemins", "chemins", "string[]", [])]
ARBRE = [
    {"id": "moteur", "title": "Moteur", "open": True, "items": [{"id": "vitesse", "title": "Vitesse"}, {"id": "couple", "title": "Couple", "dimmed": True}]},
    {"id": "pompe", "title": "Pompe", "items": [{"id": "debit", "title": "Débit"}, {"id": "pression", "title": "Pression", "items": [{"id": "amont"}, {"id": "aval"}]}]},
    {"id": "journal", "title": "Journal"},
]


def releve():
    """Un VI qui tourne : il recopie chaque entrée (« voies ») dans une sortie (« voies lues »), compte ses « tours », et finit
    quand « arrêter » est vrai."""
    dedans, fils, variables = [], [], []
    for k, (vid, nom, typ, valeur) in enumerate(COPIES):
        dedans += [rd("r" + vid, vid, 40, 40 + 60 * k), wr("w" + vid, "lu" + vid, 300, 40 + 60 * k)]
        fils.append(wire(k + 1, ("r" + vid, "out"), ("w" + vid, "in")))
        variables += [var(vid, nom, typ, "in", valeur), var("lu" + vid, nom + " lu", typ, "out")]
    y = 40 + 60 * len(COPIES)
    dedans += [wr("wt", "tours", 300, y), rd("ra", "arreter", 40, y + 60), node("c5", "const.i32", 40, y + 120, value=5), node("at", "time.wait", 200, y + 120)]
    fils += [wire(90, ("L", "i"), ("wt", "in")), wire(91, ("ra", "out"), ("L", "stop")), wire(92, ("c5", "out"), ("at", "ms"))]
    variables += [var("tours", "tours", "i32", "out", 0), var("arreter", "arrêter", "bool", "in", False)]
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 560, "h": y + 200, "tunnels": [], "frames": [{"nodes": dedans, "wires": fils}]}
    return [L], [], variables


def modele(elements, **autre):
    return {"format": 8, "window": {"title": "Relevé", "w": 760, "h": 520, "stop": "arrêter", **autre.pop("window", {})}, "items": elements, **autre}


# La vue d'essai : un tableur de chaque sorte de valeur, et deux arbres — l'un dessiné, l'autre que donne « chemins ».
ELEMENTS = [
    {"id": "voies", "kind": "table", "var": "voies", "x": 20, "y": 10, "w": 460, "h": 150},
    {"id": "lues", "kind": "table", "var": "luvoies", "x": 20, "y": 180, "w": 460, "h": 130},
    {"id": "grille", "kind": "table", "var": "grille", "x": 20, "y": 330, "w": 220, "h": 130},
    {"id": "seuils", "kind": "table", "var": "seuils", "x": 260, "y": 330, "w": 220, "h": 130},
    {"id": "plan", "kind": "tree", "var": "choix", "x": 500, "y": 10, "w": 240, "h": 180, "nodes": ARBRE},
    {"id": "chemins", "kind": "table", "var": "chemins", "x": 500, "y": 210, "w": 240, "h": 110},
    {"id": "suivi", "kind": "tree", "var": "luchoix", "x": 500, "y": 340, "w": 240, "h": 120, "more": ["chemins"]},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 470, "text": "Arrêter"},
]


def tableurs(root, elements=None, fichiers=None, nom="Releve", **autre):
    """Un projet dont le VI principal est « releve », et dont la vue web a ces éléments."""
    return vue(projet(root, {"Main": releve()}, types=TYPES, nom=nom), modele(ELEMENTS if elements is None else elements, **autre), fichiers or {})


VUE = "ihm/principale/vue.ihm.json"
ARBRE_A = VUE + " : l'arbre « a »"
LA_VUE = "La vue web « principale »"
NOM = " ne convient pas au nom d'une branche (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »). Elle est ignorée, avec celles qu'elle contient."


def elements_de(d):
    return {x["id"]: x for x in vue_json(d)["items"]}


def arbre(**autre):
    """Les éléments d'une vue qui n'a qu'un arbre, « a », de la commande « choix »."""
    return [{"id": "a", "kind": "tree", "var": "choix", "x": 0, "y": 0, **autre}]


def comprises(element):
    """Les branches que l'éditeur et la page comprennent d'un arbre (branchesOf, web/js/tree.js), écrites comme l'outil les
    écrit : une branche qui n'en contient pas n'en dit pas."""
    script = ("import { branchesOf } from './web/js/tree.js';"
              "const sans = ({ items, ...b }) => (items.length ? { ...b, items: items.map(sans) } : b);"
              "process.stdout.write(JSON.stringify(branchesOf(JSON.parse(process.argv[1])).map(sans)));")
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(element)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# --- ce que l'outil lit, ce qu'il génère ------------------------------------------------------------------------------------

def test_une_vue_a_tableur_et_a_arbre(tmp_path):
    """Un modèle qui a des tableurs et des arbres se vérifie sans une remarque. vue.json porte chacun tel que le modèle le
    dit — sa place, ses colonnes, ses branches, la variable qui les donne par son identifiant —, et les types du projet,
    d'où la page tire les colonnes d'un cluster ; il sert les deux modules qui les dessinent. Rien d'autre ne change dans
    le programme : le C++ du diagramme est celui de la même vue avec d'autres formes."""
    colonnes = [{"id": "act", "title": "En service", "w": 90}, {"id": "nom"}, {"id": "or", "hidden": True}]
    elements = [{**e, **({"cols": colonnes, "rowNums": False, "stripes": True} if e["id"] == "lues" else {}), **({"more": ["mots"], "sep": "."} if e["id"] == "suivi" else {})} for e in ELEMENTS]
    d = tableurs(tmp_path, elements)
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0, out
    v, lus = vue_json(d), elements_de(d)
    assert v["drawn"] is True and [(x["id"], x["kind"], x["var"]) for x in v["items"]] == [(x["id"], x["kind"], x["var"]) for x in ELEMENTS]
    assert lus["voies"] == {"id": "voies", "kind": "table", "var": "voies", "x": 20, "y": 10, "w": 460, "h": 150}
    assert lus["lues"] == {"id": "lues", "kind": "table", "var": "luvoies", "x": 20, "y": 180, "w": 460, "h": 130, "cols": colonnes, "rowNums": False, "stripes": True}
    assert lus["plan"] == {"id": "plan", "kind": "tree", "var": "choix", "x": 500, "y": 10, "w": 240, "h": 180, "nodes": ARBRE}
    assert lus["suivi"] == {"id": "suivi", "kind": "tree", "var": "luchoix", "x": 500, "y": 340, "w": 240, "h": 120, "more": ["mots"], "sep": "."}
    assert [(t["name"], [f["name"] for f in t.get("fields", [])]) for t in v["types"]] == [
        ("Voie", ["nom", "valeur", "active", "mode", "rang", "origine"]), ("Point", ["x", "y"]), ("Mode", [])]
    assert roles(d)["voies"] == "control" and roles(d)["luvoies"] == "indicator" and roles(d)["mots"] == "control"
    assert all(f"filaire/js/{module}.js" in genere(d, "fl_ihm_page.cpp") for module in ("table", "tree"))
    # La même vue, chaque élément sous une forme d'avant : le même C++.
    avant = {"voies": "text", "lues": "text", "grille": "text", "seuils": "text", "chemins": "text", "plan": "text", "suivi": "text", "arret": "button"}
    autre = tableurs(tmp_path / "avant", [{k: x for k, x in {**e, "kind": avant[e["id"]]}.items() if k not in ("nodes", "more")} for e in ELEMENTS])
    assert verifie(autre) == (0, [], []) and cli("gen", autre)[0] == 0
    assert genere(autre, "face_Main.cpp") == genere(d, "face_Main.cpp")
    # L'éditeur et la page comprennent les mêmes branches que l'outil.
    assert comprises(lus["plan"]) == ARBRE == comprises(ELEMENTS[4])


def test_le_modele_tel_que_l_outil_l_ecrit(tmp_path):
    """L'outil écrit le modèle à sa façon : chaque élément sur sa ligne, ses clés connues d'abord, puis ses réglages tels
    qu'ils sont dits — les colonnes d'un tableur compris. Une branche s'écrit nom, titre sans blancs autour — absent s'il est
    vide —, « dimmed » si elle est grisée, « open » si elle est ouverte au départ, puis ses branches, et rien de ce qu'on n'y
    connaît pas. Le format est 8 dès que la vue a un tableur ou un arbre — une version d'avant les écarterait en lisant — et
    reste celui d'avant pour toute autre vue."""
    d = tableurs(tmp_path, [])
    items = [
        {"kind": "table", "stripes": True, "var": "voies", "h": 120, "y": 5, "x": 10, "w": 300, "cols": [{"title": "Nom", "id": "nom", "w": 90}], "id": "t"},
        {"kind": "tree", "nodes": [{"title": "  Moteur ", "couleur": "rouge", "open": True, "id": "moteur", "items": [{"id": "vitesse", "title": " ", "dimmed": True}, {"id": "couple", "open": False}]},
                                   {"items": [], "id": "journal"}], "var": "choix", "y": 5, "x": 330},
    ]
    with Server(workspace=str(tmp_path)) as srv:
        ecrit = lambda m: (srv.post("/api/view/save", {"project": "Releve", "model": m, "digest": ""})[0], lit(d, "ihm", "principale", "vue.ihm.json"))  # noqa: E731
        code, texte = ecrit({"window": {"w": 500, "h": 300}, "items": items})
        assert code == 200 and texte == """{
  "format": 8,
  "window": {"w": 500, "h": 300},
  "items": [
    {"id": "t", "kind": "table", "var": "voies", "x": 10, "y": 5, "w": 300, "h": 120, "stripes": true, "cols": [{"title": "Nom", "id": "nom", "w": 90}]},
    {"id": "e1", "kind": "tree", "var": "choix", "x": 330, "y": 5, "nodes": [{"id": "moteur", "title": "Moteur", "open": true, "items": [{"id": "vitesse", "dimmed": true}, {"id": "couple"}]}, {"id": "journal"}]}
  ]
}
"""
        # Relu, il est ce que l'outil a écrit ; enregistré tel qu'il a été relu, il ne change pas d'un octet.
        code, relue = srv.get("/api/view?project=Releve")
        assert code == 200 and relue["model"] == json.loads(texte) and ecrit(relue["model"]) == (200, texte)
        # Le format suit ce que la vue a : l'une ou l'autre des deux formes, ou aucune.
        format_de = lambda *e: json.loads(ecrit({"items": list(e)})[1])["format"]  # noqa: E731
        assert (format_de(items[0]), format_de(items[1]), format_de({"id": "x", "kind": "text", "var": "choix", "x": 0, "y": 0})) == (8, 8, 2)
        assert format_de({"id": "b", "kind": "menu", "x": 0, "y": 0}) == 6 and format_de({"id": "g", "kind": "gauge", "var": "tours", "x": 0, "y": 0}) == 4


# --- ce que l'onglet « Erreurs » en dit -------------------------------------------------------------------------------------

def test_ce_qu_un_tableur_montre(tmp_path):
    """Un tableur convient à ce qui se range en lignes — un tableau à une ou deux dimensions, de n'importe quoi, clusters
    compris, une matrice, un dictionnaire —, qu'on le règle ou que le programme l'écrive. À un nombre, à un texte, à un
    booléen, à un cluster seul, il ne convient pas : l'outil le dit, et l'élément prend la forme d'office de son type. Un
    arbre, lui, ne convient qu'à un texte."""
    sortes = [("t_clusters", "Voie[]"), ("t_reels", "f64[]"), ("t_modes", "Mode[]"), ("t_grille", "string[][]"), ("t_mat", "mat"), ("t_dict", "dict<i32,Voie>")]
    seules = [("s_reel", "f64", "un champ"), ("s_texte", "string", "un champ de texte"), ("s_bool", "bool", "un bouton"), ("s_voie", "Voie", "un groupe")]
    for role in ("in", "out"):
        variables = [var(nom, nom, sorte, role, [] if sorte == "mat" else None) for nom, sorte, *_ in [*sortes, *seules]]
        elements = [{"id": x["id"], "kind": "table", "var": x["id"], "x": 0, "y": 40 * k} for k, x in enumerate(variables)]
        d = vue(projet(tmp_path / role, {"Main": ([], [], variables)}, types=TYPES), {"format": 8, "items": elements}, {})
        code, erreurs, dits = verifie(d)
        assert code == 0 and erreurs == [] and len(dits) == len(seules), dits
        for (nom, _, _), dit in zip(seules, dits):
            assert dit.startswith(f"{LA_VUE} : l'élément « {nom} » (un tableur) ne convient pas à « {nom} » (") and "il est dessiné comme " in dit, dit
    assert [dit.split("il est dessiné comme ")[1].split(".")[0] for dit in dits] == ["un afficheur", "un afficheur de texte", "un voyant", "un groupe"]
    d = tableurs(tmp_path / "arbres", [{"id": "e" + nom, "kind": "tree", "var": nom, "x": 0, "y": 0, "nodes": ARBRE} for nom in ("choix", "luchoix", "mots", "tours", "seuils")])
    code, erreurs, dits = verifie(d)
    assert (code, erreurs) == (0, []) and [dit.split("»")[1].split("«")[1].strip() for dit in dits] == ["emots", "etours", "eseuils"]
    assert all("(un arbre) ne convient pas à" in dit for dit in dits)


def test_ce_qu_un_arbre_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement, et la fenêtre s'en passe : une branche qui ne dit pas son nom ; un nom
    qui ne convient pas — la règle est celle du nom d'un élément — ; un nom qui sert deux fois dans l'arbre, où que ce soit :
    la variable de l'arbre ne les distinguerait pas ; ce que contient une branche du huitième étage. Une branche écartée
    l'est avec celles qu'elle contient. Un arbre sans aucune branche, et sans variable qui les donne, ne montre rien. De ce
    que l'outil garde, l'éditeur et la page comprennent la même chose."""
    d = tableurs(tmp_path, arbre(nodes=[
        {"title": "Sans nom", "items": [{"id": "perdue"}]}, "texte", {"id": "é1"}, {"id": "filaire-x"},
        {"id": "moteur", "title": " Moteur ", "couleur": "x", "dimmed": False, "open": True, "items": [{"id": "vitesse"}, {"id": "moteur"}, {"id": "vitesse", "title": "Encore", "items": [{"id": "aussi"}]}]},
        {"id": "vitesse"}, {"id": "seule", "items": []}]))
    sans, deux = " : une branche ne dit pas son nom (« id »). Elle est ignorée, avec celles qu'elle contient.", " sert deux fois, et la variable de l'arbre ne les distinguerait pas. La seconde branche est ignorée, avec celles qu'elle contient."
    assert verifie(d) == (0, [], [ARBRE_A + sans, ARBRE_A + sans, f"{ARBRE_A} : « é1 »{NOM}", f"{ARBRE_A} : « filaire-x »{NOM}",
                                  f"{ARBRE_A} : le nom « moteur »{deux}", f"{ARBRE_A} : le nom « vitesse »{deux}", f"{ARBRE_A} : le nom « vitesse »{deux}"])
    assert cli("gen", d)[0] == 0
    garde = [{"id": "moteur", "title": "Moteur", "open": True, "items": [{"id": "vitesse"}]}, {"id": "seule"}]
    assert elements_de(d)["a"]["nodes"] == garde == comprises(elements_de(d)["a"])
    # Un nom repris, un nom absent : l'éditeur et la page les écartent déjà du modèle tel qu'il est écrit.
    repris = {"nodes": [{"title": "x"}, {"id": "a", "items": [{"id": "b", "items": [{"id": "c"}]}, {"id": "a"}]}, {"id": "c"}, {"id": "b"}, {"id": "e"}]}
    d = tableurs(tmp_path / "repris", arbre(**repris))
    assert verifie(d)[:2] == (0, []) and cli("gen", d)[0] == 0 and elements_de(d)["a"]["nodes"] == comprises(repris) == [{"id": "a", "items": [{"id": "b", "items": [{"id": "c"}]}]}, {"id": "e"}]
    # Neuf étages : le dernier est ignoré, des deux côtés.
    profonde = lambda n: [{"id": f"n{n}", **({"items": profonde(n - 1)} if n > 1 else {})}]  # noqa: E731
    d = tableurs(tmp_path / "profond", arbre(nodes=profonde(9)))
    assert verifie(d) == (0, [], [ARBRE_A + " : la branche « n2 » est au dernier des 8 étages qu'un arbre peut avoir. Celles qu'elle contient sont ignorées."])
    assert cli("gen", d)[0] == 0 and elements_de(d)["a"]["nodes"] == comprises({"nodes": profonde(9)}) and '"n1"' not in json.dumps(elements_de(d))
    # Rien à montrer.
    d = tableurs(tmp_path / "vide", arbre() + [{"id": "creux", "kind": "tree", "var": "luchoix", "x": 0, "y": 200, "nodes": [{"title": "x"}]}])
    rien = " n'a aucune branche (« nodes »), et aucune variable ne les donne (« more ») : il ne montre rien."
    assert verifie(d) == (0, [], [ARBRE_A + rien, f"{VUE} : l'arbre « creux »{sans}", f"{VUE} : l'arbre « creux »{rien}"])
    assert cli("gen", d)[0] == 0 and "nodes" not in elements_de(d)["creux"]


def test_cinq_cents_branches(tmp_path):
    """La fiche d'un arbre dessine cinq cents branches au plus, tous étages compris : au-delà, le projet ne se construit pas,
    et l'arbre le dit une fois. Deux arbres comptent chacun pour lui."""
    branches = lambda n, debut="b": [{"id": f"{debut}{k}", "items": [{"id": f"{debut}{k}-1"}]} for k in range(n // 2)]  # noqa: E731
    d = tableurs(tmp_path, arbre(nodes=branches(500)) + [{"id": "autre", "kind": "tree", "var": "luchoix", "x": 0, "y": 200, "nodes": branches(300, "c")}])
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0 and len(elements_de(d)["a"]["nodes"]) == 250
    assert verifie(tableurs(tmp_path / "trop", arbre(nodes=branches(504))))[:2] == (1, [ARBRE_A + " a plus de 500 branches."])


def test_d_ou_viennent_les_branches(tmp_path):
    """La variable qui donne les branches d'un arbre (« more ») est un tableau de textes, un chemin par texte : une commande
    ou un indicateur, de n'importe quelle portée, nommée par son nom ou par son identifiant ; une seule, la première. La vue
    la lie avec l'arbre : la page la reçoit, qu'un autre élément la montre ou non. D'un autre type, elle ne convient pas,
    l'outil le dit et s'en passe ; un nom que le VI n'a pas est une erreur."""
    for k, (dite, lue) in enumerate([("chemins", "chemins"), ("chemins lu", "luchemins"), ("mots", "mots")]):
        d = tableurs(tmp_path / str(k), arbre(more=[dite, "grille"] if dite != "mots" else [dite, "chemins"]))
        code, erreurs, dits = verifie(d)
        assert (code, erreurs) == (0, []) and len(dits) == (0 if dite == "mots" else 1), dits
        assert cli("gen", d)[0] == 0 and elements_de(d)["a"]["more"] == [lue] and roles(d)[lue] == ("indicator" if lue.startswith("lu") else "control")
    for k, (nom, sorte) in enumerate([("voies", "tableau de clusters « Voie »"), ("choix lu", "chaîne"), ("grille", "tableau à 2 dimensions de flottants (DBL)"), ("seuils", "dictionnaire chaîne → flottant (DBL)")]):
        d = tableurs(tmp_path / f"autre{k}", arbre(more=[nom], nodes=ARBRE))
        assert verifie(d) == (0, [], [f"{LA_VUE} : l'élément « a » (un arbre) prend ses branches de « {nom} » ({sorte}) : il faut un tableau de textes, un chemin par branche (« Moteur/Vitesse »). Ce réglage est ignoré."])
        assert cli("gen", d)[0] == 0 and "more" not in elements_de(d)["a"] and elements_de(d)["a"]["nodes"] == ARBRE      # il garde celles de sa fiche
    assert verifie(tableurs(tmp_path / "inconnue", arbre(more=["rien"])))[:2] == (
        1, [f"{LA_VUE} : l'élément « a » (un arbre) prend ses branches de « rien » : le VI principal « Main » n'a pas de variable « rien » (ni de ce nom, ni de cet identifiant)."])
    # Une variable locale, une globale du projet.
    noeuds, fils, variables = releve()
    d = vue(projet(tmp_path / "locale", {"Main": (noeuds, fils, variables + [var("plan", "plan", "string[]", "local", ["a/b"])])}, types=TYPES), modele(arbre(more=["plan"])), {})
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0 and elements_de(d)["a"]["more"] == ["plan"] and roles(d)["plan"] == "indicator"
    d = vue(projet(tmp_path / "globale", {"Main": releve()}, types=TYPES), modele(arbre(more=["plan"])), {})
    globales(d, [{"id": "g1", "name": "plan", "type": "string[]", "default": ["a/b"]}])
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0 and elements_de(d)["a"]["more"] == ["g1"] and roles(d)["g1"] == "indicator"


def test_dans_une_fenetre_de_bureau(tmp_path):
    """La fenêtre de bureau dessine ces deux formes comme la page : l'outil n'a rien à en dire, et lui donne les mêmes
    réglages — les colonnes d'un tableur, les branches d'un arbre —, sans forme pour les remplacer. Ce qu'elle en fait :
    tests/test_vue_bureau_tableur.py."""
    elements = [{**e, "cols": [{"id": "val", "title": "Mesure", "w": 90}, {"id": "or", "hidden": True}], "stripes": True} if e["id"] == "voies" else e for e in ELEMENTS]
    bureau, page = tableurs(tmp_path, elements, window={"kind": "desktop"}), tableurs(tmp_path / "page", elements)
    for d in (bureau, page):
        assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert vue_json(bureau)["items"] == vue_json(page)["items"] and not any("fallback" in x for x in vue_json(bureau)["items"])


# --- le programme ----------------------------------------------------------------------------------------------------------

def test_le_programme_prend_ce_qu_on_regle(tmp_path, lance):
    """Ce qu'un tableur envoie est la valeur entière : le programme la prend, le diagramme la lit au tour suivant. D'un
    cluster, les champs que la valeur ne dit pas ont leur valeur de départ, dans un cluster du cluster aussi ; un champ d'un
    autre type que le sien, une rangée qui n'en est pas une sont refusés, avec l'endroit, et rien ne change. Ce qu'un arbre
    envoie est le nom d'une branche, un texte comme un autre."""
    d = tableurs(tmp_path)
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("lugrille") == [[1, 2, 3], [4, 5.5, 6]] and p.valeurs.get("luvoies") == [] and p.valeurs.get("luseuils") == {"bas": 1, "haut": 9.5})
    pompe = {"nom": "Pompe", "val": -3.25, "act": False, "mode": 1, "rang": 2, "or": {"x": 1, "y": 2}}
    assert i.regle("voies", [pompe, {"nom": "Vanne", "or": {"y": 4}}, {}]) == (200, PRIS)
    vide = {"nom": "voie", "val": 0, "act": True, "mode": 0, "rang": 0, "or": {"x": 0, "y": 0}}
    lues = [pompe, {**vide, "nom": "Vanne", "or": {"x": 0, "y": 4}}, vide]
    i.attend(lambda p: p.valeurs.get("luvoies") == lues)
    for ident, valeur, dit in (("voies", [pompe, {"nom": 3}], "élément 1 : champ « nom » : un texte est attendu"), ("voies", [{"mode": "Auto"}], "élément 0 : champ « mode » : un entier est attendu"),
                               ("voies", {}, "un tableau est attendu"), ("grille", [[1], [2, "x"]], "élément 1 : élément 1 : un nombre est attendu"), ("grille", [1], "élément 0 : un tableau est attendu"),
                               ("seuils", {"bas": "x"}, "clé « bas » : un nombre est attendu"), ("luvoies", [], "« voies lu » est un indicateur : il ne se règle pas")):
        assert i.regle(ident, valeur) == (200, {"ok": False, "error": dit}), (ident, valeur)
    for ident, valeur in (("grille", [[1, 2], [3]]), ("grille", []), ("seuils", {"b": 2, "a": 1}), ("mots", []), ("chemins", ["Four/Zone 1", ""]), ("choix", "vitesse")):
        assert i.regle(ident, valeur) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("lu" + ident) == valeur)
    assert i.valeurs["luvoies"] == lues
    assert i.regle("arreter", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    assert sorties_de(i.sorties)["choix lu"] == "vitesse"


def test_chaque_reglage_est_un_evenement(tmp_path, lance):
    """Une structure d'événements entend un tableur et un arbre comme une autre commande : « valeur changée », une fois par
    réglage, avec la valeur entière et celle d'avant ; et choisir deux fois la même branche ne se dit pas deux fois à la
    page, mais le diagramme, lui, reçoit chaque écriture."""
    cases, branches = plus_un("cases réglées", 1), plus_un("branches choisies", 2)
    E = structure([
        cadre([change("lignes")], [*cases[0], node("n", "arr.size", 160, 120), wr("wn", "combien", 260, 120), node("m", "arr.size", 160, 180), wr("wm", "avant", 260, 180)],
              [*cases[1], wire(20, ("E", "value"), ("n", "a")), wire(21, ("n", "out"), ("wn", "in")), wire(22, ("E", "before"), ("m", "a")), wire(23, ("m", "out"), ("wm", "in"))]),
        cadre([change("branche")], [*branches[0], wr("wb", "choisie", 240, 120)], [*branches[1], wire(24, ("E", "value"), ("wb", "in"))]),
        cadre([change("arreter")], *fin(3)),
    ])
    variables = [var("lignes", "lignes", "Voie[]", "in"), var("branche", "branche", "string", "in", ""), var("arreter", "arrêter", "bool", "in", False)]
    variables += [var(nom, nom, sorte, "out", 0 if sorte == "i32" else "") for nom, sorte in
                  (("cases réglées", "i32"), ("combien", "i32"), ("avant", "i32"), ("branches choisies", "i32"), ("choisie", "string"))]
    vue_ = modele([{"id": "t", "kind": "table", "var": "lignes", "x": 0, "y": 0}, {"id": "a", "kind": "tree", "var": "branche", "x": 0, "y": 200, "nodes": ARBRE}, ELEMENTS[-1]])
    d = vue(projet(tmp_path, {"Main": ([tourne([E], [])], [], variables)}, types=TYPES), vue_, {})
    assert verifie(d) == (0, [], [])
    construit(d)
    i = lance(programme(d), env=VITE)
    for nieme, combien in enumerate((1, 3, 3), 1):
        assert i.regle("lignes", [{"nom": f"voie {nieme}"}] * combien) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("cases réglées") == nieme and p.valeurs.get("combien") == combien and p.valeurs.get("avant") == (0, 0, 1, 3)[nieme])
    for nieme, nom in enumerate(("vitesse", "pompe", "pompe"), 1):
        assert i.regle("branche", nom) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("branches choisies") == nieme and p.valeurs.get("choisie") == nom)
    assert i.regle("arreter", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0


def a_rappels(root, **fenetre):
    """Un projet dont trois tableurs et un arbre ont leur VI de rappel ; en face, ce que ces VI écrivent."""
    notes = [{"id": f"g{k}", "name": nom, "type": sorte} for k, (nom, sorte) in enumerate((("combien", "i32"), ("avant", "i32"), ("qui", "string"), ("dit", "string"), ("gestes", "i32")), 1)]
    compter = ([rd("rv", "valeur", 40, 40), node("n", "arr.size", 160, 40), wr("wn", "g1", 260, 44), rd("ra", "avant", 40, 100), node("m", "arr.size", 160, 100), wr("wm", "g2", 260, 104)],
               [wire(1, ("rv", "out"), ("n", "a")), wire(2, ("n", "out"), ("wn", "in")), wire(3, ("ra", "out"), ("m", "a")), wire(4, ("m", "out"), ("wm", "in"))],
               [var("valeur", "valeur", "Voie[]", "in"), var("avant", "valeur d'avant", "Voie[]", "in")])
    dire = ([rd("rs", "source", 40, 40), wr("ws", "g3", 200, 40), rd("rv", "valeur", 40, 100), wr("wv", "g4", 200, 100), rd("rg", "g5", 40, 160), node("inc", "num.inc", 160, 160), wr("wg", "g5", 260, 164)],
            [wire(1, ("rs", "out"), ("ws", "in")), wire(2, ("rv", "out"), ("wv", "in")), wire(3, ("rg", "out"), ("inc", "x")), wire(4, ("inc", "out"), ("wg", "in"))],
            [var("source", "source", "string", "in", ""), var("valeur", "valeur", "string", "in", "")])
    commandes = [var("lignes", "lignes", "Voie[]", "in"), var("grille", "grille", "f64[][]", "in", [[1, 2]]), var("seuils", "seuils", "dict<string,f64>", "local", {}), var("branche", "branche", "string", "local", "")]
    elements = [{"id": "t", "kind": "table", "var": "lignes", "x": 0, "y": 0, "on": "Compter"}, {"id": "g", "kind": "table", "var": "grille", "x": 0, "y": 200, "on": "Dire"},
                {"id": "s", "kind": "table", "var": "seuils", "role": "control", "x": 330, "y": 0, "on": "Dire"},
                {"id": "a", "kind": "tree", "var": "branche", "role": "control", "x": 330, "y": 200, "nodes": ARBRE, "on": "Dire"}, {"id": "arret", "kind": "button", "var": "stop", "x": 0, "y": 400, "on": "Quitter"},
                *({"id": f"vu{k}", "kind": "text" if k in (3, 4) else "field", "var": f"g{k}", "x": 600, "y": 40 * k} for k in range(1, 6))]
    d = globales(projet(root, {"Main": execute([], commandes)[:3], "Compter": compter, "Dire": dire, "Quitter": quitter()}, types=TYPES), notes)
    return vue(d, modele(elements, window={"stop": "", **fenetre}), {})


def test_ils_ont_un_vi_de_rappel(tmp_path, lance):
    """Un tableur, un arbre nomment un VI de rappel comme toute commande : il est appelé une fois par réglage. Sa « valeur »
    est celle de la variable, entière — ici un tableau de clusters, dont il compte les lignes et celles d'avant —, ou ce
    qu'en écrirait « Afficher » s'il la prend en texte : un même VI sert un tableau à deux dimensions, un dictionnaire et un
    arbre, qui dit le nom de la branche. Leurs variables n'ont pas à être lues par le diagramme. La vue reste au format 8.
    La fenêtre de bureau les appelle de même : tests/test_vue_bureau_tableur.py."""
    d = a_rappels(tmp_path)
    assert verifie(d) == (0, [], [])
    with Server(workspace=str(tmp_path)) as srv:
        lu = srv.get("/api/view?project=P")[1]
        assert srv.post("/api/view/save", {"project": "P", "model": lu["model"], "digest": lu["digest"]})[0] == 200
    ecrit = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
    assert ecrit["format"] == 8 and [e.get("on") for e in ecrit["items"][:5]] == ["Compter", "Dire", "Dire", "Dire", "Quitter"]
    construit(d)
    i = lance(programme(d), env=VITE)
    for combien, avant in ((1, 0), (3, 1), (3, 3), (0, 3)):
        assert i.regle("lignes", [{"nom": f"voie {k}"} for k in range(combien)]) == (200, PRIS)
        i.attend(lambda p: (p.valeurs.get("g1"), p.valeurs.get("g2")) == (combien, avant))
    for nieme, (ident, valeur, dit) in enumerate((("grille", [[1, 2.5], [3]], "[[1, 2.5], [3]]"), ("seuils", {"bas": 1, "haut": 9.5}, "{\"bas\": 1, \"haut\": 9.5}"), ("branche", "vitesse", "vitesse"),
                                                  ("branche", "vitesse", "vitesse")), 1):
        assert i.regle(ident, valeur) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("g5") == nieme)
        assert (i.valeurs["g3"], i.valeurs["g4"]) == (ident, dit)
    assert i.regle("stop", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    assert sorties_de(i.sorties)["code"] == "7"


def test_leurs_reglages_depuis_le_diagramme(tmp_path, lance):
    """Le nœud « Propriétés » règle un tableur et un arbre pendant que le programme tourne : ses lignes rayées, son en-tête,
    le bouton qui ajoute des lignes, ses décimales ; tout ouvrir, le séparateur des chemins. Les colonnes d'un tableur, les
    branches d'un arbre sont des listes : elles se règlent dans la fiche, pas depuis le diagramme."""
    noeuds = [prop("PT", 300, 40, ["=stripes", "=head", "=addRows", "=digits", "rowNums"], {"var": "lignes"}), prop("PA", 300, 260, ["=unfolded", "=sep", "dimmed"], {"element": "a"}),
              const("v", "bool", True, 40, 40), const("f", "bool", False, 40, 100), const("n", "i32", 3, 40, 160), const("s", "string", ".", 40, 260), wr("wr", "rangs", 560, 60), wr("wd", "grisé", 560, 300),
              rd("ra", "arreter", 40, 420)]
    fils = [wire(1, ("v", "out"), ("PT", "=stripes")), wire(2, ("f", "out"), ("PT", "=head")), wire(3, ("f", "out"), ("PT", "=addRows")), wire(4, ("n", "out"), ("PT", "=digits")),
            wire(5, ("v", "out"), ("PA", "=unfolded")), wire(6, ("s", "out"), ("PA", "=sep")), wire(7, ("PT", "rowNums"), ("wr", "in")), wire(8, ("PA", "dimmed"), ("wd", "in"))]
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 760, "h": 520, "tunnels": [], "frames": [{"nodes": noeuds, "wires": [*fils, wire(9, ("ra", "out"), ("L", "stop"))]}]}
    variables = [var("lignes", "lignes", "Voie[]", "in"), var("branche", "branche", "string", "in", ""), var("arreter", "arrêter", "bool", "in", False), var("rangs", "rangs", "bool", "out", False),
                 var("grisé", "grisé", "bool", "out", True)]
    vue_ = modele([{"id": "t", "kind": "table", "var": "lignes", "x": 0, "y": 0}, {"id": "a", "kind": "tree", "var": "branche", "x": 0, "y": 200, "nodes": ARBRE}, ELEMENTS[-1]])
    d = vue(projet(tmp_path, {"Main": ([boucle], [], variables)}, types=TYPES), vue_, {})
    assert verifie(d) == (0, [], [])
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("rangs") is True and p.valeurs.get("grisé") is False)
    i.attend(lambda p: {k: x for k, x in p.valeurs.items() if "." in k} == {"lignes.stripes": True, "lignes.head": False, "lignes.addRows": False, "lignes.digits": 3, "#a.unfolded": True, "#a.sep": "."})
    assert i.regle("arreter", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    # Une liste n'est pas une propriété.
    for cle, cible in (("cols", {"var": "lignes"}), ("nodes", {"element": "a"})):
        d = vue(projet(tmp_path / cle, {"Main": ([prop("P", 0, 0, [cle], cible)], [], variables)}, types=TYPES), vue_, {})
        assert verifie(d)[0] == 1, cle


# --- l'exemple --------------------------------------------------------------------------------------------------------------

VIS, TRAVAIL = {"f1": "Visserie/Vis M4", "f2": 100, "f3": 0.12}, {"f1": "Main-d'œuvre", "f2": 2, "f3": 45}     # les deux lignes du départ
TARIF = {"Visserie/Vis M4": 0.12, "Visserie/Vis M6": 0.18, "Visserie/Écrou M4": 0.05, "Électricité/Câble": 0.9, "Électricité/Relais": 6.4, "Main-d'œuvre": 45}


def test_exemple(tmp_path, lance):
    """DemoVueTableur, un devis : un arbre, le catalogue, et trois tableurs. Le projet se vérifie sans une remarque ; son
    programme sert la page qui dessine la vue, et vue.json porte les quatre : l'arbre, qui règle « article » parmi les
    branches que donne « catalogue » ; le devis, une variable locale que la vue lie en commande ; les montants, un
    indicateur ; le tarif, un dictionnaire. Joué ici sans fenêtre : le diagramme écrit les deux premières lignes du devis,
    puis en tient les montants et le total. « Ajouter » fait une ligne de plus de l'article choisi — son prix est celui du
    tarif, sa quantité la valeur de départ du type, 1 — ; rien si aucun article n'est choisi, ou si c'est une famille. La
    quantité réglée dans le tableur change le montant ; une clé de plus au tarif est une branche de plus, à sa place.
    « Arrêter » finit la boucle, et la fenêtre se ferme."""
    d = str(tmp_path / "DemoVueTableur")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoVueTableur", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["vue.ihm.json"]
    construit(d)
    i = lance(programme(d), env=VITE)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["fit"], v["end"], v["stop"], v["drawn"], v["own"]) == ("Devis", 960, 540, "scale", "close", "v8", True, [])
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("tarif", "control"), ("catalogue", "indicator"), ("article", "control"), ("ajouter", "control"), ("devis", "control"), ("montants", "indicator"), ("total", "indicator"), ("arrêter", "control")]
    assert [(x["id"], x["kind"], x.get("var")) for x in v["items"]] == [
        ("titre", "label", None), ("note", "label", None), ("catalogue", "tree", "v3"), ("ajouter", "button", "v4"), ("devis", "table", "v5"), ("montants", "table", "v6"),
        ("tarif", "table", "v1"), ("total", "big", "v7"), ("arreter", "button", "v8")]
    lus = {x["id"]: x for x in v["items"]}
    assert lus["catalogue"]["more"] == ["v2"] and lus["catalogue"]["unfolded"] is True and "nodes" not in lus["catalogue"]
    assert [c["id"] for c in lus["devis"]["cols"]] == ["f1", "f2", "f3"] and [c["id"] for c in lus["tarif"]["cols"]] == ["@", "0"]
    # Au départ : ce que le diagramme écrit, et ce qu'il en tire. Les clés d'un dictionnaire vont dans l'ordre de leurs lettres.
    articles = ["Main-d'œuvre", "Visserie/Vis M4", "Visserie/Vis M6", "Visserie/Écrou M4", "Électricité/Câble", "Électricité/Relais"]
    total = lambda valeur: lambda p: abs(p.valeurs.get("v7", 0) - valeur) < 1e-9  # noqa: E731
    i.attend(total(102))
    i.attend(lambda p: p.valeurs.get("v2") == articles)
    assert (i.valeurs["v1"], i.valeurs["v5"], i.valeurs["v6"]) == (TARIF, [VIS, TRAVAIL], [{"f1": "Visserie/Vis M4", "f2": 12}, {"f1": "Main-d'œuvre", "f2": 90}])

    def ajoute(article):
        """Choisit cet article, appuie sur « Ajouter au devis », et attend que le diagramme ait lu le bouton : il revient à faux."""
        assert i.regle("v3", article) == (200, PRIS)
        assert i.demande("POST", f"/set?t={i.jeton}", {"id": "v4", "value": True, "latch": True}) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("v4") is False)

    ajoute("")                                                                     # rien n'est choisi
    ajoute("Visserie")                                                             # une famille, pas un article du tarif
    relais = {"f1": "Électricité/Relais", "f2": 1, "f3": 6.4}
    ajoute(relais["f1"])
    i.attend(total(108.4))
    assert i.valeurs["v5"] == [VIS, TRAVAIL, relais]                               # une seule ligne de plus, pour trois appuis
    assert i.regle("v5", [VIS, TRAVAIL, {**relais, "f2": 5}]) == (200, PRIS)
    i.attend(total(134))
    assert i.valeurs["v6"][2] == {"f1": relais["f1"], "f2": 32}
    assert i.regle("v1", {**TARIF, "Électricité/Fusible": 0.5}) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("v2") == [*articles[:5], "Électricité/Fusible", articles[5]])
    assert i.regle("v8", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    assert sorties_de(i.sorties)["total"] == "134", i.sorties


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : son modèle, relu puis enregistré par l'outil, ne change pas d'un
    octet ; son VI non plus ; choisir à nouveau la vue web n'y touche pas. Son modèle est au format 8, celui des tableurs et
    des arbres, et dit lui-même que « devis », une variable locale, y est une commande ; son VI n'en sait rien : il est au
    format 39, celui des dictionnaires."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueTableur")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "types.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueTableur", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueTableur")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueTableur", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueTableur", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    modele_, vi = json.loads(avant["ihm/principale/vue.ihm.json"]), json.loads(avant["Main.vi.json"])
    assert modele_["format"] == 8 and list(modele_) == ["format", "window", "items"]
    assert [e["id"] for e in modele_["items"] if e.get("role") == "control"] == ["devis"]
    assert vi["format"] == 39 and [(x["name"], x["type"], x["scope"]) for x in vi["variables"]] == [
        ("tarif", "dict<string,f64>", "in"), ("catalogue", "string[]", "out"), ("article", "string", "in"), ("ajouter", "bool", "in"), ("devis", "Ligne[]", "local"),
        ("montants", "Montant[]", "out"), ("total", "f64", "out"), ("arrêter", "bool", "in")]
