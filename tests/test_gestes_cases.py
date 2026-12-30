"""Ce que l'utilisateur fait dans un tableur et dans un arbre, dans le cœur (format 53 des VI, format 10 des vues) : une case
changée, une case choisie, une branche ouverte, une branche refermée. Ce qu'un cadre d'une structure d'événements et un
élément (« onCell », « onPick », « onOpen », « onFold ») en enregistrent ; ce que l'analyse en refuse et en signale ; le C++
généré ; et le programme qui tourne : ce qu'il dit attendre, et les cases qu'on lui annonce, une par événement, avec leur
ligne, leur colonne et le nom de celle-ci.

Aucune fenêtre ne s'ouvre ici : l'essai annonce les gestes lui-même, comme une page. Celles qui les font s'essaient dans
tests/test_ui_gestes_cases.py (la page) et tests/test_vue_bureau_tableur.py (la fenêtre de bureau) ; ce que change un
collage, dans tests/editeur.test.mjs ; la file au plus près, dans tests/test_evenements_transport.py. Les autres gestes, un
clic, une touche, sont dans tests/test_gestes.py.

    python3 -m pytest tests/test_gestes_cases.py
"""
import json
import os
import shutil

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_evenements import STOP, cadre, change, fin, sorties_de, structure, tourne
from test_face_avant import genere, lance as lance_seul, projet
from test_gestes import BOUTON, FERMEE, PRIS, annonce, bilan, geste, note
from test_globales_ihm import globales
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_methodes import methode
from test_proprietes import prop
from test_rappels import ARRET, GLOBALES, dessin, execute, messages, quitter
from test_variables import const, rd, var, wr
from test_vue_tableur import ARBRE, TYPES
from test_vue_web import lit, verifie, vue

# Ce que les cadres lisent d'une case ou d'une branche, une sortie par borne ; et combien il en est venu.
LUES = [var("source", "source", "string", "out", "rien"), var("what", "quoi", "string", "out", ""), var("row", "ligne", "i32", "out", -9), var("col", "colonne", "i32", "out", -9),
        var("name", "nom", "string", "out", "?"), var("compte", "compte", "i32", "out", 0)]
# Deux tableurs, dont l'un est un indicateur, un arbre, et un champ qui n'est ni l'un ni l'autre.
RANGEES = [var("voies", "voies", "Voie[]", "in"), var("mesures", "mesures", "f64[]", "out"), var("branche", "branche", "string", "in", ""), var("nombre", "nombre", "i32", "in", 0), STOP]
FACE = [{"var": "voies", "x": 20, "y": 20, "style": "table"}, {"var": "mesures", "x": 20, "y": 220, "style": "table"}, {"var": "branche", "x": 400, "y": 20, "style": "tree", "nodes": ARBRE},
        {"var": "nombre", "x": 400, "y": 220}, {"var": "stop", "x": 400, "y": 300}, {"id": "d1", "kind": "text", "name": "Titre", "x": 400, "y": 340, "text": "Banc"}]


def ecoute(cadres=None, elements=None, variables=()):
    """Le VI d'essai : dans une boucle, une structure d'événements. Une case changée de « voies », une case choisie dans l'un
    ou l'autre tableur ; une branche ouverte ou refermée ; « stop » réglé ou la fenêtre fermée, qui finit la boucle."""
    if cadres is None:
        cadres = [cadre([geste("cell", var="voies"), geste("pick", var="voies"), geste("pick", var="mesures")], *note(0, "source", "what", "row", "col", "name")),
                  cadre([geste("open", var="branche"), geste("fold", var="branche")], *note(1, "source", "what", "name"))]
    L = tourne([structure([*cadres, cadre([change("stop"), FERMEE], *fin(0))])], [])
    return [L], [], [*RANGEES, *variables, *LUES], FACE if elements is None else elements


# --- ce qui s'en enregistre --------------------------------------------------------------------------------------------------

