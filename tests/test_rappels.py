"""Les VI de rappel de l'IHM, dans le cœur (format 50 des VI, format 7 des vues) : ce qu'un élément en enregistre (« on »,
le nom d'un VI du projet) ; ce que l'analyse en dit, en refuse et en signale ; le C++ généré (fl_rappels.cpp : une fonction
par commande, et la table) ; les trois blocs qui exécutent l'IHM (« Exécuter l'IHM », « Traiter les événements »,
« Quitter l'IHM ») ; et le programme qui tourne : un geste sur la face-avant, dans la fenêtre ou dans une vue web appelle
le VI de la commande, avec sa source, sa valeur, celle d'avant et son instant.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La table et son tour s'essaient au plus près dans
tests/test_rappels_transport.py, l'éditeur dans tests/test_ui_rappels.py.

    python3 -m pytest tests/test_rappels.py
"""
import json
import os
import shutil
import subprocess
import time

from harness import ROOT, Server
from test_core import cli, node, wire
from test_arrays import strict
from test_face_avant import fini, genere, lance as lance_seul, projet
from test_globales_ihm import globales
from test_ihm import OUI, ZONE, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI as PRIS
from test_structures import struct
from test_surcharge import vi as surcharge
from test_variables import const, rd, var, wr
from test_vue_web import lit, verifie, vue

EXEMPLE = os.path.join(ROOT, "examples", "DemoRappels")
VUE = "La vue web « principale »"
# Ce que les VI de rappel d'ici écrivent : des variables globales, que l'IHM montre.
GLOBALES = [
    {"id": "g1", "name": "consigne", "type": "f64", "default": 1.5},
    {"id": "g2", "name": "double", "type": "f64"},
    {"id": "g3", "name": "dernier", "type": "string"},
    {"id": "g4", "name": "gestes", "type": "i32"},
    {"id": "g5", "name": "texte", "type": "string"},
    {"id": "g6", "name": "texte d'avant", "type": "string"},
    {"id": "g7", "name": "instant", "type": "i32"},
    {"id": "g8", "name": "mode", "type": "i32"},
]
FENETRE = {"on": True, "title": "Rappels", "zone": {"x": 0, "y": 0, "w": 800, "h": 700}}       # l'IHM du programme : sa face-avant, dans une fenêtre
MONTREES = [{"global": g["id"], "x": 300, "y": 40 + 50 * k} for k, g in enumerate(GLOBALES) if g["id"] not in ("g1", "g8")]
SORTIES = [var("code", "code", "i32", "out", -1), var("fermee", "fermée", "bool", "out", False)]


def doubler():
    """Un VI de rappel : « double » = 2 × la valeur de la commande, qu'il reçoit par son entrée « valeur »."""
    return ([rd("r", "valeur", 40, 40), const("c2", "f64", 2, 40, 100), node("mu", "num.mul", 200, 40), wr("w", "g2", 340, 44)],
            [wire(1, ("r", "out"), ("mu", "x")), wire(2, ("c2", "out"), ("mu", "y")), wire(3, ("mu", "out"), ("w", "in"))],
            [var("valeur", "valeur", "f64", "in", 0)])


def noter():
    """Un VI de rappel qui sert toute commande : il note sa source, sa valeur et celle d'avant, écrites en texte, l'instant
    du geste, et compte les gestes. Ses entrées se reconnaissent à leur nom, sans égard aux majuscules."""
    return ([rd("rs", "source", 40, 40), wr("ws", "g3", 200, 40), rd("rv", "valeur", 40, 100), wr("wv", "g5", 200, 100), rd("ra", "avant", 40, 160), wr("wa", "g6", 200, 160),
             rd("ri", "instant", 40, 220), wr("wi", "g7", 200, 220), rd("rg", "g4", 40, 280), node("inc", "num.inc", 200, 280), wr("wg", "g4", 340, 284)],
            [wire(1, ("rs", "out"), ("ws", "in")), wire(2, ("rv", "out"), ("wv", "in")), wire(3, ("ra", "out"), ("wa", "in")), wire(4, ("ri", "out"), ("wi", "in")),
             wire(5, ("rg", "out"), ("inc", "x")), wire(6, ("inc", "out"), ("wg", "in"))],
            [var("source", "Source de l'événement", "string", "in", ""), var("valeur", "Valeur", "string", "in", ""), var("avant", "valeur d’avant", "string", "in", ""),
             var("instant", "instant (ms)", "i32", "in", 0)])


def quitter(code=7):
    """Un VI de rappel qui finit « Exécuter l'IHM », avec ce code."""
    return [const("c", "i32", code, 40, 40), node("q", "ihm.quit", 200, 40)], [wire(1, ("c", "out"), ("q", "code"))], []


def execute(elements, variables=()):
    """Le VI d'où part le programme : il exécute l'IHM, et rend le code de « Quitter l'IHM » et « fenêtre fermée »."""
    return ([node("x", "ihm.run", 40, 40), wr("wc", "code", 240, 40), wr("wf", "fermee", 240, 100)],
            [wire(1, ("x", "code"), ("wc", "in")), wire(2, ("x", "closed"), ("wf", "in"))],
            [var("stop", "stop", "bool", "in", False), *variables, *SORTIES], list(elements))


def traite(elements, variables=(), pause=5):
    """Le même, qui scrute : une boucle traite les événements à chaque tour, compte ses tours, et finit quand le bloc dit
    de quitter."""
    dedans = ([node("t", "ihm.process", 40, 40), wr("wc", "code", 240, 40), wr("wf", "fermee", 240, 100), const("p", "i32", pause, 40, 200), node("at", "time.wait", 200, 200),
               node("inc", "num.inc", 40, 280), wr("wt", "tours", 200, 284)],
              [wire(1, ("t", "code"), ("wc", "in")), wire(2, ("t", "closed"), ("wf", "in")), wire(3, ("p", "out"), ("at", "ms")), wire(4, ("t", "quit"), ("L", "stop")),
               wire(5, ("L", "i"), ("inc", "x")), wire(6, ("inc", "out"), ("wt", "in"))])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 520, "h": 380, "tunnels": [], "frames": [{"nodes": dedans[0], "wires": dedans[1]}]}
    return [boucle], [], [var("stop", "stop", "bool", "in", False), *variables, *SORTIES, var("tours", "tours", "i32", "out", 0)], list(elements)


def libre():
    """Un VI de rappel qui a de tout : une entrée que l'IHM ne connaît pas, une sortie, une entrée et sortie, une « valeur »
    entière et un « Avant » flottant."""
    return ([rd("r", "seuil", 40, 40), wr("w", "rendu", 200, 40), rd("rc", "cumul", 40, 100), node("inc", "num.inc", 200, 100), wr("wc", "cumul", 340, 104)],
            [wire(1, ("r", "out"), ("w", "in")), wire(2, ("rc", "out"), ("inc", "x")), wire(3, ("inc", "out"), ("wc", "in"))],
            [var("seuil", "seuil", "f64", "in", 2.5), var("rendu", "rendu", "f64", "out", 0), var("cumul", "cumul", "i32", "inout", 3), var("valeur", "valeur", "i32", "in", 0),
             var("avant", "Avant", "f64", "in", 0)])


def banc(tmp_path, elements=None, principal=execute, nom="P", types=None, **vis):
    """Un projet : la consigne (une globale) appelle « Doubler » et la commande « stop » appelle « Quitter »."""
    if elements is None:
        elements = [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler"}, {"var": "stop", "x": 40, "y": 100, "on": "Quitter"}, *MONTREES]
    return globales(projet(tmp_path, {"Main": principal(elements), "Doubler": doubler(), "Noter": noter(), "Quitter": quitter(), **vis}, types=types, nom=nom), GLOBALES)


def messages(d):
    """Ce que dit la vérification du projet : son code, ses erreurs, ses avertissements, sans le VI qu'ils nomment."""
    code, out = cli("check", d)
    lignes = [x for x in out.splitlines() if x.startswith(("erreur", "avertissement"))]
    return code, [x.split(" : ", 1)[1] for x in lignes if x.startswith("erreur")], [x.split(" : ", 1)[1] for x in lignes if x.startswith("avertissement")]


# Une barre de menus et des onglets, chacun avec son VI de rappel : c'est leur variable, « choix », « onglet », que l'on
# règle en y choisissant. Dans une vue web, puis sur une face-avant, qui n'a pas à montrer ces variables.
MENUS = [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir"}, {"id": "quitter", "title": "Quitter"}]}]
PAGES = [{"id": "mesures", "title": "Mesures"}, {"id": "reglages", "title": "Réglages"}]
BARRE = {"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 400, "h": 30, "var": "choix", "on": "Noter", "menus": MENUS}
FEUILLETS = {"id": "feuillets", "kind": "tabs", "x": 20, "y": 60, "w": 200, "h": 120, "var": "onglet", "on": "Noter", "pages": PAGES}
MENU = {"id": "d1", "kind": "menu", "name": "Menu1", "x": 0, "y": 0, "w": 400, "h": 30, "menus": MENUS, "menuVar": "choix", "on": "Noter"}
ONGLETS = {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 20, "y": 60, "w": 200, "h": 120, "pages": PAGES, "pageVar": "onglet", "on": "Noter"}
CHOISIES = [var("choix", "choix", "string", "local", ""), var("onglet", "onglet", "string", "local", "mesures")]
EN_COMMANDE = [{"var": "choix", "role": "control"}, {"var": "onglet", "role": "control"}]
CACHEES = [{**v, "hidden": True} for v in EN_COMMANDE]


# --- ce qu'un élément enregistre ---------------------------------------------------------------------------------------------

def test_format_50_et_modele(tmp_path):
    """L'élément d'une face-avant nomme son VI de rappel sous « on » : le nom d'un VI ; des onglets, une barre de menus de
    même. Le VI dont un élément en a un passe au format 50, et seulement lui. Ce que le cœur ne connaît pas est écarté à la
    lecture : un nom qu'un VI ne peut pas porter, autre chose qu'un texte, la clé d'un décor qui ne règle rien. Un format à
    venir ne se lit pas."""
    elements = [{"var": "stop", "x": 40, "y": 100, "on": "  Quitter "}, {"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler", "style": "slider"},
                {"var": "code", "x": 300, "y": 40, "on": 12}, {"var": "fermee", "x": 300, "y": 100, "on": "a/b"}, {"global": "g2", "x": 300, "y": 160, "on": ""},
                {"id": "d4", "kind": "frame", "x": 10, "y": 10, "w": 200, "h": 200, "text": "Commandes", "on": "Doubler"}, {**ONGLETS, "on": " Noter"}, MENU, *CACHEES]
    d = banc(tmp_path, elements, principal=lambda e: execute(e, CHOISIES), Sans=execute([{"var": "stop", "x": 40, "y": 100}]))
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans"):
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})[0] == 200
        lu = srv.get("/api/vi?project=P&vi=Main")[1]
    assert [e.get("on") for e in lu["panel"]["items"]] == ["Quitter", "Doubler", None, None, None, None, "Noter", "Noter", None, None]
    texte = lit(d, "Main.vi.json")
    assert json.loads(texte)["format"] == 50
    assert '    {"var": "stop", "x": 40, "y": 100, "on": "Quitter"},\n' in texte, texte
    assert '    {"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler", "style": "slider"},\n' in texte, texte
    assert texte.count('"on"') == 4 and '"pageVar": "onglet", "on": "Noter"}' in texte and '"menuVar": "choix", "on": "Noter"}' in texte, texte
    assert json.loads(lit(d, "Sans.vi.json"))["format"] < 46
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out    # le VI est écarté du projet, et l'outil le dit


def dessin(elements, **fenetre):
    """Le modèle d'une vue dessinée : sa fenêtre, ses éléments."""
    return {"format": 2, "window": {"title": "Rappels", "w": 400, "h": 300, **fenetre}, "items": list(elements)}


GLISSE = {"id": "glisse", "kind": "slider", "var": "g1", "role": "control", "x": 20, "y": 20, "max": 10, "on": "Doubler"}
ARRET = {"id": "arret", "kind": "button", "var": "stop", "x": 20, "y": 80, "text": "Quitter", "on": "Quitter"}
VU = {"id": "vu", "kind": "field", "var": "g2", "x": 200, "y": 20}


def test_format_7_des_vues(tmp_path):
    """L'élément d'une vue dessinée nomme son VI de rappel de la même façon. La vue dont un élément en a un s'écrit au
    format 7, et seulement elle. Sur un décor, ou sous un nom qu'un VI ne peut pas porter, la clé est écartée, et l'outil
    le dit. Un format à venir ne se lit pas, et ne s'enregistre pas."""
    titre = {"id": "titre", "kind": "label", "x": 20, "y": 140, "text": "Banc", "on": "Doubler"}
    champ = {"id": "champ", "kind": "field", "var": "g8", "role": "control", "x": 20, "y": 200, "on": 3}
    d = vue(banc(tmp_path, []), dessin([{**GLISSE, "on": " Doubler  "}, ARRET, VU, titre, champ]), {})
    chemin = ("ihm", "principale", "vue.ihm.json")
    assert verifie(d)[2] == ["ihm/principale/vue.ihm.json : le VI de rappel de l'élément « titre » (« on ») est ignoré : ce décor ne règle aucune commande.",
                             "ihm/principale/vue.ihm.json : le VI de rappel de l'élément « champ » (« on ») est ignoré : ce n'est pas le nom d'un VI."]
    with Server(workspace=str(tmp_path)) as srv:
        lue = srv.get("/api/view?project=P")[1]
        assert [e.get("on") for e in lue["model"]["items"]] == ["Doubler", "Quitter", None, None, None]
        assert srv.post("/api/view/save", {"project": "P", "model": lue["model"], "digest": lue["digest"]})[0] == 200
        texte = lit(d, *chemin)
        assert json.loads(texte)["format"] == 7
        assert '    {"id": "glisse", "kind": "slider", "var": "g1", "role": "control", "x": 20, "y": 20, "max": 10, "on": "Doubler"},\n' in texte, texte
        assert texte.count('"on"') == 2, texte
        # Sans VI de rappel, la vue garde son format.
        sans = json.loads(json.dumps(lue["model"]))
        for e in sans["items"]:
            e.pop("on", None)
        assert srv.post("/api/view/save", {"project": "P", "model": sans, "digest": ""})[0] == 200
        assert json.loads(lit(d, *chemin))["format"] == 2
        ecrit = lit(d, *chemin)
        # 8 : un tableur, un arbre ; 9 : un geste (tests/test_gestes.py).
        assert srv.post("/api/view/save", {"project": "P", "model": {**sans, "format": 11}, "digest": ""}) == (400, {"error": "Le modèle de la vue ne se lit pas."})
        assert lit(d, *chemin) == ecrit
    vue(d, {**dessin([VU]), "format": 11}, {})
    assert verifie(d)[:2] == (1, ["ihm/principale/vue.ihm.json : format plus récent que cette version de l'outil."])


# --- ce que l'analyse refuse et signale ---------------------------------------------------------------------------------------

def inadaptes():
    """Des VI que l'IHM ne sait pas appeler seule, à côté de ceux de l'essai : une fonction qui a une surcharge (« Moyenne »),
    une forme variadique du C++, une sortie répétable, un VI qui lit le texte de son argument."""
    return {"Moyenne": ([], [], [var("a", "a", "f64", "in", 0)]), "Variadique": ([], [], [{**var("x", "x", "i64[]", "in"), "repeat": True, "form": "c"}]),
            "Sortante": ([], [], [{**var("y", "y", "f64[]", "out"), "repeat": True}]), "Texte": ([node("t", "argtext", 40, 40, var="v")], [], [var("v", "v", "f64", "in", 0)])}


def test_ce_qu_un_vi_de_rappel_ne_peut_pas_etre(tmp_path):
    """Un VI de rappel est un VI du projet que l'IHM appelle seule. L'analyse refuse, sur la face-avant qui le nomme : un
    VI qui n'existe pas ; un VI générique, une surcharge, une entrée répétable, « Lieu de l'appel » — rien ne les appellerait
    comme il faut — ; le VI d'où part le programme, ou un VI qui l'appelle ; un VI qui exécute l'IHM. Chacun de ces refus
    se dit une fois par VI, et le projet ne se construit pas."""
    appelle = lambda vi: ([node("s", "subvi", 40, 40, vi=vi)], [], [])                                        # noqa: E731
    vis = {
        "Generique": ([rd("r", "x", 40, 40), wr("w", "y", 200, 40)], [wire(1, ("r", "out"), ("w", "in"))], [var("x", "x", "any", "in"), var("y", "y", "auto", "out")]),
        "Repete": ([], [], [{**var("x", "x", "f64[]", "in"), "repeat": True}]),
        "Lieu": ([node("l", "callsite", 40, 40)], [], []),
        "Rond": appelle("Main"),
        "Execute": ([node("x", "ihm.run", 40, 40)], [], []),
        "Dessus": appelle("Execute"),
    }
    noms = ["Absent", "Generique", "Repete", "Lieu", "Main", "Rond", "Dessus", "Execute"]
    variables = [var(f"c{k}", f"commande {k}", "f64", "in", 0) for k in range(len(noms) + 1)]
    elements = [{"var": f"c{k}", "x": 40, "y": 40 + 40 * k, "on": nom} for k, nom in enumerate(noms)] + [{"var": f"c{len(noms)}", "x": 40, "y": 600, "on": "Generique"}]
    d = globales(projet(tmp_path, {"Main": execute(elements, variables), **vis}), GLOBALES)
    code, erreurs, avertissements = messages(d)
    dit = lambda k, nom: f"« commande {k} » nomme le VI de rappel « {nom} »"                                # noqa: E731
    assert code == 1 and avertissements == []
    assert erreurs == [
        dit(0, "Absent") + ", qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche (« Au changement »), ou retirez-le.",
        dit(1, "Generique") + " : c'est un VI générique, dont le type T vient de chaque appel : l'IHM ne lui en donne pas.",
        dit(2, "Repete") + " : il a une entrée ou une sortie répétable : l'IHM ne sait pas combien lui en donner.",
        dit(3, "Lieu") + " : il lit le lieu de son appel ou le texte de ses arguments (« Lieu de l'appel », « Texte de l'argument ») : l'IHM ne l'appelle d'aucun diagramme.",
        dit(4, "Main") + " : c'est le VI d'où part le programme : il s'exécute déjà, et c'est lui qui exécute l'IHM.",
        dit(5, "Rond") + " : il appelle le VI « Main », d'où part le programme, qui s'exécute déjà.",
        dit(6, "Dessus") + " : il exécute l'IHM (bloc « Exécuter l'IHM », dans le VI « Execute »), et c'est elle qui l'appelle. Dans un VI de rappel, « Quitter l'IHM » rend la main à "
                           "celui qui l'exécute.",
        dit(7, "Execute") + " : il exécute l'IHM (bloc « Exécuter l'IHM »), et c'est elle qui l'appelle. Dans un VI de rappel, « Quitter l'IHM » rend la main à celui qui l'exécute.",
    ], erreurs
    code, out = cli("gen", d, "--face", "Main")
    assert code == 1 and out.strip().splitlines()[-1] == "Erreur : Sur la face-avant du VI « Main », " + erreurs[0], out
    # Une surcharge — ou la fonction qui en a une, ou celle qui en serait la seule — : l'IHM ne choisirait pas entre les
    # fonctions de ce nom. Une forme variadique, une sortie répétable, « Texte de l'argument » : refusés de même.
    noms = ["Moyenne", "Moyenne (2)", "Seule (2)", "Variadique", "Sortante", "Texte"]
    elements = [{"var": f"c{k}", "x": 40, "y": 40 + 40 * k, "on": nom} for k, nom in enumerate(noms)]
    d = projet(tmp_path, {"Main": execute(elements, [var(f"c{k}", f"commande {k}", "f64", "in", 0) for k in range(len(noms))]), **inadaptes()}, nom="Surcharge")
    deux = var("a", "a", "f64", "in", 0), var("b", "b", "f64", "in", 0)
    surcharge(d, "Moyenne (2)", ([], [], list(deux)), overload="Moyenne")
    surcharge(d, "Seule (2)", ([], [], list(deux)), overload="Seule")
    entre = " : c'est une surcharge de la fonction « %s » : l'IHM ne choisit pas entre elles."
    repetee = " : il a une entrée ou une sortie répétable : l'IHM ne sait pas combien lui en donner."
    assert messages(d)[1] == [
        dit(0, "Moyenne") + entre % "Moyenne", dit(1, "Moyenne (2)") + entre % "Moyenne", dit(2, "Seule (2)") + entre % "Seule", dit(3, "Variadique") + repetee,
        dit(4, "Sortante") + repetee,
        dit(5, "Texte") + " : il lit le lieu de son appel ou le texte de ses arguments (« Lieu de l'appel », « Texte de l'argument ») : l'IHM ne l'appelle d'aucun diagramme.",
    ], messages(d)


def test_ce_qu_un_vi_de_rappel_recoit(tmp_path):
    """Les entrées d'un VI de rappel qui portent un nom convenu reçoivent l'événement, et leur type doit s'y prêter : un
    texte pour « source », un nombre pour « instant ». « valeur » et « avant » ont le type de la commande, un type où il
    se convertit comme sur un fil, ou le type texte, qui reçoit toute valeur. Un même VI sert donc un flottant et un entier,
    pas un flottant et un booléen : l'erreur est dite pour la commande qui ne convient pas. Les autres entrées, et les
    sorties, sont des valeurs : une file d'attente n'aurait personne pour la donner."""
    seul = lambda v: ([], [], [v])                                                                              # noqa: E731
    vis = {
        "Source": seul(var("s", "source", "f64", "in", 0)),
        "Instant": seul(var("i", "Instant", "string", "in", "")),
        "File": seul(var("q", "file", "queue<f64>", "in")),
        "Rend": seul(var("q", "rendue", "queue<f64>", "out")),
        "Entier": seul(var("v", "valeur", "i32", "in", 0)),
        "Texte": ([], [], [var("v", "VALEUR", "string", "in", ""), var("a", "Avant", "string", "in", "")]),
        "Avant": seul(var("a", "valeur d'avant", "bool", "in", False)),
        "Libre": ([], [], [var("x", "seuil", "f64", "in", 2.5), var("y", "rendu", "f64", "out", 0), var("z", "cumul", "i32", "inout", 3)]),
    }
    # Une commande par VI, toutes des flottants : une face-avant montre une variable une fois.
    variables = [var(f"n{k}", f"nombre {k}", "f64", "in", 0) for k in range(len(vis))]
    elements = [{"var": f"n{k}", "x": 40, "y": 40 + 40 * k, "on": nom} for k, nom in enumerate(vis)]
    d = globales(projet(tmp_path, {"Main": execute(elements, variables), **vis}), GLOBALES)
    dit = lambda quoi, nom: f"« {quoi} » nomme le VI de rappel « {nom} »"                                     # noqa: E731
    valeurs = "un VI de rappel n'a pour entrées et pour sorties que des valeurs."
    code, erreurs, avertissements = messages(d)
    assert code == 1 and avertissements == []
    assert erreurs == [
        dit("nombre 0", "Source") + " : son entrée « source » (flottant (DBL)) reçoit le nom de la commande : il lui faut le type texte.",
        dit("nombre 1", "Instant") + " : son entrée « Instant » (chaîne) reçoit l'instant du geste, en millisecondes : il lui faut un type de nombre.",
        dit("nombre 2", "File") + " : son entrée « file » (file d'attente de flottants (DBL)) ne reçoit rien de l'IHM : " + valeurs,
        dit("nombre 3", "Rend") + " : sa sortie « rendue » (file d'attente de flottants (DBL)) ne va nulle part : " + valeurs,
        dit("nombre 6", "Avant") + ", dont l'entrée « valeur d'avant » (booléen) ne reçoit pas sa valeur (flottant (DBL)) : donnez à cette entrée ce type, un type où il se "
                                    "convertit, ou le type texte, qui reçoit toute valeur écrite comme par « Afficher ».",
    ], erreurs
    # Les mêmes VI, sur un booléen et sur un texte : « Entier » ne les reçoit pas, « Texte » reçoit tout, « Libre » ne lit rien.
    elements = [{"var": quoi, "x": 40, "y": 40 + 40 * k, "on": nom} for k, (quoi, nom) in enumerate((
        ("marche", "Entier"), ("nom", "Entier"), ("marche", "Texte"), ("nom", "Texte"), ("nombre", "Texte"), ("marche", "Avant"), ("nom", "Libre")))]
    for k, e in enumerate(elements):
        e["var"], e["was"] = f"c{k}", e["var"]                     # une commande par élément, du type de celle qu'il nommait
    variables = [var(e["var"], f"{e['was']} {k}", {"nombre": "f64", "marche": "bool", "nom": "string"}[e["was"]], "in") for k, e in enumerate(elements)]
    d = globales(projet(tmp_path, {"Main": execute([{k: v for k, v in e.items() if k != "was"} for e in elements], variables), **vis}, nom="Types"), GLOBALES)
    recoit = " ne reçoit pas sa valeur "
    code, erreurs, avertissements = messages(d)
    assert code == 1 and avertissements == [] and [x.split(recoit)[0] + recoit + x.split(recoit)[1].split(" : ")[0] for x in erreurs] == [
        dit("marche 0", "Entier") + ", dont l'entrée « valeur » (entier (I32))" + recoit + "(booléen)",
        dit("nom 1", "Entier") + ", dont l'entrée « valeur » (entier (I32))" + recoit + "(chaîne)",
    ], erreurs


def test_ce_que_l_analyse_signale(tmp_path):
    """Sans empêcher de construire, l'analyse dit ce qui ne fera rien : le VI de rappel d'un indicateur, que l'utilisateur
    ne règle pas ; un VI de rappel qui traite les événements, bloc qui n'y traite rien, dit une fois quel que soit le nombre
    de ses commandes ; une IHM qui a des VI de rappel alors qu'aucun VI du programme ne l'exécute. La face-avant de chaque VI est vue comme si le programme partait de lui :
    c'est le cas de tout VI qu'on exécute seul. Celle d'un VI qui ne s'exécute pas seul ne dit rien, ni un élément retiré
    de la face-avant : on ne le règle pas."""
    elements = [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Scrute"}, {"global": "g2", "x": 40, "y": 100, "on": "Doubler"},
                {"var": "code", "x": 40, "y": 160, "on": "Doubler"}, {"var": "stop", "x": 40, "y": 220, "on": "Dessus"},
                {"global": "g8", "role": "control", "x": 40, "y": 280, "on": "Scrute"}]
    scrute = ([node("t", "ihm.process", 40, 40)], [], [])
    oisif = ([], [], [var("stop", "stop", "bool", "in", False), var("x", "x", "any", "in")], [{"var": "stop", "x": 40, "y": 40, "on": "Absent"}])
    d = banc(tmp_path, elements, Scrute=scrute, Dessus=([node("s", "subvi", 40, 40, vi="Scrute")], [], []),
             Seul=([], [], [var("stop", "stop", "bool", "in", False), var("retire", "retiré", "bool", "in", False)],
                   [{"var": "stop", "x": 40, "y": 40, "on": "Quitter"}, {"var": "retire", "hidden": True, "on": "Absent"}]), Generique=oisif,
             Muet=([], [], [var("vu", "vu", "bool", "out", False)], [{"var": "vu", "x": 40, "y": 40, "on": "Quitter"}]))
    code, erreurs, avertissements = messages(d)
    assert code == 0 and erreurs == []
    jamais = ", qui ne sera jamais appelé : c'est un indicateur, que l'utilisateur ne règle pas."
    traite_ = " : dans un VI de rappel, ce bloc ne traite rien — les événements attendent que le VI ait fini."
    assert avertissements == [
        "La variable globale « consigne » nomme le VI de rappel « Scrute », qui traite les événements (bloc « Traiter les événements »)" + traite_,
        "La variable globale « double » nomme le VI de rappel « Doubler »" + jamais,
        "« code » nomme le VI de rappel « Doubler »" + jamais,
        "« stop » nomme le VI de rappel « Dessus », qui traite les événements (bloc « Traiter les événements », dans le VI « Scrute »)" + traite_,
        "« vu » nomme le VI de rappel « Quitter »" + jamais,                               # et rien de plus : aucun VI n'est à appeler
        "La face-avant a des VI de rappel, et aucun VI du programme n'exécute l'IHM : aucun ne sera appelé. Posez « Exécuter l'IHM » (famille IHM) dans le diagramme du VI « Seul », "
        "ou « Traiter les événements » dans sa boucle.",
    ], avertissements
    # À qui l'avertissement est dit : au VI dont la face-avant nomme le VI de rappel.
    code, out = cli("check", d)
    assert "avertissement [Seul] : La face-avant a des VI de rappel" in out and "avertissement [Main] : « code » nomme" in out and "[Generique]" not in out, out
    # Scruter suffit à exécuter l'IHM : plus rien à dire.
    d = banc(tmp_path, principal=traite, nom="Scrutee")
    assert messages(d) == (0, [], [])


def test_un_vi_de_rappel_qui_a_des_erreurs(tmp_path):
    """Un VI de rappel, ou un VI qu'il appelle, contient une erreur : rien ne se génère, et l'outil dit lequel corriger,
    comme pour un sous-VI. Le même VI, que l'IHM n'appelle plus, n'empêche rien : il n'est pas du programme."""
    casse = {"Casse": ([node("s", "subvi", 40, 40, vi="Perdu")], [], []), "Dessus": ([node("s", "subvi", 40, 40, vi="Casse")], [], [])}
    arret = {"var": "stop", "x": 40, "y": 100, "on": "Quitter"}
    for nom, elements, attendu in (("Appele", [{**arret, "on": "Dessus"}], 1), ("Libre", [arret], 0)):
        d = banc(tmp_path, elements, nom=nom, **casse)
        avec_ihm(d, FENETRE)
        code, out = cli("gen", d)
        assert code == attendu and ("Le VI « Casse » contient des erreurs : corrigez-les avant de générer le code." in out) == (attendu == 1), out


def test_ce_que_l_editeur_en_apprend(tmp_path):
    """L'état du workspace, d'où l'éditeur tire l'arborescence, dit à part les sous-VI d'un VI et ses VI de rappel : ceux de
    sa face-avant, sauf d'un élément retiré, et ceux de la vue dessinée du projet, avec l'élément qui en a un et la variable
    qu'il règle ; un projet qui n'en a pas n'en parle pas, ni la vue écrite à la main, qui n'en appelle aucun. Chaque
    remarque de l'analyse sur une face-avant dit l'élément dont elle parle, sous la clé que lui donne l'éditeur ; ce qu'elle
    dit de la vue, ou de l'IHM entière, n'en a pas."""
    elements = [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Noter"}, {"var": "stop", "x": 40, "y": 100, "on": "Absent"}, {"var": "gain", "hidden": True, "on": "Quitter"},
                {"global": "g8", "role": "control", "x": 40, "y": 160, "on": "Absent"}]
    principal = lambda e: (lambda n, f, v, el: (n + [node("s", "subvi", 40, 200, vi="Doubler")], f, v, el))(*execute(e, [var("gain", "gain", "f64", "in", 0)]))  # noqa: E731
    vue(banc(tmp_path, elements, principal=principal, Seul=([], [], [var("a", "a", "bool", "in", False)], [{"var": "a", "x": 40, "y": 40, "on": "Quitter"}])),
        dessin([{**GLISSE, "on": "Quitter"}, {**ARRET, "on": "Absent"}, VU]), {})
    vue(banc(tmp_path, [], nom="Page"), {**dessin([GLISSE]), "page": "index.html"})
    banc(tmp_path, [], nom="Sans")
    with Server(workspace=str(tmp_path)) as srv:
        etats = {p["name"]: {k: p.get(k) for k in ("calls", "callbacks", "viewCallbacks")} for p in srv.get("/api/state")[1]["projects"]}
        dits = srv.post("/api/check", {"project": "P", "overrides": {}})[1]["diagnostics"]
    assert etats == {"P": {"calls": {"Main": ["Doubler"]}, "callbacks": {"Main": ["Absent", "Noter"], "Seul": ["Quitter"]},
                           "viewCallbacks": [{"element": "glisse", "var": "g1", "on": "Quitter"}, {"element": "arret", "var": "stop", "on": "Absent"}]},
                     "Page": {"calls": {}, "callbacks": None, "viewCallbacks": None}, "Sans": {"calls": {}, "callbacks": None, "viewCallbacks": None}}, etats
    assert [(d["severity"], d.get("vi", ""), d.get("element"), d["message"].split(", ")[0].split(" : ")[0]) for d in dits] == [
        ("error", "Main", "v:stop", "« stop » nomme le VI de rappel « Absent »"),
        ("error", "Main", "g:g8", "La variable globale « mode » nomme le VI de rappel « Absent »"),
        ("warning", "Seul", None, "La face-avant a des VI de rappel"),
        ("error", "", None, VUE),
    ], dits


def test_dans_une_vue_web_les_memes_regles(tmp_path):
    """Les VI de rappel d'une vue dessinée suivent les mêmes règles, dites avec le nom de l'élément et sa sorte. Un élément
    qui n'est lié à rien n'appelle rien : la vue le dit déjà. Une vue écrite à la main qui garde des éléments ne dit pas au
    programme quelle variable chacun règle : leurs VI de rappel ne sont pas appelés, et l'outil le dit."""
    elements = [{**GLISSE, "on": "Absent"}, {**ARRET, "on": "Main"}, {**VU, "on": "Doubler"}, {"id": "libre", "kind": "switch", "x": 20, "y": 200, "on": "Doubler"},
                {"id": "note", "kind": "field", "var": "g8", "role": "control", "x": 20, "y": 240, "on": "Doubler"}]
    d = vue(banc(tmp_path, [], principal=lambda e: ([], [], [var("stop", "stop", "bool", "in", False)], e)), dessin(elements), {})
    element = lambda nom, sorte, vi: f"{VUE} : l'élément « {nom} » ({sorte}) nomme le VI de rappel « {vi} »"  # noqa: E731
    code, erreurs, avertissements = verifie(d)
    assert code == 1 and erreurs == [
        element("glisse", "une glissière", "Absent") + ", qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche (« Au changement »), ou retirez-le.",
        element("arret", "un bouton", "Main") + " : c'est le VI d'où part le programme : il s'exécute déjà, et c'est lui qui exécute l'IHM.",
    ], erreurs
    assert avertissements == [
        VUE + " : l'élément « libre » (un interrupteur) n'est lié à aucune variable : il est dessiné, et ne fait rien.",
        element("vu", "un champ", "Doubler") + ", qui ne sera jamais appelé : il montre un indicateur, que l'utilisateur ne règle pas.",
        VUE + " a des VI de rappel, et aucun VI du programme n'exécute l'IHM : aucun ne sera appelé. Posez « Exécuter l'IHM » (famille IHM) dans le diagramme du VI « Main », "
              "ou « Traiter les événements » dans sa boucle.",
    ], avertissements
    code, out = cli("gen", d)
    assert code == 1 and out.strip().splitlines()[-1] == "Erreur : " + erreurs[0], out
    # Écrite à la main, avec les éléments de l'outil.
    main = {**dessin([GLISSE, ARRET]), "page": "index.html"}
    d = vue(banc(tmp_path, [], nom="Main_"), main)
    assert verifie(d) == (0, [], [VUE + " est écrite à la main : les VI de rappel de ses éléments (« on ») ne sont pas appelés. Ils le sont dans une vue dessinée."])
    code, out = cli("gen", d)
    assert code == 0 and "fl_rappels.cpp" in out, out                # le VI principal exécute l'IHM : la table attend « fenêtre fermée »
    assert "flrt::Callbacks rappels({}, true);" in genere(d, "fl_rappels.cpp")


def des_choix(i, deja=0):
    """Trois articles et un onglet choisis dans un programme, puis « stop » : « Noter » est appelé à chacun, avec le nom
    de la variable, celui qu'on a choisi, celui d'avant. Rend ce que le programme montrait à la fin. deja : les appels
    d'avant."""
    i.attend(lambda p: p.valeurs.get("onglet") == "mesures")
    for nieme, (commande, valeur, avant) in enumerate((("choix", "ouvrir", ""), ("choix", "ouvrir", "ouvrir"), ("onglet", "reglages", "mesures"), ("choix", "quitter", "ouvrir")), deja + 1):
        assert i.regle(commande, valeur) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("g4") == nieme)
        assert [i.valeurs[k] for k in ("g3", "g5", "g6")] == [commande, valeur, avant]
    assert i.regle("stop", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    montre = dict(i.valeurs)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties) == {"code": "7", "fermée": "false"}, i.sorties
    return montre