def test_format_53_et_modele(tmp_path):
    """Une case, une branche s'attendent d'un élément, jamais de la fenêtre entière : un cadre qui la nommerait est écarté à la
    lecture. Un élément nomme un VI de rappel pour chacune. Le VI qui a l'un ou l'autre passe au format 53, et lui seul : un
    clic en reste au 51, un nœud « Méthode » au 52. Un format à venir ne se lit pas."""
    vrac = [geste("cell", var="voies"), {"event": "cell", "var": "voies", "row": 3}, geste("pick"), geste("open", element="Arbre1"), geste("fold", decor="d1"), geste("cellule", var="voies"),
            geste("open")]
    rappels = [{**FACE[0], "onCell": " Noter ", "onPick": "a/b", "onOpen": 3}, {**FACE[2], "onOpen": "Noter", "onFold": "Noter"}, FACE[4]]
    d = projet(tmp_path, {"Main": ecoute([cadre(vrac)], []), "Rappel": ([], [], RANGEES, rappels), "Clic": ([], [], RANGEES, [{**FACE[0], "onClick": "Noter"}]), "Noter": ([], [], []),
                          "Methode": ([methode("n", 40, 40, "focus", {"var": "voies"})], [], RANGEES, FACE[:1])}, types=TYPES)
    lus = {}
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Rappel", "Clic", "Methode"):
            code, lus[vi] = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, lus[vi]
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": lus[vi]})[0] == 200
    assert lus["Main"]["diagram"]["nodes"][0]["frames"][0]["nodes"][0]["frames"][0]["values"] == [
        {"event": "cell", "var": "voies"}, {"event": "open", "element": "Arbre1"}, {"event": "fold", "decor": "d1"}]
    assert [{k: v for k, v in e.items() if k.startswith("on")} for e in lus["Rappel"]["panel"]["items"]] == [{"onCell": "Noter"}, {"onOpen": "Noter", "onFold": "Noter"}, {}]
    texte = {vi: lit(d, vi + ".vi.json") for vi in lus}
    assert {vi: json.loads(t)["format"] for vi, t in texte.items()} == {"Main": 53, "Rappel": 53, "Clic": 51, "Methode": 52}
    assert '"values": [{"event": "cell", "var": "voies"}, {"event": "open", "element": "Arbre1"}, {"event": "fold", "decor": "d1"}],\n' in texte["Main"], texte["Main"]
    with open(d + "/Clic.vi.json", "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "Clic.vi.json : format de VI plus récent que cette version de l'outil" in out, out


def test_format_10_des_vues(tmp_path):
    """Un tableur, un arbre d'une vue nomment de même leurs VI de rappel : la vue s'écrit alors au format 10. Sans eux, elle
    reste au 8, celui du tableur et de l'arbre, ou au 9 si un élément en a un pour un clic."""
    tableur, arbre = {"id": "Tableur", "kind": "table", "var": "voies", "x": 0, "y": 0}, {"id": "Arbre", "kind": "tree", "var": "branche", "x": 0, "y": 200, "nodes": ARBRE}
    d = vue(projet(tmp_path, {"Main": ([], [], RANGEES), "Noter": ([], [], [])}, types=TYPES), dessin([ARRET, {**tableur, "onCell": " Noter ", "onPick": "a/b"}, arbre]), {})
    assert verifie(d)[2][:1] == ["ihm/principale/vue.ihm.json : le VI de rappel de l'élément « Tableur » (« onPick ») est ignoré : ce n'est pas le nom d'un VI."], verifie(d)
    chemin = ("ihm", "principale", "vue.ihm.json")
    with Server(workspace=str(tmp_path)) as srv:
        lue = srv.get("/api/view?project=P")[1]["model"]
        assert lue["items"][1]["onCell"] == "Noter" and "onPick" not in lue["items"][1], lue
        for encore, format_ in (({}, 8), ({"onClick": "Noter"}, 9), ({"onCell": "Noter"}, 10), ({"onFold": "Noter"}, 10)):
            elements = [lue["items"][0], tableur, {**arbre, **encore}]
            assert srv.post("/api/view/save", {"project": "P", "model": {**lue, "items": elements}, "digest": ""})[0] == 200
            assert json.loads(lit(d, *chemin))["format"] == format_, encore


# --- ce que l'analyse refuse et signale ---------------------------------------------------------------------------------------

def test_ce_qu_un_cadre_lit_d_une_case(tmp_path):
    """« ligne » et « colonne » se lisent dans un cadre qui attend une case changée ou choisie ; « nom », s'il attend une case ou
    une branche ; « événement », dès qu'il attend un geste. La valeur ne s'y lit pas : le tableau lui-même se lit."""
    E = "erreur [Main / E] : "
    ou = " ne se lit pas dans le cadre 1 de la structure d'événements : ce cadre "

    ailleurs = [var("x", "x", "i32", "out", -1), var("y", "y", "i32", "out", -1), var("key", "touche", "string", "out", "")]

    def lire(evenements, *bornes):
        return bilan(projet(tmp_path, {"Main": ecoute([cadre(evenements, *note(0, *bornes))], variables=ailleurs)}, nom="Lire", types=TYPES))

    assert lire([geste("cell", var="voies"), geste("pick", var="mesures")], "source", "what", "row", "col", "name") == (0, [])
    assert lire([geste("open", var="branche"), geste("fold", var="branche")], "source", "what", "name") == (0, [])
    # Un cadre qui attend aussi un clic donne tout ce que l'un ou l'autre apprend.
    assert lire([geste("cell", var="voies"), geste("click", var="voies")], "x", "y", "row", "name") == (0, [])
    assert lire([geste("open", var="branche")], "row", "col") == (1, [
        E + "La ligne d'une case" + ou + "n'attend ni case changée, ni case choisie.", E + "La colonne d'une case" + ou + "n'attend ni case changée, ni case choisie."])
    assert lire([geste("click", var="voies"), change("nombre")], "name") == (1, [E + "Le nom d'une colonne ou d'une branche" + ou + "n'attend ni case, ni branche."])
    assert lire([geste("cell", var="voies")], "key", "x") == (1, [E + "L'endroit du clic" + ou + "n'en attend aucun.", E + "La touche" + ou + "n'en attend aucune."])
    d = projet(tmp_path, {"Main": ecoute([cadre([geste("cell", var="voies")], [node("n", "arr.size", 100, 20), wr("w", "row", 220, 20)],
                                                [wire(100, ("E", "value"), ("n", "a")), wire(101, ("n", "out"), ("w", "in"))])])}, nom="Valeur", types=TYPES)
    assert bilan(d) == (1, [E + "La valeur de l'événement" + ou + "ne traite aucun « valeur changée »."]), bilan(d)


def test_ce_qui_ne_viendra_jamais(tmp_path):
    """Sans empêcher de construire, l'analyse dit la case ou la branche qui n'arrivera pas : l'élément n'est ni un tableur, ni un
    arbre — un décor non plus —, ou c'est un indicateur, dont l'utilisateur ne change pas les cases ; il les choisit. Une
    variable que plusieurs éléments montrent peut l'annoncer dès que l'un d'eux est un tableur, sur une face-avant comme
    dans la vue."""
    A = "avertissement [%s / E] : Un cadre de la structure d'événements attend « %s » de « %s », qui ne viendra jamais : "
    tableur, arbre = ("cet élément n'est pas un %s. Donnez-lui cette forme dans sa fiche." % f for f in ("tableur", "arbre"))
    cadres = [cadre([geste("cell", var="nombre"), geste("pick", decor="d1"), geste("open", var="voies"), geste("cell", var="mesures"), geste("pick", var="mesures"), geste("fold", var="branche"),
                     geste("cell", var="branche"), geste("cell", var="voies")])]
    d = projet(tmp_path, {"Main": ecoute(cadres)}, types=TYPES)
    assert bilan(d) == (0, [
        A % ("Main", "case changée", "nombre") + tableur, A % ("Main", "case choisie", "Titre") + tableur, A % ("Main", "branche ouverte", "voies") + arbre,
        A % ("Main", "case changée", "mesures") + "ce tableur est un indicateur, dont l'utilisateur ne change pas les cases.", A % ("Main", "case changée", "branche") + tableur]), bilan(d)
    # La vue web montre « mots » dans un tableur et dans une liste, la face-avant dans une liste ; et une variable globale.
    mots = var("mots", "mots", "string[]", "in", ["un"])
    vus = [{"id": "Tableur1", "kind": "table", "var": "mots", "x": 0, "y": 0}, {"id": "Liste1", "kind": "list", "var": "mots", "x": 0, "y": 200}, {"id": "Seuils", "kind": "table", "var": "g1", "x": 300, "y": 0}]
    cadres = [cadre([geste("cell", var="mots"), geste("cell", element="Tableur1"), geste("cell", element="Liste1"), geste("cell", var="g1"), geste("open", element="Tableur1")])]
    d = projet(tmp_path, {"Main": ecoute(cadres, [{"var": "mots", "x": 20, "y": 20, "style": "list"}, FACE[4]], [mots])}, nom="AvecVue", types=TYPES)
    vue(globales(d, [{"id": "g1", "name": "seuils", "type": "dict<string,f64>"}]), {**dessin([BOUTON, *vus], w=700), "vars": [{"var": "seuils", "role": "indicator"}]}, {})
    code, dites = bilan(d)
    assert code == 0 and [x for x in dites if "/ E]" in x] == [
        A % ("Main", "case changée", "Liste1") + tableur, A % ("Main", "case changée", "seuils") + "ce tableur est un indicateur, dont l'utilisateur ne change pas les cases.",
        A % ("Main", "branche ouverte", "Tableur1") + arbre], dites


# --- le C++ généré ----------------------------------------------------------------------------------------------------------

def test_le_code_genere(tmp_path):
    """La file dit chaque case et chaque branche attendues ; le cadre lit de l'événement la ligne, la colonne, le nom. Il se
    compile sans avertissement."""
    d = projet(tmp_path, {"Main": ecoute()}, types=TYPES)
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    face = genere(d, "face_Main.cpp")
    assert ("flrt::EventPort evenements_E({\n"
            '    {0, flrt::kEventCell, "voies", false, "voies"},       // « voies » : case changée\n'
            '    {0, flrt::kEventPick, "voies", false, "voies"},       // « voies » : case choisie\n'
            '    {0, flrt::kEventPick, "mesures", false, "mesures"},   // « mesures » : case choisie\n'
            '    {1, flrt::kEventOpen, "branche", false, "branche"},   // « branche » : branche ouverte\n'
            '    {1, flrt::kEventFold, "branche", false, "branche"},   // « branche » : branche refermée\n'
            '    {2, flrt::kEventValue, "stop", false},                // « stop » : valeur changée\n'
            '    {2, flrt::kEventClosed, "", false}                    // fenêtre fermée\n'
            "});\n") in face, face[:3000]
    for borne in ("ligne = evenement_E.row();\n", "colonne = evenement_E.col();\n", "nom = evenement_E.name();\n"):
        assert borne in face, face
    strict(d, only={"face_Main.cpp"})


# --- le programme qui tourne ------------------------------------------------------------------------------------------------

def test_les_cases_arrivent_au_diagramme(tmp_path):
    """Le programme dit ce qu'il attend du tableur et de l'arbre. Chaque case annoncée exécute son cadre une fois, dans l'ordre
    où elle est dite, avec sa ligne, sa colonne et le nom de celle-ci ; une ligne ou une colonne entières ont −1 à la place de
    l'autre ; une branche, son nom. Plus de mille cases d'un coup n'en font qu'une, sans rang ni nom. Une annonce sans case,
    ou mal écrite, est refusée, et le dit."""
    d = projet(tmp_path, {"Main": ecoute()}, types=TYPES)
    assert bilan(d) == (0, []), bilan(d)
    e = lance_seul(d, "Main")
    try:
        assert e.etat(since=0)["hears"] == {"voies": ["cell", "pick"], "mesures": ["pick"], "branche": ["open", "fold"]}
        vus = 0
        for cible, sorte, cases, lu in (
                ("voies", "cell", [[0, 1, "valeur"]], {"what": "case changée", "row": 0, "col": 1, "name": "valeur"}), ("voies", "cell", [[0, 0, "nom"], [2, 1, "valeur"], [2, 2, "active"]], {"row": 2, "col": 2, "name": "active"}),
                ("voies", "pick", [[4, 0, "nom"]], {"what": "case choisie", "row": 4, "col": 0, "name": "nom"}), ("mesures", "pick", [[3, -1, ""]], {"source": "mesures", "row": 3, "col": -1, "name": ""}),
                ("voies", "pick", [[-1, 1, "valeur"]], {"row": -1, "col": 1, "name": "valeur"}), ("branche", "open", [[-1, -1, "pompe"]], {"source": "branche", "what": "branche ouverte", "name": "pompe"}),
                ("branche", "fold", [[-1, -1, "pompe"]], {"what": "branche refermée", "name": "pompe"}), ("branche", "open", [[-1, -1, "moteur"], [-1, -1, "Four « nord »"]], {"name": "Four « nord »"}),
                ("voies", "cell", [[k, 0, "nom"] for k in range(1000)], {"row": 999}), ("voies", "cell", [[k, 0, "nom"] for k in range(1001)], {"what": "case changée", "row": -1, "col": -1, "name": ""})):
            assert annonce(e, cible, sorte, at=cases) == PRIS, (cible, sorte)
            vus += 1 if len(cases) > 1000 else len(cases)
            v = e.attend(lambda v, vus=vus: v.get("compte") == vus)
            assert {b: v[b] for b in lu} == lu, (cible, sorte, v)
        perdu = "la demande ne dit ni quelle case, ni quelle branche"
        for cible, sorte, quoi, dit in (("voies", "cell", {}, perdu), ("voies", "cell", {"at": []}, perdu), ("voies", "cell", {"at": [[0, 1]]}, perdu), ("voies", "cell", {"at": [[0, 1, 2]]}, perdu),
                                        ("voies", "cell", {"at": "0"}, perdu), ("mesures", "cell", {"at": [[0, 0, "Valeur"]]}, "rien n'attend ce geste"),
                                        ("", "pick", {"at": [[0, 0, ""]]}, "rien n'attend ce geste")):
            assert annonce(e, cible, sorte, **quoi) == {"ok": False, "error": dit}, (cible, sorte, quoi)
        assert e.regle("stop", True)["ok"] is True
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert (code, err) == (0, "") and sorties_de(out.splitlines())["compte"] == str(vus), out


def rappel(*noms):
    """Un VI de rappel qui prend ce que l'IHM sait dire d'une case, sous ces noms-là, et l'écrit dans une variable globale
    (« texte »), une ligne par appel, les entrées séparées par « | ». Il compte ses appels dans « gestes »."""
    noeuds, fils = [rd("t", "g5", 20, 20)], []
    precedent = ("t", "out")
    for k, (nom, typ) in enumerate(noms):
        noeuds += [rd(f"r{k}", nom, 20, 80 + 60 * k), node(f"a{k}", "str.concat", 260 + 120 * k, 40), const(f"c{k}", "string", "\n" if k == 0 else "|", 200 + 120 * k, 120), node(f"b{k}", "str.concat", 320 + 120 * k, 40)]
        lu = (f"r{k}", "out")
        if typ != "string":
            noeuds.append(node(f"n{k}", "str.from_num", 140, 80 + 60 * k))
            fils.append(wire(40 + k, lu, (f"n{k}", "x")))
            lu = (f"n{k}", "out")
        fils += [wire(100 + 10 * k, precedent, (f"a{k}", "a")), wire(101 + 10 * k, (f"c{k}", "out"), (f"a{k}", "b")), wire(102 + 10 * k, (f"a{k}", "out"), (f"b{k}", "a")), wire(103 + 10 * k, lu, (f"b{k}", "b"))]
        precedent = (f"b{k}", "out")
    noeuds += [wr("w", "g5", 1200, 40), rd("rg", "g4", 20, 600), node("inc", "num.inc", 140, 600), wr("wg", "g4", 260, 604)]
    fils += [wire(1, precedent, ("w", "in")), wire(2, ("rg", "out"), ("inc", "x")), wire(3, ("inc", "out"), ("wg", "in"))]
    return noeuds, fils, [var(nom, nom, typ, "in", "?" if typ == "string" else -9) for nom, typ in noms]


# --- le banc à l'écran, le même dans un navigateur (tests/test_ui_gestes_cases.py) et dans une fenêtre de bureau
# (tests/test_vue_bureau_tableur.py) ---

NOTE = "Noter"
CASES, BRANCHES = {"onCell": NOTE, "onPick": NOTE}, {"onOpen": NOTE, "onFold": NOTE}
# Des tableurs de chaque sorte de valeur et deux arbres, l'un que sa fiche dessine, l'autre que donne une variable ; ce qu'on y
# fait appelle « Noter ». La fiche de « Voies » met deux colonnes devant et en cache une. L'ID d'un élément n'est pas le nom
# de ce qu'il montre. « Mesures » est un indicateur. « Remplir » : le programme écrit lui-même un tableau, d'où un arbre tire ses
# branches, et la branche à y choisir ; « Teinter » : le fond d'un tableur, par un nœud « Propriétés ».
BANC = [{"id": "Voies", "kind": "table", "var": "voies", "x": 20, "y": 10, "w": 460, "h": 150, "cols": [{"id": "act", "title": "En service"}, {"id": "val"}, {"id": "or", "hidden": True}],
         "on": NOTE, "onClick": NOTE, "onKey": NOTE, "onFocus": NOTE, **CASES},
        {"id": "Grille", "kind": "table", "var": "grille", "x": 20, "y": 170, "w": 220, "h": 140, **CASES}, {"id": "Seuils", "kind": "table", "var": "seuils", "x": 260, "y": 170, "w": 220, "h": 140, **CASES},
        {"id": "Mesures", "kind": "table", "var": "mesures", "x": 20, "y": 320, "w": 220, "h": 120, "onPick": NOTE}, {"id": "Partage", "kind": "table", "var": "partage", "role": "control", "x": 260, "y": 320, "w": 220, "h": 120, **CASES},
        {"id": "Plan", "kind": "tree", "var": "branche", "x": 500, "y": 10, "w": 220, "h": 200, "nodes": ARBRE, **BRANCHES},
        {"id": "Dossiers", "kind": "tree", "var": "dossier", "role": "control", "x": 500, "y": 220, "w": 220, "h": 140, "more": ["partage"], **BRANCHES},
        {"id": "Remplir", "kind": "button", "var": "remplir", "action": "latch-release", "text": "Remplir", "x": 500, "y": 380, "on": "Remplir"},
        {"id": "Teinter", "kind": "button", "var": "teinter", "action": "latch-release", "text": "Teinter", "x": 500, "y": 420, "on": "Teinter"},
        {"id": "Fin", "kind": "button", "var": "stop", "action": "latch-release", "text": "Quitter", "x": 620, "y": 380, "on": "Quitter"},
        {"id": "Journal", "kind": "text", "var": "texte", "x": 740, "y": 10, "w": 240, "h": 400}, {"id": "Compte", "kind": "field", "var": "gestes", "x": 740, "y": 420}]
EN_PLUS = [{"id": "g11", "name": "mesures", "type": "f64[]", "default": [1, 2, 3]}, {"id": "g12", "name": "partage", "type": "string[]", "default": ["Four/Zone 1", "Four/Zone 2", "Pompe"]},
           {"id": "g13", "name": "neufs", "type": "string[]", "default": ["Four/Zone 3", "Cuve/Fond"]}, {"id": "g14", "name": "dossier", "type": "string", "default": ""}]
RANGES = [var("voies", "voies", "Voie[]", "in"), var("grille", "grille", "f64[][]", "in", [[1, 2, 3], [4, 5.5, 6]]), var("seuils", "seuils", "dict<string,f64>", "in", {"bas": 1, "haut": 9.5}),
          var("branche", "branche", "string", "in", "vitesse"), var("remplir", "remplir", "bool", "in", False), var("teinter", "teinter", "bool", "in", False)]


def banc(root, nom="Banc", **fenetre):
    """Le projet de ce banc. « Noter » écrit une ligne par geste : événement|source|ligne|colonne|nom|touche."""
    noter = rappel(("Événement", "string"), ("source", "string"), ("ligne", "i32"), ("colonne", "i32"), ("nom", "string"), ("touche", "string"))
    remplir = ([rd("r", "g13", 40, 40), wr("w", "g12", 300, 40), const("c", "string", "Cuve/Fond", 40, 100), wr("wd", "g14", 300, 100)],
               [wire(1, ("r", "out"), ("w", "in")), wire(2, ("c", "out"), ("wd", "in"))], [])
    teinter = [const("c", "string", "#ffe08a", 40, 40), prop("p", 300, 40, ["=fill"], {"element": "Grille"})], [wire(1, ("c", "out"), ("p", "=fill"))], []
    vis = {"Main": execute([], RANGES)[:3], NOTE: noter, "Remplir": remplir, "Teinter": teinter, "Quitter": quitter()}
    d = globales(projet(root, vis, types=TYPES, nom=nom), [*GLOBALES, *EN_PLUS])
    roles = [{"var": nom_, "role": "control"} for nom_ in ("voies", "grille", "seuils", "branche", "remplir", "teinter")]
    return vue(d, {**dessin(BANC, w=1000, h=460, **fenetre), "vars": roles}, {})


# Ce qu'on fait à ce banc, et ce que « Noter » en écrit : une page et une fenêtre de bureau font de même. Un geste s'écrit comme
# le pilote de la fenêtre le lit (resources/desktop_transport.cpp), et « frapper », une touche avec le caractère qu'elle écrit ;
# deux clics au même endroit seraient, dans l'instant, un double clic (« attendre »). Une note : voir entier().
PAS = {
    "un tableur": [
        # Des lignes neuves : c'est le tableau qui change, aucune case. Le repère va sur la ligne qu'on vient d'ajouter. La colonne se
        # dit par son rang et son nom dans le cluster, quoi que la fiche en montre.
        ("clic:Voies/ajouter", "focus reçu|Voies", "changement|voies", "clic|Voies", "case choisie|Voies|0|2|active"),
        ("clic:Voies/ajouter", "changement|voies", "clic|Voies", "case choisie|Voies|1|2|active"),
        ("clic:Voies/ajouter", "changement|voies", "clic|Voies", "case choisie|Voies|2|2|active"),
        # L'appui choisit la case ; le relâchement fait le clic. Sur la même case, ce n'en est pas une autre.
        ("clic:Voies/1/1", "case choisie|Voies|1|1|valeur", "clic|Voies"),
        ("attendre:600 clic:Voies/1/1", "clic|Voies"),
        ("clic:Voies/0/2", "case choisie|Voies|0|0|nom", "clic|Voies"),
        ("touche:Bas", "touche|Voies|Bas", "case choisie|Voies|1|0|nom"),
        ("touche:Gauche", "touche|Voies|Gauche", "case choisie|Voies|1|1|valeur"),
        # Une saisie validée : la valeur, la touche, la case, puis celle où l'on arrive. « 07 » vaut 7 : la case n'a pas changé.
        ("frapper:7", "touche|Voies|7"),
        ("touche:Entrée", "changement|voies", "touche|Voies|Entrée", "case changée|Voies|1|1|valeur", "case choisie|Voies|2|1|valeur"),
        ("touche:Haut", "touche|Voies|Haut", "case choisie|Voies|1|1|valeur"),
        ("frapper:07", "touche|Voies|0", "touche|Voies|7"),
        ("touche:Entrée", "changement|voies", "touche|Voies|Entrée", "case choisie|Voies|2|1|valeur"),
        ("frapper:8 touche:Échap", "touche|Voies|8", "touche|Voies|Échap"),
        # Des cases à cocher, au clavier, à la souris ; puis deux qu'on vide, dont l'une valait déjà faux. Étendre ce qu'on a choisi
        # ne choisit pas une autre case.
        ("touche:Gauche", "touche|Voies|Gauche", "case choisie|Voies|2|2|active"),
        ("touche:Espace", "changement|voies", "touche|Voies|Espace", "case changée|Voies|2|2|active"),
        ("clic:Voies/1/0", "case choisie|Voies|1|2|active", "changement|voies", "clic|Voies", "case changée|Voies|1|2|active"),
        ("touche:Maj+Haut", "touche|Voies|Maj+Haut"),
        ("touche:Suppr", "changement|voies", "touche|Voies|Suppr", "case changée|Voies|0|2|active"),
        # Une ligne, une colonne entières ; puis des lignes retirée, déplacée.
        ("clic:Voies/rang/0", "case choisie|Voies|0|-1|", "clic|Voies"),
        ("clic:Voies/titre/2", "case choisie|Voies|-1|0|nom", "clic|Voies"),
        ("touche:Échap", "touche|Voies|Échap", "case choisie|Voies|0|0|nom"),
        ("clic:Voies/retirer/2", "changement|voies", "clic|Voies", "case choisie|Voies|1|0|nom"),
        ("touche:Alt+Haut", "changement|voies", "touche|Voies|Alt+Haut", "case choisie|Voies|0|0|nom"),
        # Une saisie qu'on quitte pour une autre case, pour un autre tableur : sa case d'abord, puis celle où l'on va.
        ("touche:Gauche", "touche|Voies|Gauche", "case choisie|Voies|0|1|valeur"),
        ("frapper:3", "touche|Voies|3"),
        ("clic:Voies/1/2", "changement|voies", "case changée|Voies|0|1|valeur", "case choisie|Voies|1|0|nom", "clic|Voies"),
        ("frapper:a", "touche|Voies|A"),
        ("clic:Grille/0/0", "changement|voies", "case changée|Voies|1|0|nom", "case choisie|Grille|0|0|0"),
        ("frapper:5 clic:Voies/0/1", "focus reçu|Voies", "case changée|Grille|0|0|0", "case choisie|Voies|0|1|valeur", "clic|Voies"),
    ],
    "un collage": [
        # Chaque case, dans l'ordre où elles se lisent, celles d'une ligne et d'une colonne ajoutées comprises ; collées de nouveau, aucune
        # n'a changé.
        ("clic:Grille/0/1", "case choisie|Grille|0|1|1"),
        ("touche:Maj+Bas touche:Maj+Droite touche:Ctrl+C clic:Grille/1/2", "case choisie|Grille|1|2|2"),
        ("touche:Ctrl+V", "case changée|Grille|1|2|2", "case changée|Grille|1|3|3", "case changée|Grille|2|2|2", "case changée|Grille|2|3|3"),
        ("touche:Ctrl+V touche:Droite", "case choisie|Grille|1|3|3"),
        ("touche:Bas touche:Suppr", "case choisie|Grille|2|3|3", "case changée|Grille|2|3|3"),
        # Une clé renommée se range ailleurs ; sa case a changé, pas celle de sa valeur. Puis sa valeur, à son nouveau rang.
        ("clic:Seuils/1/0", "case choisie|Seuils|1|0|Clé"),
        ("frapper:aigu touche:Tab", "case changée|Seuils|0|0|Clé", "case choisie|Seuils|0|1|Valeur"),
        ("frapper:12 touche:Entrée", "case changée|Seuils|0|1|Valeur", "case choisie|Seuils|1|1|Valeur"),
        # Des clés collées : deux lignes neuves, clé et valeur ; de nouveau, une fois la valeur de l'une changée, elle seule.
        ("clic:Grille/1/2 touche:Ctrl+Début", "case choisie|Grille|1|2|2", "case choisie|Grille|0|0|0"),
        ("touche:Maj+Bas touche:Maj+Droite touche:Ctrl+C clic:Seuils/0/0", "case choisie|Seuils|0|0|Clé"),
        ("touche:Ctrl+V", "case changée|Seuils|0|0|Clé", "case changée|Seuils|0|1|Valeur", "case changée|Seuils|1|0|Clé", "case changée|Seuils|1|1|Valeur"),
        ("clic:Seuils/1/1 frapper:9 touche:Entrée", "case choisie|Seuils|1|1|Valeur", "case changée|Seuils|1|1|Valeur", "case choisie|Seuils|2|1|Valeur"),
        ("clic:Seuils/0/0 touche:Ctrl+V", "case choisie|Seuils|0|0|Clé", "case changée|Seuils|1|1|Valeur"),
        # D'un indicateur, on choisit des cases sans en changer.
        ("clic:Mesures/2/0", "case choisie|Mesures|2|0|Valeur"),
        ("frapper:5 touche:Suppr touche:Haut", "case choisie|Mesures|1|0|Valeur"),
        # Le programme écrit un tableau plus court que celui dont la dernière case est choisie : rien ne s'annonce.
        ("clic:Partage/2/0", "case choisie|Partage|2|0|Valeur"),
        ("clic:Remplir voir:Partage~Cuve/Fond clic:Partage/1/0", "case choisie|Partage|1|0|Valeur"),
    ],
    "un arbre": [
        # Au repère, d'un double clic, aux flèches ; « * » ouvre chacune de ses voisines qui était refermée.
        ("clic:Plan/3/repere", "branche ouverte|Plan|pompe"),
        ("attendre:600 clic:Plan/3/repere", "branche refermée|Plan|pompe"),
        ("attendre:600 double:Plan/3", "branche ouverte|Plan|pompe"),
        ("touche:Gauche", "branche refermée|Plan|pompe"),
        ("touche:Haut touche:Haut touche:Haut touche:Gauche", "branche refermée|Plan|moteur"),
        ("taper:*", "branche ouverte|Plan|moteur", "branche ouverte|Plan|pompe"),
        # Les branches que donne une variable : leur chemin. Celle que le programme choisit se montre, sans que rien ne s'annonce.
        ("taper:* clic:Dossiers/0/repere", "branche ouverte|Dossiers|Four"),
        ("clic:Remplir voir:Dossiers~Fond clic:Dossiers/2/repere", "branche refermée|Dossiers|Cuve"),
    ],
}


def entier(attendue):
    """La note entière : le geste, la source, puis la ligne, la colonne, le nom et la touche — la valeur initiale de
    l'entrée, quand le geste n'en dit rien. D'une touche, d'une branche, il suffit de dire laquelle."""
    dits = attendue.split("|")
    if len(dits) == 3:
        dits = [*dits[:2], "-9", "-9", *(["?", dits[2]] if dits[0] == "touche" else [dits[2], "?"])]
    return "|".join([*dits, *["-9", "-9", "?", "?"][len(dits) - 2:]])


CASE = rappel(("Événement", "string"), ("source", "string"), ("ligne", "i32"), ("Colonne", "f64"), ("nom de la colonne", "string"), ("valeur", "string"))
BRANCHE = rappel(("événement", "string"), ("branche", "string"), ("ligne", "i32"), ("valeur", "string"))


def test_un_vi_de_rappel_par_case(tmp_path):
    """Un tableur, un arbre nomment un VI de rappel pour chacun de ces gestes. Il est appelé une fois par case, avec ses rangs,
    le nom de la colonne et la valeur du tableau entier ; une fois par branche, avec son nom. « nom », « nom de la colonne »,
    « branche » disent le même texte. Une entrée que le geste ne remplit pas garde sa valeur initiale. Un même VI sert un
    changement et une case."""
    elements = [{**FACE[0], "onCell": "Case", "onPick": "Case"}, {**FACE[2], "onOpen": "Branche", "onFold": "Branche", "onPick": ""}, FACE[4], {"global": "g5", "x": 600, "y": 20}, {"global": "g4", "x": 600, "y": 100},
                {"var": "mots", "style": "table", "x": 20, "y": 420, "on": "Case", "onCell": "Case"}]
    variables = [RANGEES[0], RANGEES[2], var("mots", "mots", "string[]", "in", ["un", "deux"])]
    d = globales(projet(tmp_path, {"Main": execute(elements, variables), "Case": CASE, "Branche": BRANCHE, "Quitter": quitter()}, types=TYPES), GLOBALES)
    assert messages(d) == (0, [], []), messages(d)
    e = lance_seul(d, "Main")
    try:
        texte = genere(d, "fl_rappels.cpp")
        assert ("// « mots » : case changée. VI de rappel : « Case ».\n" in texte and ", evenement.row(), static_cast<double>(evenement.col()), evenement.name(), flrt::text_of(valeur));\n" in texte
                and '    {"voies", rappel_1, flrt::kEventCell, "voies"},' in texte), texte
        strict(d, only={"fl_rappels.cpp"})
        assert e.etat(since=0)["hears"] == {"voies": ["cell", "pick"], "branche": ["open", "fold"], "mots": ["cell"]}
        assert e.regle("mots", ["un", "trois"])["ok"] is True
        assert annonce(e, "mots", "cell", at=[[1, 0, "Valeur"]]) == PRIS
        assert annonce(e, "voies", "cell", at=[[0, 1, "valeur"], [3, 0, "nom"]]) == PRIS and annonce(e, "voies", "pick", at=[[2, -1, ""]]) == PRIS
        assert annonce(e, "branche", "open", at=[[-1, -1, "pompe"]]) == PRIS and annonce(e, "branche", "fold", at=[[-1, -1, "pompe"]]) == PRIS
        v = e.attend(lambda v: v.get("g4") == 7 and v["g5"].count("\n") == 7)
        assert v["g5"].strip().split("\n") == [
            'changement|mots|-9|-9|?|["un", "trois"]', 'case changée|mots|1|0|Valeur|["un", "trois"]', "case changée|voies|0|1|valeur|[]", "case changée|voies|3|0|nom|[]", "case choisie|voies|2|-1||[]",
            "branche ouverte|pompe|-9|", "branche refermée|pompe|-9|"], v["g5"]
    finally:
        e.tue()


# --- l'exemple --------------------------------------------------------------------------------------------------------------

EXEMPLE = os.path.join(ROOT, "examples", "DemoCases")
CONTROLES = lambda p: [ligne["f3"] for ligne in p.valeurs["v2"]]                                             # noqa: E731 — combien de fois chaque ligne l'a été


def test_exemple(tmp_path, lance):
    """DemoCases, un relevé de cotes et une liste de pièces, dans une vue web. Une case réglée ne fait contrôler que sa ligne :
    la dernière colonne des verdicts compte les contrôles de chacune. Une case choisie, une branche ouverte ou refermée se
    lisent. Les cotes d'une pièce remplacent sa branche provisoire à la première ouverture, et n'y viennent qu'une fois.
    « Quitter », ou la fenêtre fermée, finit la boucle. Sans IHM, un programme de console, qui finit aussitôt."""
    d = str(tmp_path / "DemoCases")
    shutil.copytree(EXEMPLE, d)
    assert messages(d) == (0, [], [])
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    boucle = vi["diagram"]["nodes"][-1]["frames"][1]["nodes"][-1]
    assert vi["format"] == 53 and [f["values"] for f in boucle["frames"][0]["nodes"][0]["frames"]] == [
        [geste("cell", element="releve")], [geste("pick", element="releve")], [geste("open", element="pieces")], [geste("fold", element="pieces")], [change("v6"), FERMEE]]
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: "v2" in p.valeurs and CONTROLES(p) == [1] * 5)
    assert [ligne["f2"] for ligne in i.valeurs["v2"]] == ["bonne", "à reprendre", "bonne", "bonne", "à reprendre"], i.valeurs["v2"]
    assert i.dernier["done"] is False and i.demande("GET", f"/state?since=0&t={i.jeton}")[1]["hears"] == {"#releve": ["cell", "pick"], "#pieces": ["open", "fold"]}
    # Une mesure tapée : la page dit le tableau entier, puis la case. Sa ligne seule est contrôlée de nouveau.
    releve = i.valeurs["v1"]
    releve[1]["f4"] = 45.02
    assert i.regle("v1", releve)[1]["ok"] is True and annonce(i, "#releve", "cell", at=[[1, 3, "mesurée"]]) == PRIS
    i.attend(lambda p: CONTROLES(p) == [1, 2, 1, 1, 1])
    assert i.valeurs["v2"][1]["f2"] == "bonne" and i.valeurs["v5"] == "", i.valeurs
    # Deux cases collées dans deux lignes, puis une case choisie.
    assert annonce(i, "#releve", "cell", at=[[3, 2, "tolérance"], [4, 2, "tolérance"]]) == PRIS
    i.attend(lambda p: CONTROLES(p) == [1, 2, 1, 2, 2])
    assert annonce(i, "#releve", "pick", at=[[2, 1, "visée"]]) == PRIS
    i.attend(lambda p: p.valeurs["v5"] == "case choisie : visée, ligne 2")
    # Une pièce ouverte, refermée, rouverte : ses cotes sont là une fois. Puis une autre.
    carter = ["Carter", "Arbre/…", "Bride/…", "Carter/Alésage", "Carter/Entraxe", "Carter/Épaisseur"]
    for sorte, piece, dit, pieces in (("open", "Carter", "branche ouverte : Carter", carter), ("fold", "Carter", "branche refermée : Carter", carter), ("open", "Carter", "branche ouverte : Carter", carter),
                                      ("open", "Bride", "branche ouverte : Bride", ["Carter", "Arbre/…", "Bride", *carter[3:], "Bride/Perçages", "Bride/Planéité"])):
        assert annonce(i, "#pieces", sorte, at=[[-1, -1, piece]]) == PRIS
        i.attend(lambda p, dit=dit, pieces=pieces: (p.valeurs["v5"], p.valeurs["v3"]) == (dit, pieces))
        assert i.valeurs["v4"] == piece
    assert i.demande("POST", f"/set?t={i.jeton}", {"id": "v6", "value": True, "latch": True})[1]["ok"] is True      # « Quitter », un bouton armé
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.au_revoir() == (200, OUI) and i.sortie() == 0
    # La fenêtre fermée ; puis sans IHM.
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: "v2" in p.valeurs and CONTROLES(p) == [1] * 5)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    code, out = cli("run", d, "--sans-ihm")
    assert code == 0 and [ligne.split(" = ")[0] for ligne in out.splitlines()[-4:]] == ["pièces", "dernier geste", "verdicts", "pièce"] and out.count("contrôles: 1") == 5, out