def test_un_menu_et_des_onglets_en_ont_un(tmp_path, lance):
    """Une barre de menus, des onglets d'une vue nomment un VI de rappel comme une commande : il est appelé à chaque choix,
    le même article deux fois de suite compris, et reçoit le nom de l'article, de l'onglet. Leurs variables ne servent qu'à
    cela : le diagramme n'en lit ni n'en écrit aucune, et elles existent quand même dans le programme. Sans variable, ou
    avec un indicateur, le VI ne serait jamais appelé : l'outil le dit. Un autre décor n'en a pas."""
    principal = lambda e: execute(e, CHOISIES)  # noqa: E731
    d = vue(banc(tmp_path, [], principal=principal), {**dessin([BARRE, FEUILLETS, ARRET, *({"id": f"vu{k}", "kind": "field" if k in (4, 7) else "text", "var": f"g{k}", "x": 20, "y": 200 + 30 * k}
                                                                                          for k in range(3, 8))]), "vars": EN_COMMANDE}, {})
    assert verifie(d) == (0, [], [])
    construit(d)
    assert '    {"choix", rappel_1},    // « choix »\n    {"onglet", rappel_2},   // « onglet »\n    {"stop", rappel_3}      // « stop »\n}, true);' in genere(d, "fl_rappels.cpp")
    assert ('    // Variables locales\n    flrt::Control<std::string> choix("choix", "choix", std::string(""));\n'
            '    flrt::Control<std::string> onglet("onglet", "onglet", std::string("mesures"));\n\n    // Exécuter l\'IHM [x]\n') in genere(d, "face_Main.cpp"), genere(d, "face_Main.cpp")
    des_choix(lance(programme(d), env=VITE))
    # Ce qui n'en appellera pas.
    libre_ = lambda e: {k: v for k, v in e.items() if k != "var"}                                              # noqa: E731
    sans = {**dessin([libre_(BARRE), FEUILLETS, {**libre_(FEUILLETS), "id": "seuls", "x": 230, "w": 160}, {"id": "bord", "kind": "frame", "x": 20, "y": 200, "w": 90, "h": 60, "on": "Noter"}]), "vars": []}
    d = vue(banc(tmp_path, [], principal=principal, nom="Sans"), sans, {})
    code, erreurs, avertissements = verifie(d)
    assert (code, erreurs) == (0, []) and avertissements == [
        "ihm/principale/vue.ihm.json : le VI de rappel de l'élément « bord » (« on ») est ignoré : ce décor ne règle aucune commande.",
        VUE + " : l'élément « menus » (une barre de menus) nomme le VI de rappel « Noter », qui ne sera jamais appelé : aucune variable ne reçoit l'article choisi. "
              "Donnez-lui une commande de texte (« Variable de l'article choisi »).",
        VUE + " : l'élément « seuls » (des onglets) nomme le VI de rappel « Noter », qui ne sera jamais appelé : aucune variable ne dit l'onglet montré. "
              "Donnez-leur une commande (« Variable de l'onglet montré »).",
        VUE + " : l'élément « feuillets » (des onglets) nomme le VI de rappel « Noter », qui ne sera jamais appelé : il montre un indicateur, que l'utilisateur ne règle pas.",
    ], avertissements


def test_ceux_d_une_face_avant_aussi(tmp_path, lance):
    """Une barre de menus, des onglets d'une face-avant en ont un de même : leur variable, que la feuille la montre ou
    non, le fait appeler à chaque choix, qu'elle soit du VI ou du projet. L'élément de cette variable peut en nommer un
    autre : les deux sont appelés, dans l'ordre des éléments ; le même, une seule fois. Sans variable, avec un
    indicateur, avec une variable qui ne dit pas un article ou un onglet, le VI ne serait jamais appelé : l'outil le dit
    de ce décor, par son ID."""
    compter = ([rd("r", "g8", 40, 40), node("inc", "num.inc", 160, 40), wr("w", "g8", 300, 44)], [wire(1, ("r", "out"), ("inc", "x")), wire(2, ("inc", "out"), ("w", "in"))], [])
    stop = {"var": "stop", "x": 20, "y": 200, "on": "Quitter"}
    montre = {"var": "choix", "role": "control", "x": 240, "y": 60, "on": "Compter"}
    d = avec_ihm(banc(tmp_path, [MENU, ONGLETS, montre, {**CACHEES[1], "on": "Compter"}, stop, *MONTREES, {"global": "g8", "x": 300, "y": 440}],
                      principal=lambda e: execute(e, CHOISIES), Compter=compter), FENETRE)
    assert messages(d) == (0, [], [])
    construit(d)
    rappels = genere(d, "fl_rappels.cpp")
    assert ('    {"choix", rappel_1},    // « choix »\n    {"onglet", rappel_2},   // « onglet »\n    {"stop", rappel_3}      // « stop »\n}, true);' in rappels
            and "// « choix » : valeur changée. VI de rappel : « Noter », « Compter »." in rappels
            and "// « onglet » : valeur changée. VI de rappel : « Noter »." in rappels), rappels                    # un élément retiré de la feuille n'en appelle pas
    assert des_choix(lance(programme(d), env=VITE))["g8"] == 3
    # La barre et sa variable nomment le même : un appel par choix. D'autres onglets règlent une variable globale, le numéro
    # de l'onglet montré.
    encore = [{**ONGLETS, "id": "d3", "name": "Onglets2", "y": 300, "pageVar": "g8"}, {"global": "g8", "role": "control", "hidden": True}]
    d = avec_ihm(banc(tmp_path, [MENU, {**montre, "on": "Noter"}, ONGLETS, CACHEES[1], *encore, stop, *MONTREES], principal=lambda e: execute(e, CHOISIES), nom="Meme"), FENETRE)
    assert messages(d) == (0, [], [])
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("g8") == 0)
    assert i.regle("g8", 1) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("g4") == 1)
    assert [i.valeurs[k] for k in ("g3", "g5", "g6")] == ["mode", "1", "0"]
    des_choix(i, 1)
    # Ce qui n'en appellera pas.
    autres = [var("vue", "vue", "string", "out", ""), var("rang", "rang", "i32", "in", 0), var("actif", "actif", "bool", "in", False)]
    sans = [{k: v for k, v in MENU.items() if k != "menuVar"}, {**ONGLETS, "pageVar": "vue"}, {**MENU, "id": "d3", "name": "Menu2", "menuVar": "rang"},
            {**ONGLETS, "id": "d4", "name": "Onglets2", "pageVar": "actif"}, {**ONGLETS, "id": "d5", "name": "Onglets3", "pageVar": "rang"},
            {**{k: v for k, v in ONGLETS.items() if k != "pageVar"}, "id": "d6", "name": "Onglets4"}, stop]
    d = banc(tmp_path, sans, principal=lambda e: execute(e, autres), nom="Sans")
    jamais = lambda nom: f"Le décor « {nom} » nomme le VI de rappel « Noter », qui ne sera jamais appelé : "               # noqa: E731
    assert messages(d) == (0, [], [
        jamais("Menu1") + "aucune variable ne reçoit l'article choisi. Donnez-lui une commande de texte (« Variable de l'article choisi »).",
        jamais("Onglets4") + "aucune variable ne dit l'onglet montré. Donnez-leur une commande (« Variable de l'onglet montré »).",
        jamais("Onglets1") + "il montre un indicateur, que l'utilisateur ne règle pas.",
        jamais("Menu2") + "« rang » (entier (I32)) ne reçoit pas le nom d'un article. Il faut un texte.",
        jamais("Onglets2") + "« actif » (booléen) ne dit pas un onglet. Il faut un nombre ou un texte.",
    ])


# --- le code généré -----------------------------------------------------------------------------------------------------------

POINT = {"id": "t2", "kind": "cluster", "name": "Point", "fields": [{"id": "f1", "name": "x", "type": "f64"}, {"id": "f2", "name": "y", "type": "f64", "default": 1.5}]}
RICHE = """\
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_events.h"
#include "fl_types.h"
#include "fl_panel_types.h"
#include "vi_Doubler.h"
#include "vi_Libre.h"
#include "vi_Noter.h"
#include "vi_Quitter.h"
#include "vi_Viser.h"

namespace {

// « consigne », une variable globale : valeur changée. VI de rappel : « Doubler ».
void rappel_1(const flrt::EventTaken& evenement)
{
    const double valeur = flrt::event_value<double>(evenement.value());
    vi_Doubler(valeur);
}

// « stop » : valeur changée. VI de rappel : « Quitter ».
void rappel_2(const flrt::EventTaken&)
{
    vi_Quitter();
}

// « niveau » : valeur changée. VI de rappel : « Noter ».
void rappel_3(const flrt::EventTaken& evenement)
{
    const int32_t valeur = flrt::event_value<int32_t>(evenement.value());
    const int32_t avant = flrt::event_value<int32_t>(evenement.before());
    vi_Noter(evenement.source(), flrt::text_of(valeur), flrt::text_of(avant), evenement.time());
}

// « mode », une variable globale : valeur changée. VI de rappel : « Noter ».
void rappel_4(const flrt::EventTaken& evenement)
{
    const int32_t valeur = flrt::event_value<int32_t>(evenement.value());
    const int32_t avant = flrt::event_value<int32_t>(evenement.before());
    vi_Noter(evenement.source(), flrt::text_of(valeur), flrt::text_of(avant), evenement.time());
}

// « gain » : valeur changée. VI de rappel : « Libre ».
void rappel_5(const flrt::EventTaken& evenement)
{
    const double valeur = flrt::event_value<double>(evenement.value());
    const double avant = flrt::event_value<double>(evenement.before());
    int32_t a1_cumul = 3;
    double a1_rendu{};   // sa sortie « rendu », que rien ne lit
    vi_Libre(2.5, a1_cumul, flrt::to_i32(valeur), avant, a1_rendu);
}

// « où » : valeur changée. VI de rappel : « Viser ».
void rappel_6(const flrt::EventTaken& evenement)
{
    const flt::Point valeur = flrt::event_value<flt::Point>(evenement.value());
    const flt::Point avant = flrt::event_value<flt::Point>(evenement.before());
    vi_Viser(flrt::text_of(avant), valeur, static_cast<double>(evenement.time()));
}

// La table des VI de rappel : une ligne par commande. Inscrite avant main, elle reçoit ce que fait l'utilisateur dès
// que la fenêtre est ouverte ; rien n'est appelé tant que le diagramme n'exécute pas l'IHM.
flrt::Callbacks rappels({
    {"g1", rappel_1},       // « consigne », une variable globale
    {"stop", rappel_2},     // « stop »
    {"niveau", rappel_3},   // « niveau »
    {"g8", rappel_4},       // « mode », une variable globale
    {"gain", rappel_5},     // « gain »
    {"ou", rappel_6}        // « où »
}, true);   // et « fenêtre fermée », qui finit « Exécuter l'IHM »

}  // namespace
"""


def riche(tmp_path, principal=execute, nom="P"):
    """Un projet où chaque cas se rencontre : une commande globale, une locale ; un VI sans entrée ; un VI qui sert deux
    commandes, de types différents, lues en texte ; une valeur convertie ; une entrée libre, une sortie, une entrée et
    sortie ; un type du projet."""
    elements = [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler"}, {"var": "stop", "x": 40, "y": 100, "on": "Quitter"},
                {"var": "niveau", "x": 40, "y": 160, "on": "Noter"}, {"global": "g8", "role": "control", "x": 40, "y": 220, "on": "Noter"},
                {"var": "gain", "x": 40, "y": 280, "on": "Libre"}, {"var": "ou", "x": 40, "y": 340, "on": "Viser"}, {"var": "libre", "x": 40, "y": 460}, *MONTREES]
    variables = [var("niveau", "niveau", "i32", "in", 0), var("gain", "gain", "f64", "in", 0), var("ou", "où", "Point", "in"), var("libre", "libre", "bool", "in", False)]
    viser = ([rd("r", "avant", 40, 40), wr("w", "g5", 200, 40)], [wire(1, ("r", "out"), ("w", "in"))],
             [var("valeur", "VALEUR", "Point", "in"), var("avant", "Valeur d'avant", "string", "in", ""), var("instant", "Instant", "f64", "in", 0)])
    return banc(tmp_path, elements, principal=lambda e: principal(e, variables), nom=nom, types=[POINT], Libre=libre(), Viser=viser)


def test_le_fichier_genere(tmp_path):
    """fl_rappels.cpp : une fonction par commande qui a un VI de rappel, dans l'ordre des éléments, et la table qui les
    donne à la bibliothèque d'exécution. La fonction ne lit de l'événement que ce que ses VI en reçoivent ; une entrée que
    l'IHM ne connaît pas reçoit sa valeur initiale, une sortie une variable que rien ne lit ; la valeur est convertie comme
    sur un fil, ou écrite en texte. Le fichier se compile sans avertissement, avec g++ et clang++, et après les macros de
    <windows.h>. Les VI de rappel sont du programme, bien qu'aucun diagramme ne les appelle."""
    d = riche(tmp_path)
    assert messages(d) == (0, [], [])
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    fichiers = [x.strip() for x in out.splitlines()[1:]]
    assert fichiers[fichiers.index("face_Main.cpp"):][:3] == ["face_Main.cpp", "fl_rappels.cpp", "fl_types.h"], fichiers
    assert {"vi_Doubler.cpp", "vi_Libre.cpp", "vi_Noter.cpp", "vi_Quitter.cpp", "vi_Viser.cpp", "fl_events.h", "panel_events.h"} <= set(fichiers), fichiers
    texte = genere(d, "fl_rappels.cpp")
    assert texte.split("\n", 2)[2] == RICHE, texte
    assert texte.startswith("// Généré par Filaire ") and " — les VI de rappel de l'IHM du projet « P » : ce que l'utilisateur règle dans la fenêtre appelle un VI.\n" in texte
    cmake = genere(d, "CMakeLists.txt")
    assert cmake.count("fl_rappels.cpp") == 1 and cmake.index("face_Main.cpp") < cmake.index("fl_rappels.cpp"), cmake
    strict(d, only={"fl_rappels.cpp", "face_Main.cpp", "vi_Quitter.cpp", "vi_Libre.cpp", "vi_Viser.cpp"})
    # La même IHM, celle du programme : le même fichier, à côté du VI principal.
    avec_ihm(d, FENETRE)
    assert messages(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0 and "fl_rappels.cpp" in out and "vi_Viser.cpp" in out, out
    assert genere(d, "fl_rappels.cpp").split("\n", 2)[2] == RICHE
    strict(d, only={"fl_rappels.cpp"})


def test_ce_qui_ne_change_pas(tmp_path):
    """Sans VI de rappel ni bloc qui exécute l'IHM, rien n'est écrit de plus, et le programme ne reçoit pas fl_events.h.
    Avec l'un des blocs et sans VI de rappel, la table est vide : elle n'attend que « fenêtre fermée ». Avec des VI de
    rappel et sans bloc, la table ne l'attend pas : la fenêtre fermée finit le programme, comme avant. Sans IHM
    (« --sans-ihm », un programme de console), il n'y a ni table ni VI de rappel : les blocs rendent aussitôt."""
    sans = [{"global": "g1", "role": "control", "x": 40, "y": 40}, {"var": "stop", "x": 40, "y": 100}, *MONTREES]
    oisif = lambda e: ([], [], [var("stop", "stop", "bool", "in", False)], e)                                   # noqa: E731
    d = banc(tmp_path, sans, principal=oisif, nom="Sans")
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0 and "fl_rappels.cpp" not in out and "fl_events.h" not in out and "vi_Doubler" not in out, out
    # Le bloc, sans VI de rappel.
    d = banc(tmp_path, sans, nom="Bloc")
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0 and "fl_rappels.cpp" in out and "vi_Doubler" not in out, out
    texte = genere(d, "fl_rappels.cpp")
    assert texte.split("\n", 2)[2] == """\
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_events.h"

namespace {

// Aucune commande de l'IHM n'a de VI de rappel : la table n'attend que « fenêtre fermée », qui finit « Exécuter l'IHM ».
// Inscrite avant main, elle l'apprend même si la fenêtre est fermée avant que le diagramme n'exécute l'IHM.
flrt::Callbacks rappels({}, true);

}  // namespace
""", texte
    strict(d, only={"fl_rappels.cpp", "face_Main.cpp"})
    # Des VI de rappel, sans bloc.
    d = banc(tmp_path, principal=oisif, nom="Rappels")
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0 and "fl_rappels.cpp" in out and "vi_Doubler.cpp" in out, out
    assert '    {"stop", rappel_2}   // « stop »\n}, false);   // rien n\'exécute l\'IHM : aucun VI n\'est appelé\n' in genere(d, "fl_rappels.cpp")
    strict(d, only={"fl_rappels.cpp"})
    # Sans IHM : le programme de console, et celui qu'on construit sans son IHM.
    d = banc(tmp_path, nom="Console")
    for options in ((), ("--sans-ihm",)):
        if options:
            avec_ihm(d, FENETRE)
        code, out = cli("gen", d, *options)
        assert code == 0 and "fl_rappels.cpp" not in out and "vi_Doubler" not in out and "fl_events.h" in out, out
        assert not os.path.exists(os.path.join(d, "build", "gen", "fl_rappels.cpp"))


# --- le programme qui tourne ------------------------------------------------------------------------------------------------

def sorties_de(lignes):
    """Ce qu'un programme écrit à sa fin : « nom = valeur », une sortie par ligne."""
    return dict(ligne.split(" = ", 1) for ligne in lignes)


GESTES = [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler"}, {"var": "stop", "x": 40, "y": 100, "on": "Quitter"},
          {"var": "niveau", "x": 40, "y": 160, "on": "Noter"}, {"global": "g8", "role": "control", "x": 40, "y": 220, "on": "Noter"},
          {"var": "marche", "x": 40, "y": 280, "action": "latch-release", "on": "Noter"}, {"var": "nom", "x": 40, "y": 340, "on": "Noter"}, *MONTREES]
COMMANDES = [var("niveau", "niveau", "i32", "in", 0), var("marche", "marche", "bool", "in", False), var("nom", "nom", "string", "in", "banc")]


def test_les_gestes_sur_la_face_avant(tmp_path):
    """Un VI exécuté depuis sa face-avant, qui exécute l'IHM. Un geste sur une commande appelle son VI de rappel, qui reçoit
    sa valeur ; un VI qui sert plusieurs commandes reçoit le nom de celle qui a changé, sa valeur et celle d'avant écrites
    en texte, et l'instant du geste. Régler la même valeur est un geste de plus. Un bouton à armement reste enfoncé le
    temps de son VI, puis retombe. Les gestes sont servis dans l'ordre. « Quitter l'IHM », appelé par un VI de rappel,
    finit « Exécuter l'IHM », qui rend son code : le diagramme continue, et le VI finit de lui-même."""
    d = banc(tmp_path, GESTES, principal=lambda e: execute(e, COMMANDES))
    assert messages(d) == (0, [], [])
    e = lance_seul(d, "Main")
    try:
        depart = time.time()
        assert e.regle("g1", 4) == PRIS
        v = e.attend(lambda v: v.get("g2") == 8)
        assert v.get("g4", 0) == 0                                # « Doubler » ne compte pas les gestes
        assert e.regle("niveau", 3) == PRIS
        v = e.attend(lambda v: v.get("g4") == 1)
        assert (v["g3"], v["g5"], v["g6"]) == ("niveau", "3", "0")
        premier = v["g7"]
        assert e.regle("g8", 2) == PRIS                           # une globale : dite par son nom
        v = e.attend(lambda v: v.get("g4") == 2)
        assert (v["g3"], v["g5"], v["g6"]) == ("mode", "2", "0")
        assert e.regle("g8", 2) == PRIS                           # la même valeur : un geste de plus
        v = e.attend(lambda v: v.get("g4") == 3)
        assert (v["g3"], v["g5"], v["g6"]) == ("mode", "2", "2") and premier <= v["g7"] <= premier + 1000 * (time.time() - depart) + 50
        assert e.regle("nom", "été « 1 »") == PRIS
        v = e.attend(lambda v: v.get("g4") == 4)
        assert (v["g3"], v["g5"], v["g6"]) == ("nom", "été « 1 »", "banc")
        assert e.regle("marche", True, latch=True) == PRIS
        v = e.attend(lambda v: v.get("g4") == 5 and v.get("marche") is False)
        assert (v["g3"], v["g5"], v["g6"]) == ("marche", "true", "false")   # le VI a lu « vrai », et le bouton est retombé après lui
        for k in range(10, 16):                                   # six gestes d'affilée : tous servis, dans l'ordre
            assert e.regle("niveau", k) == PRIS
        v = e.attend(lambda v: v.get("g4") == 11)
        assert (v["g3"], v["g5"], v["g6"]) == ("niveau", "15", "14")
        assert e.done is False                                    # le VI attend toujours : rien ne l'a fini
        assert e.regle("stop", True) == PRIS
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert code == 0 and err == "", (code, err)
    assert sorties_de(out.splitlines()) == {"code": "7", "fermée": "false"}, out


def test_dans_la_fenetre_du_programme(tmp_path, lance):
    """Un programme à IHM. Ce que l'utilisateur règle dans la fenêtre appelle le VI de rappel de la commande. Il ferme la
    fenêtre : « Exécuter l'IHM » rend la main, « fenêtre fermée » vraie et le code nul, et le diagramme finit de lui-même.
    Sans bloc qui exécute l'IHM, la fenêtre fermée arrête le programme comme avant, et aucun VI n'est appelé."""
    d = avec_ihm(banc(tmp_path, GESTES, principal=lambda e: execute(e, COMMANDES)), FENETRE)
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.regle("g1", 3) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("g2") == 6)
    assert i.regle("niveau", 5) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("g4") == 1 and p.valeurs.get("g3") == "niveau" and p.valeurs.get("g5") == "5")
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    assert sorties_de(i.sorties) == {"code": "0", "fermée": "true"}, i.sorties
    # « Quitter l'IHM », dans la fenêtre : le code du VI de rappel.
    i = lance(programme(d), env=VITE)
    assert i.regle("stop", True) == (200, PRIS)
    i.attend(lambda p: p.fini)                                    # le diagramme a fini ; la fenêtre reste, comme toujours
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    assert sorties_de(i.sorties) == {"code": "7", "fermée": "false"}, i.sorties
    # Rien n'exécute l'IHM : le diagramme relit lui-même sa commande d'arrêt, comme avant. Les gestes n'appellent rien, et
    # la fenêtre fermée finit le programme sur-le-champ, sans rendre ses sorties.
    dedans = ([rd("rs", "stop", 40, 40), const("p", "i32", 5, 40, 120), node("at", "time.wait", 200, 120)], [wire(1, ("rs", "out"), ("L", "stop")), wire(2, ("p", "out"), ("at", "ms"))])
    tours = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 420, "h": 240, "tunnels": [], "frames": [{"nodes": dedans[0], "wires": dedans[1]}]}
    d = avec_ihm(banc(tmp_path, nom="Oisif", principal=lambda e: ([tours], [], [var("stop", "stop", "bool", "in", False), var("fini", "fini", "bool", "out", True)], e)), FENETRE)
    assert messages(d)[2] == ["La face-avant a des VI de rappel, et aucun VI du programme n'exécute l'IHM : aucun ne sera appelé. Posez « Exécuter l'IHM » (famille IHM) dans le "
                              "diagramme du VI « Main », ou « Traiter les événements » dans sa boucle."]
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.regle("g1", 3) == (200, PRIS)
    assert i.regle("stop", True) == (200, PRIS)
    i.attend(lambda p: p.fini)                                    # la boucle a lu « stop » : le diagramme a fini
    assert i.valeurs.get("g2", 0) == 0 and i.valeurs["g1"] == 3   # « Doubler » n'a pas été appelé, ni « Quitter »
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties) == {"fini": "true"}, i.sorties
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: "g1" in p.valeurs)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == [], i.sorties


def test_traiter_les_evenements(tmp_path, lance):
    """Le diagramme qui fait autre chose entre deux gestes : sa boucle traite les événements à chaque tour. Le bloc appelle
    les VI de rappel de ce qui attend et rend aussitôt ; la boucle tourne entre-temps. « Quitter l'IHM » lui fait rendre
    « quitter » vrai, avec le code ; la fenêtre fermée aussi, avec « fenêtre fermée »."""
    principal = lambda e: traite(e, COMMANDES)                                                                 # noqa: E731
    d = banc(tmp_path, GESTES, principal=principal)
    assert messages(d) == (0, [], [])
    e = lance_seul(d, "Main")
    try:
        v = e.attend(lambda v: v.get("tours", 0) >= 3)
        assert v.get("g4", 0) == 0 and v["code"] == 0 and v["fermee"] is False
        assert e.regle("g1", 4) == PRIS
        v = e.attend(lambda v: v.get("g2") == 8)
        tours = v["tours"]
        e.attend(lambda v: v["tours"] >= tours + 3)               # la boucle tourne toujours : le bloc n'attend pas
        for k in range(1, 5):
            assert e.regle("niveau", k) == PRIS
        v = e.attend(lambda v: v.get("g4") == 4)
        assert (v["g3"], v["g5"], v["g6"]) == ("niveau", "4", "3")
        assert e.regle("stop", True) == PRIS
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert code == 0 and err == "", (code, err)
    sorties = sorties_de(out.splitlines())
    assert (sorties["code"], sorties["fermée"]) == ("7", "false") and int(sorties["tours"]) >= tours + 3, sorties
    # Dans la fenêtre du programme : la fermer finit la boucle.
    avec_ihm(d, FENETRE)
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.regle("g1", 2.5) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("g2") == 5 and p.valeurs.get("tours", 0) >= 2)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    sorties = sorties_de(i.sorties)
    assert (sorties["code"], sorties["fermée"]) == ("0", "true") and int(sorties["tours"]) >= 2, i.sorties


def test_un_programme_sans_fenetre(tmp_path):
    """Un programme de console, ou construit sans son IHM, n'a pas de fenêtre : rien ne viendra. « Exécuter l'IHM » rend
    aussitôt, « fenêtre fermée » vraie ; « Traiter les événements » dit de quitter dès le premier tour ; « Quitter l'IHM »
    ne fait rien attendre. Le programme finit de lui-même."""
    d = banc(tmp_path, nom="Console")
    code, out = cli("run", d)
    assert code == 0 and sorties_de(out.splitlines()[-2:]) == {"code": "0", "fermée": "true"}, out
    d = avec_ihm(banc(tmp_path, GESTES, principal=lambda e: traite(e, COMMANDES), nom="SansIhm"), FENETRE)
    code, out = cli("run", d, "--sans-ihm")
    assert code == 0 and sorties_de(out.splitlines()[-3:]) == {"code": "0", "fermée": "true", "tours": "1"}, out
    # « Quitter l'IHM » demandé avant d'exécuter l'IHM : le bloc rend aussitôt, pour cette raison-là, avec son code.
    suite = struct("S", "sequence", 20, 20, 700, 300, frames=[
        ([const("c", "i32", 9, 40, 40), node("q", "ihm.quit", 200, 40)], [wire(1, ("c", "out"), ("q", "code"))]),
        ([node("x", "ihm.run", 40, 40), wr("wc", "code", 240, 40), wr("wf", "fermee", 240, 100)], [wire(2, ("x", "code"), ("wc", "in")), wire(3, ("x", "closed"), ("wf", "in"))])])
    d = projet(tmp_path, {"Main": ([suite], [], SORTIES)}, nom="Avant")
    code, out = cli("run", d)
    assert code == 0 and sorties_de(out.splitlines()[-2:]) == {"code": "9", "fermée": "false"}, out


def test_une_erreur_dans_un_vi_de_rappel(tmp_path):
    """Une erreur levée par un VI de rappel remonte à « Exécuter l'IHM », dans le diagramme qui exécute l'IHM : une gestion
    d'erreur l'y attrape, et le programme continue ; à défaut elle arrête le programme, et dit le VI qui l'a levée. Le
    bouton armé qui l'a provoquée est retombé."""
    casser = ([const("c", "i32", 42, 40, 40), const("m", "string", "trop", 40, 100), node("b", "err.raise", 220, 40)],
              [wire(1, ("c", "out"), ("b", "code")), wire(2, ("m", "out"), ("b", "message"))], [])
    elements = [{"var": "marche", "x": 40, "y": 40, "action": "latch-release", "on": "Casser"}]
    corps = ([node("x", "ihm.run", 40, 40), wr("wc", "code", 240, 40)], [wire(1, ("x", "code"), ("wc", "in"))])
    essai = struct("T", "try", 20, 20, 620, 420, frames=[corps, ([wr("we", "erreur", 200, 60)], [wire(70, ("T", "code"), ("we", "in"))]), ([], [])])
    variables = [var("marche", "marche", "bool", "in", False), var("code", "code", "i32", "out", -1), var("erreur", "erreur", "i32", "out", 0)]
    d = projet(tmp_path, {"Main": ([essai], [], variables, elements), "Casser": casser})
    assert messages(d) == (0, [], [])
    e = lance_seul(d, "Main")
    try:
        assert e.regle("marche", True, latch=True) == PRIS
        valeurs, code, out, err = fini(e)
    finally:
        e.tue()
    assert code == 0 and err == "", (code, err)
    assert sorties_de(out.splitlines()) == {"code": "-1", "erreur": "42"} and valeurs["marche"] is False, (out, valeurs)
    # Sans gestion d'erreur : le programme s'arrête sur elle.
    d = projet(tmp_path, {"Main": (*corps, variables, elements), "Casser": casser}, nom="Nue")
    e = lance_seul(d, "Main")
    try:
        assert e.regle("marche", True, latch=True) == PRIS
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert code == 1 and err.startswith("Erreur 42 : trop (VI « Casser », bloc b)"), (code, err)


def test_dans_une_vue_web(tmp_path, lance):
    """Le programme d'une vue dessinée. Plusieurs éléments règlent la même commande, chacun avec son VI de rappel : un geste
    les appelle tous, dans l'ordre des éléments, et un VI nommé deux fois n'est appelé qu'une fois. La fenêtre fermée finit
    « Exécuter l'IHM »."""
    elements = [GLISSE, {"id": "saisie", "kind": "field", "var": "consigne", "role": "control", "x": 20, "y": 140, "on": "Noter"},
                {"id": "rotatif", "kind": "knob", "var": "g1", "role": "control", "x": 200, "y": 140, "max": 10, "on": "Doubler"}, ARRET, VU,
                *({"id": f"vu{k}", "kind": "text" if k in (3, 5, 6) else "field", "var": f"g{k}", "x": 200, "y": 20 + 30 * k} for k in range(3, 8))]
    d = vue(banc(tmp_path, []), dessin(elements), {})
    assert verifie(d) == (0, [], [])
    construit(d)
    texte = genere(d, "fl_rappels.cpp")
    assert """\
// « consigne », une variable globale : valeur changée. VI de rappel : « Doubler », « Noter ».
void rappel_1(const flrt::EventTaken& evenement)
{
    const double valeur = flrt::event_value<double>(evenement.value());
    const double avant = flrt::event_value<double>(evenement.before());
    vi_Doubler(valeur);
    vi_Noter(evenement.source(), flrt::text_of(valeur), flrt::text_of(avant), evenement.time());
}
""" in texte, texte
    assert '    {"g1", rappel_1},    // « consigne », une variable globale\n    {"stop", rappel_2}   // « stop »\n}, true);' in texte, texte
    i = lance(programme(d), env=VITE)
    assert i.regle("g1", 3) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("g4") == 1)
    assert [i.valeurs[k] for k in ("g2", "g3", "g5", "g6")] == [6, "consigne", "3", "1.5"]
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    assert sorties_de(i.sorties) == {"code": "0", "fermée": "true"}, i.sorties
    i = lance(programme(d), env=VITE)
    assert i.regle("stop", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties) == {"code": "7", "fermée": "false"}, i.sorties


# --- renommer, supprimer un VI de rappel -------------------------------------------------------------------------------------

def test_renommer_et_supprimer_un_vi_de_rappel(tmp_path):
    """Renommer un VI que des éléments nomment : la face-avant de chaque VI et la vue du projet le suivent, sans rien changer
    d'autre à leurs fichiers. Une vue que l'outil ne lit pas en entier garde le sien, intact : la récrire en perdrait.
    Supprimer un VI de rappel ne retire rien : l'analyse dit quels éléments le nommaient."""
    elements = [{**GLISSE, "on": "Noter"}, ARRET, {"id": "titre", "kind": "label", "x": 20, "y": 140, "text": "Noter"}]
    d = vue(banc(tmp_path, GESTES, principal=lambda e: execute(e, COMMANDES), Autre=([], [], [var("stop", "stop", "bool", "in", False)], [{"var": "stop", "x": 40, "y": 40, "on": "Noter"}])),
            dessin(elements), {})
    assert verifie(d) == (0, [], [])
    with Server(workspace=str(tmp_path)) as srv:
        # Les fichiers tels que l'outil les écrit : ce qui change ensuite ne tient qu'au renommage.
        for vi in ("Main", "Autre"):
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": srv.get(f"/api/vi?project=P&vi={vi}")[1]})[0] == 200
        lue = srv.get("/api/view?project=P")[1]
        assert srv.post("/api/view/save", {"project": "P", "model": lue["model"], "digest": lue["digest"]})[0] == 200
        avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "Autre.vi.json", "ihm/principale/vue.ihm.json")}
        assert srv.post("/api/vi/rename", {"project": "P", "vi": "Noter", "newName": "Journal"})[0] == 200
        for f, texte in avant.items():
            assert lit(d, *f.split("/")) == texte.replace('"on": "Noter"', '"on": "Journal"'), f
        assert lit(d, "Main.vi.json").count('"on": "Journal"') == 4 and lit(d, "ihm/principale/vue.ihm.json").count('"on": "Journal"') == 1
        assert '"text": "Noter"' in lit(d, "ihm/principale/vue.ihm.json")           # un texte n'est pas un nom de VI
        assert verifie(d) == (0, [], [])
        code, out = cli("gen", d)
        assert code == 0 and "vi_Journal.cpp" in out and "vi_Journal(" in genere(d, "fl_rappels.cpp"), out
        # Supprimer : rien n'est retiré des éléments.
        assert srv.post("/api/vi/delete", {"project": "P", "vi": "Journal"})[0] == 200
    code, erreurs, avertissements = messages(d)
    absent = " nomme le VI de rappel « Journal », qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche (« Au changement »), ou retirez-le."
    assert code == 1 and sorted(erreurs) == sorted([quoi + absent for quoi in (
        "« stop »", "« niveau »", "La variable globale « mode »", "« marche »", "« nom »", VUE + " : l'élément « glisse » (une glissière)")]), erreurs
    d = vue(banc(tmp_path, nom="Abimee"), dessin([{**GLISSE, "on": "Noter"}, {**ARRET, "role": "maitre"}]), {})
    avant = lit(d, "ihm", "principale", "vue.ihm.json")
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.post("/api/vi/rename", {"project": "Abimee", "vi": "Noter", "newName": "Journal"})[0] == 200
    assert os.path.exists(os.path.join(d, "Journal.vi.json")) and lit(d, "ihm", "principale", "vue.ihm.json") == avant


# --- les trois blocs --------------------------------------------------------------------------------------------------------

def test_les_trois_blocs_du_catalogue():
    """« Exécuter l'IHM », « Traiter les événements », « Quitter l'IHM » : trois blocs ordinaires du catalogue, famille IHM,
    groupe « VI de rappel », à la suite l'un de l'autre. Leurs bornes, ce qu'ils appellent dans la bibliothèque d'exécution,
    et l'en-tête qu'ils amènent ; « Exécuter l'IHM » est un bloc qui attend. Leur description dit ce qu'ils font en
    français, et nomme la fonction de LabWindows/CVI que l'utilisateur connaît."""
    with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as f:
        blocs = json.load(f)["blocks"]
    rang = {b["id"]: k for k, b in enumerate(blocs)}
    assert rang["ihm.process"] == rang["ihm.run"] + 1 and rang["ihm.quit"] == rang["ihm.run"] + 2
    execute_, traite_, quitte = (blocs[rang[i]] for i in ("ihm.run", "ihm.process", "ihm.quit"))
    assert [b["name"] for b in (execute_, traite_, quitte)] == ["Exécuter l'IHM", "Traiter les événements", "Quitter l'IHM"]
    for b in (execute_, traite_, quitte):
        assert (b["category"], b["group"], b["style"], b["includes"]) == ("IHM", "VI de rappel", "block", ['"fl_events.h"']), b["id"]
        assert "vi de rappel" in b["keywords"] and "callback" in b["keywords"] and len(b["description"]) > 200, b["id"]
    assert [b["id"] for b in blocs if b.get("group") == "VI de rappel"] == ["ihm.run", "ihm.process", "ihm.quit"]
    assert execute_.get("waits") is True and "waits" not in traite_ and "waits" not in quitte
    assert "inputs" not in execute_ and execute_["outputs"] == [{"id": "code", "name": "code", "type": "i32"}, {"id": "closed", "name": "fenêtre fermée", "type": "bool"}]
    assert "inputs" not in traite_ and traite_["outputs"] == [{"id": "quit", "name": "quitter", "type": "bool"}, {"id": "code", "name": "code", "type": "i32"},
                                                           {"id": "closed", "name": "fenêtre fermée", "type": "bool"}]
    assert quitte["inputs"] == [{"id": "code", "name": "code", "type": "i32", "default": 0}] and "outputs" not in quitte
    assert execute_["code"] == ["$code = flrt::run_ui($closed, $ICI);"] and traite_["code"] == ["$quit = flrt::process_ui($code, $closed);"] and quitte["code"] == ["flrt::quit_ui($code);"]
    for b, fonction in ((execute_, "RunUserInterface"), (traite_, "ProcessSystemEvents"), (quitte, "QuitUserInterface")):
        assert fonction in b["description"] and "LabWindows/CVI" in b["description"], b["id"]


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoRappels, une alimentation de laboratoire dont la face-avant est l'IHM du programme. Son diagramme ne lit aucune
    commande : « Exécuter l'IHM » attend, et chaque geste appelle le VI de sa commande — « Régler » pour la consigne et la
    charge, « Commuter » pour « Marche » et « Arrêt », qu'il distingue par sa source, « Quitter ». Un VI de rappel est un VI
    comme un autre : « Calculer », que deux d'entre eux appellent, l'est au départ par le diagramme. « Quitter » rend la main
    avec le code 1, la fenêtre fermée avec 0 ; ce qui suit coupe la sortie. Sans IHM, le même projet est un programme de
    console, où « Exécuter l'IHM » rend la main aussitôt."""
    d = str(tmp_path / "DemoRappels")
    shutil.copytree(EXEMPLE, d)
    assert messages(d) == (0, [], [])
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    rappels = {e.get("var") or e.get("global"): e["on"] for e in vi["panel"]["items"] if "on" in e}
    assert vi["format"] == 50 and rappels == {"g1": "Régler", "g2": "Régler", "v1": "Commuter", "v2": "Commuter", "v3": "Quitter"}
    assert not [n for n in vi["diagram"]["nodes"] if n["type"] == "var" and n["props"]["access"] == "read"]       # le diagramme ne lit rien
    construit(d)
    texte = genere(d, "fl_rappels.cpp")
    for ligne in ("    vi_Regler(evenement.source(), avant, valeur, evenement.time());\n", "    vi_Commuter(evenement.source());\n"):
        assert texte.count(ligne) == 2, (ligne, texte)
    assert texte.count("    vi_Quitter();\n") == 1 and '    {"v3", rappel_5}    // « quitter »\n}, true);' in texte, texte
    i = lance(programme(d), env=VITE)
    # La sortie est coupée : la consigne se règle, la tension reste nulle.
    i.attend(lambda p: "g7" in p.valeurs)
    assert (i.valeurs["g1"], i.valeurs["g2"], i.valeurs["g3"], i.valeurs["g4"], i.valeurs["g7"]) == (12, 20, False, 0, ""), i.valeurs
    assert i.regle("g1", 15) == (200, PRIS)
    i.attend(lambda p: p.valeurs["g7"].startswith("consigne : 12 → 15, à "))
    assert i.valeurs["g7"].endswith(" ms") and i.valeurs["g4"] == 0, i.valeurs
    # « Marche », puis la charge : la tension est celle de la consigne, le courant et la puissance suivent la loi d'Ohm.
    presse = lambda ident: i.demande("POST", f"/set?t={i.jeton}", {"id": ident, "value": True, "latch": True})[1]["ok"]     # noqa: E731 — un bouton armé
    assert presse("v1") is True
    i.attend(lambda p: p.valeurs["g4"] == 15 and p.valeurs["g5"] == 0.75 and p.valeurs["g6"] == 11.25)
    assert i.valeurs["g3"] is True and i.valeurs["g7"] == "marche", i.valeurs
    assert i.regle("g2", 50) == (200, PRIS)
    i.attend(lambda p: p.valeurs["g5"] == 0.3 and p.valeurs["g6"] == 4.5)
    assert i.valeurs["g7"].startswith("charge : 20 → 50, à "), i.valeurs
    assert presse("v2") is True
    i.attend(lambda p: p.valeurs["g4"] == 0 and p.valeurs["g5"] == 0 and p.valeurs["g6"] == 0)
    assert i.valeurs["g3"] is False and i.valeurs["g7"] == "arrêt" and i.fini is False, i.valeurs
    # « Quitter », la sortie sous tension : elle est coupée avant de partir.
    assert presse("v1") is True
    i.attend(lambda p: p.valeurs["g3"] is True)
    assert presse("v3") is True
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.valeurs["g3"] is False, i.valeurs
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties) == {"code": "1", "fenêtre fermée": "false"}, i.sorties
    # La fenêtre fermée : le bloc rend la main, et le programme finit de lui-même.
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: "g7" in p.valeurs)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties) == {"code": "0", "fenêtre fermée": "true"}, i.sorties
    # Sans IHM : un programme de console, sans fenêtre à attendre.
    code, out = cli("run", d, "--sans-ihm")
    assert code == 0 and sorties_de(out.splitlines()[-2:]) == {"code": "0", "fenêtre fermée": "true"}, out
