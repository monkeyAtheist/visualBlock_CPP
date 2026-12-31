"""Le nœud « Méthode » de l'IHM, dans le cœur (format 52 des VI) : ce qu'un VI en enregistre (« ihmcall », sa cible et sa
méthode) ; ce que l'analyse en dit, en refuse et en signale, et les méthodes qu'elle dit à l'éditeur de chaque cible ; le C++
généré (un appel du runtime là où l'IHM du programme montre la cible, rien ailleurs) ; et le programme qui tourne : l'ordre
arrive à la fenêtre avec l'état, une fois ; une commande reprend sa valeur initiale ; la fenêtre se ferme — sur la
face-avant d'un VI exécuté seul, sur celle du programme, sur une vue web, depuis un sous-VI.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. Les ordres s'essaient au plus près dans
tests/test_methodes_transport.py ; ce que la fenêtre en fait, dans tests/test_ui_methodes.py et tests/test_vue_bureau.py.

    python3 -m pytest tests/test_methodes.py
"""
import json
import os
import re
import shutil
import subprocess
import time

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_evenements import FERMEE, STOP, cadre, change, fin, structure, tourne
from test_face_avant import fini, genere, lance as lance_seul, projet
from test_gestes import bilan
from test_globales_ihm import globales
from test_ihm import ZONE, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI
from test_proprietes import prop
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_web import lit, vue

EXEMPLE = os.path.join(ROOT, "examples", "DemoMethodes")
IHM = {"on": True, "title": "Banc des méthodes", "zone": ZONE, "stop": "stop"}
FENETRE = {"window": True}
# Les méthodes de la table : leur clé, leur nom, à qui elles s'adressent.
METHODES = {"focus": ("Donner le clavier", ["keyboard"]), "reset": ("Remettre à la valeur initiale", ["value", "window"]), "clear": ("Effacer le graphe", ["chart"]),
            "scroll": ("Montrer une ligne", ["text", "list", "table"]), "show": ("Ouvrir la fenêtre", ["popup"]),
            "front": ("Mettre au premier plan", ["window", "popup"]), "close": ("Fermer la fenêtre", ["window", "popup"])}
CHOISIR = " Choisissez une autre méthode dans sa fiche, ou une autre cible."

# Le banc : un texte, un journal de quatre lignes, un graphe qui trace « mesure » et « moyenne » ; un panneau tient « niveau »
# et des onglets, dont le second montre « mode » ; l'onglet montré suit « onglet », que rien ne montre.
VARIABLES = [var("nom", "nom", "string", "in", "banc"), var("niveau", "niveau", "i32", "in", 7), var("mode", "mode", "bool", "in", False),
             var("journal", "journal", "string", "out", "un\ndeux"), var("mesure", "mesure", "f64", "out", 0), var("moyenne", "moyenne", "f64", "out", 0),
             var("onglet", "onglet", "string", "local", "un")]
PAGES = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]
FACE = [{"var": "nom", "x": 40, "y": 40}, {"var": "journal", "x": 40, "y": 100, "lines": 4}, {"var": "mesure", "style": "chart", "x": 300, "y": 40, "more": ["moyenne", "absente"]},
        {"var": "moyenne", "x": 300, "y": 260},
        {"id": "d1", "kind": "panel", "name": "Reglages", "x": 40, "y": 220, "w": 240, "h": 200},
        {"id": "d2", "kind": "tabs", "name": "Feuillets", "in": "d1", "x": 10, "y": 60, "w": 200, "h": 120, "pages": PAGES, "pageVar": "onglet"},
        {"var": "niveau", "in": "d1", "x": 10, "y": 10}, {"var": "mode", "in": "d2", "page": "deux", "x": 10, "y": 10},
        {"id": "d3", "kind": "text", "name": "Titre", "x": 40, "y": 10, "text": "Banc"}]


def methode(nid, x, y, quoi, cible):
    """Un nœud « Méthode » : ce qu'il fait faire (None : rien encore), et sa cible ({"var": …}, {"global": …}, {"element": …},
    {"decor": …} ou FENETRE)."""
    return node(nid, "ihmcall", x, y, **cible, **({"method": quoi} if quoi is not None else {}))


def a_la_suite(nid, *etapes):
    """Une séquence : une étape par cadre, (nœuds, fils)."""
    return struct(nid, "sequence", 40, 40, 160 * len(etapes), 120, frames=[(*etape, {"w": 160}) for etape in etapes])


def repart(variable):
    """Ce que contient un cadre qui, d'un seul trait, écrit 5 puis 6 dans cette variable, efface le graphe qui la trace, et y
    écrit 7."""
    def ecrit(k, v):
        return [const(f"k{k}", "f64", v, 10, 40), wr(f"w{k}", variable, 90, 44)], [wire(160 + k, (f"k{k}", "out"), (f"w{k}", "in"))]
    return [a_la_suite("Sr", ecrit(1, 5), ecrit(2, 6), ([methode("Mr", 40, 40, "clear", {"var": variable})], []), ecrit(3, 7))], []


def banc(ordres, elements=None, variables=(), attentes=None, autres=None):
    """Le VI d'essai. Dans une boucle, une structure d'événements : un cadre par ordre, {commande: (méthode, cible[, ligne])},
    qui l'exécute une fois à chaque changement de sa commande, après une attente si « attentes » lui en donne une, en ms ;
    « niveau » changé s'écrit dans « mesure » ; « stop » réglé ou la fenêtre fermée finit la boucle. autres : d'autres
    commandes, et ce que leur cadre contient, {commande: (nœuds, fils)}."""
    cadres = [cadre([change(commande)], noeuds, fils) for commande, (noeuds, fils) in (autres or {}).items()]
    for k, (commande, (quoi, cible, *ligne)) in enumerate(ordres.items()):
        noeuds, fils = [methode(f"M{k}", 200, 40, quoi, cible)], []
        if ligne:
            noeuds.append(const(f"l{k}", "i32", ligne[0], 40, 40))
            fils.append(wire(200 + k, (f"l{k}", "out"), (f"M{k}", "line")))
        if attente := (attentes or {}).get(commande):
            noeuds += [const(f"t{k}", "i32", attente, 40, 120), node(f"T{k}", "time.wait", 100, 120)]
            fils.append(wire(300 + k, (f"t{k}", "out"), (f"T{k}", "ms")))
        cadres.append(cadre([change(commande)], noeuds, fils))
    cadres.append(cadre([change("niveau")], [node("cv", "num.to_f64", 100, 40), wr("wm", "mesure", 220, 44)], [wire(150, ("E", "value"), ("cv", "x")), wire(151, ("cv", "out"), ("wm", "in"))]))
    cadres.append(cadre([change("stop"), FERMEE], *fin(0)))
    return ([tourne([structure(cadres)], [])], [], [var(c, c, "bool", "in", False) for c in (*ordres, *(autres or {}))] + [STOP, *VARIABLES, *variables],
            FACE if elements is None else list(elements))


def seul(quoi, cible, variables=None, elements=None):
    """Un VI qui n'a qu'un nœud « Méthode »."""
    return [methode("M", 200, 40, quoi, cible)], [], [STOP, *VARIABLES] if variables is None else list(variables), FACE if elements is None else list(elements)


def analyse(tmp_path, nom="P"):
    """Ce que l'analyse du projet dit à l'éditeur."""
    with Server(workspace=str(tmp_path)) as srv:
        code, res = srv.post("/api/check", {"project": nom, "overrides": {}})
    assert code == 200, res
    return res


def appels(cpp):
    """Les méthodes que le C++ généré appelle, dans l'ordre."""
    return re.findall(r"flrt::(method_\w+\(.*\));", cpp)


# --- le banc des essais à l'écran, le même dans un navigateur (tests/test_ui_methodes.py) et dans une fenêtre de bureau
# (tests/test_vue_bureau.py) ---

LIGNES = [f"ligne {k}" for k in range(40)]
# Chaque commande donne un ordre quand elle change : la méthode, et l'élément qu'elle vise.
ORDRES_A_L_ECRAN = {"clavier": ("focus", "nom"), "panneau": ("focus", "reglages"), "onglets": ("focus", "feuillets"), "cache": ("focus", "loin"),
                    "bloque": ("focus", "bloquee"), "efface": ("clear", "onde"), "remet": ("reset", "reglages")}
VARIABLES_A_L_ECRAN = [
    *[var(c, c, "bool", "in", False) for c in (*ORDRES_A_L_ECRAN, "demande", "ferme", "tard", "leve", "repart")], var("rang", "rang", "i32", "in", 0),
    var("pas", "pas", "f64", "in", 0),
    var("nom", "nom", "string", "in", "banc"), var("consigne", "consigne", "f64", "in", 2.5), var("marche", "marche", "bool", "in", False), var("course", "course", "f64", "in", 1),
    var("loin", "loin", "f64", "in", 1), var("bloquee", "bloquee", "f64", "in", 1), var("notes", "notes", "string", "in", "\n".join(LIGNES)), STOP,
    var("journal", "journal", "string", "out", "\n".join(LIGNES)), var("liste", "liste", "string[]", "out", LIGNES), var("tableau", "tableau", "string[]", "out", LIGNES),
    var("onde", "onde", "f64", "out", 0), var("faits", "faits", "i32", "out", 0)]
DECORS = {"reglages", "feuillets"}
DEFILENT = ("journal", "notes", "liste", "tableau")


def banc_a_l_ecran(decor, autres=None):
    """Le VI des essais à l'écran, une boucle autour d'une structure d'événements : chaque commande d'ORDRES_A_L_ECRAN donne son
    ordre ; « demande » donne le clavier à « nom », puis pose une question ; « rang » montre cette ligne dans les quatre éléments
    qui défilent ; « pas » s'écrit dans « onde », le graphe ; « repart » y écrit, l'efface et y écrit encore, d'un seul trait ;
    « tard » donne le clavier à « nom » au bout d'une seconde et demie ; « leve » lève le grisé de « bloquee » et lui donne le
    clavier, d'un seul trait ; « ferme » ferme la fenêtre. decor : la clé sous laquelle ce VI vise un panneau (« decor » sur une
    face-avant, « element » dans une vue). autres : comme pour banc()."""
    def cible(nom):
        return {decor: nom} if nom in DECORS else {"var": nom}
    cadres = []
    for k, (commande, (quoi, nom)) in enumerate(ORDRES_A_L_ECRAN.items()):
        cadres.append(cadre([change(commande)], [methode(f"M{k}", 200, 40, quoi, cible(nom))], []))
    cadres += [
        cadre([change("demande")], [methode("Md", 40, 40, "focus", {"var": "nom"}), const("q", "string", "Continuer ?", 140, 100), node("dlg", "dialog.message", 240, 40)],
              [wire(110, ("q", "out"), ("dlg", "text"))]),
        cadre([change("rang")], [methode(f"L{k}", 200, 40 + 60 * k, "scroll", {"var": nom}) for k, nom in enumerate(DEFILENT)],
              [wire(120 + k, ("E", "value"), (f"L{k}", "line")) for k in range(len(DEFILENT))]),
        cadre([change("pas")], [wr("wo", "onde", 200, 40)], [wire(130, ("E", "value"), ("wo", "in"))]),
        cadre([change("tard")], [const("ms", "i32", 1500, 40, 40), node("at", "time.wait", 140, 40), methode("Mt", 260, 40, "focus", {"var": "nom"})], [wire(140, ("ms", "out"), ("at", "ms"))]),
        cadre([change("leve")], [a_la_suite("Sl", ([const("kl", "bool", False, 10, 40), prop("Pl", 90, 40, ["=dimmed"], {"var": "bloquee"})], [wire(170, ("kl", "out"), ("Pl", "=dimmed"))]),
                                            ([methode("Ml", 40, 40, "focus", {"var": "bloquee"})], []))], []),
        cadre([change("repart")], *repart("onde")),
        cadre([change("ferme")], [methode("Mf", 200, 40, "close", FENETRE)], []),
        *[cadre([change(commande)], noeuds, fils) for commande, (noeuds, fils) in (autres or {}).items()],
        cadre([change("stop"), FERMEE], *fin(0)),
    ]
    # Chaque tour compte : un essai qui attend l'absence d'un geste sait ainsi que l'ordre a été donné.
    tour = [rd("rf", "faits", 40, 300), node("inc", "num.inc", 140, 300), wr("wf", "faits", 240, 304)]
    E = structure(cadres)
    L = tourne([E, *[dict(n, x=n["x"], y=n["y"] + 60) for n in tour]], [wire(150, ("rf", "out"), ("inc", "x")), wire(151, ("inc", "out"), ("wf", "in"))])
    return [L], [], [*VARIABLES_A_L_ECRAN, *[var(c, c, "bool", "in", False) for c in autres or {}]]


# Ce que sa fenêtre montre, sur 640 × 530 : à gauche « nom », un panneau de trois réglages, des onglets dont le second cache
# « loin », un champ grisé, un autre pris à chaque frappe ; à droite, quatre éléments de quarante lignes et un graphe.
PLACES = [("nom", "text", {"x": 20, "y": 10, "w": 160}), ("consigne", "field", {"in": "reglages", "x": 10, "y": 10, "w": 160}), ("marche", "switch", {"in": "reglages", "x": 10, "y": 62}),
          ("course", "slider", {"in": "reglages", "x": 10, "y": 100, "w": 180, "min": 0, "max": 10, "step": 1}),
          ("loin", "field", {"in": "feuillets", "page": "deux", "x": 10, "y": 10, "w": 140}), ("bloquee", "field", {"x": 20, "y": 420, "w": 160, "dimmed": True}),
          ("pas", "field", {"x": 20, "y": 470, "w": 160, "when": "input"}),
          ("journal", "text", {"x": 260, "y": 10, "w": 160, "h": 130, "lines": 5}), ("notes", "text", {"x": 440, "y": 10, "w": 160, "h": 130, "lines": 5}),
          ("liste", "list", {"x": 260, "y": 160, "w": 160, "h": 130}), ("tableau", "table", {"x": 440, "y": 160, "w": 180, "h": 130}),
          ("onde", "chart", {"x": 260, "y": 310, "w": 340, "h": 170})]
CONTENEURS = [{"id": "reglages", "kind": "panel", "x": 20, "y": 70, "w": 210, "h": 180, "text": "Réglages"},
              {"id": "feuillets", "kind": "tabs", "x": 20, "y": 250, "w": 210, "h": 150, "pages": PAGES}]
SORTIES = ("journal", "liste", "tableau", "onde", "faits")
# … dans une vue web dessinée.
ELEMENTS_A_L_ECRAN = [*CONTENEURS, *[{"id": nom, "kind": forme, "var": nom, **({} if nom in SORTIES else {"role": "control"}), **place} for nom, forme, place in PLACES]]


# --- ce qui s'en enregistre --------------------------------------------------------------------------------------------------

def test_les_listes_des_methodes_sont_d_accord():
    """Les sept méthodes sont dans la table des éléments, dans l'ordre où l'éditeur les offre : leur nom, ce qu'elles font, à qui
    elles s'adressent — ce qui prend le clavier, ce qui montre une variable, la fenêtre, ou des formes et des décors de la
    table — et leurs entrées. Le runtime a une fonction pour chacune ; les deux pages et la fenêtre de bureau savent les ordres
    que le runtime leur donne."""
    table = json.loads(lit(ROOT, "resources", "ihm.elements.json"))
    methodes = table["methods"]
    assert {k: (m["name"], m["of"]) for k, m in methodes.items()} == METHODES and list(methodes) == list(METHODES)
    assert all(m["hint"].endswith(".") for m in methodes.values())
    assert {k: {e: (i["name"], i["type"], i["default"]) for e, i in m["inputs"].items()} for k, m in methodes.items() if "inputs" in m} == {"scroll": {"line": ("ligne", "int", -1)}}
    formes = {f for m in METHODES.values() for f in m[1]} - {"keyboard", "value", "window"}
    assert formes <= {*table["forms"], *table["decors"]}, formes
    runtime = lit(ROOT, "resources", "fl_panel.h")
    assert set(re.findall(r"^inline void method_(\w+)\(", runtime, re.M)) == set(METHODES)
    transport = lit(ROOT, "resources", "panel_transport.cpp")
    ordres = set(re.findall(r'fl::panel::order\(id, "(\w+)"', runtime)) | set(re.findall(r'give\(r, id, "(\w+)"', transport))
    assert ordres == {"focus", "scroll", "clear", "front"}
    for page in ("ihm.js", "vue.js"):          # une fenêtre passe devant dans la page qui la montre ; le reste se fait sur la feuille
        assert set(re.findall(r"c\.do [!=]== '(\w+)'", lit(ROOT, "web", "js", "sheet.js") + lit(ROOT, "web", "js", page))) == ordres, page
    bureau = lit(ROOT, "resources", "desktop_transport.cpp")
    assert set(re.findall(r'order\.method [!=]= "(\w+)"', bureau)) == ordres


def test_format_52_et_modele(tmp_path):
    """Un nœud « Méthode » de l'IHM est un nœud « ihmcall » : sa cible, comme celle d'un nœud « Propriétés », ou la fenêtre
    (« window ») ; sa méthode sous « method ». Le VI qui en a un passe au format 52, et seulement lui. À la lecture, la cible
    est la première dite, et la fenêtre passe après elles ; une méthode qui n'est pas un texte, ou vide, est écartée. Une
    méthode que l'outil ne connaît pas se garde : c'est l'analyse qui la refuse. Un format à venir ne se lit pas."""
    vrac = [node("A", "ihmcall", 40, 40, method="focus", var="nom", element="titre", window=True), node("B", "ihmcall", 40, 140, method=3, window="oui", decor=5),
            node("C", "ihmcall", 40, 240, window=True, method="close"), node("D", "ihmcall", 40, 340, var="", window=False, method=""),
            node("F", "ihmcall", 40, 440, window=True, method="sonner")]
    d = projet(tmp_path, {"Main": (vrac, [], [STOP, *VARIABLES]), "Sans": ([], [], [STOP])})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans"):
            code, lu = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, lu
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": lu})[0] == 200
        lu = srv.get("/api/vi?project=P&vi=Main")[1]
    assert [n.get("props", {}) for n in lu["diagram"]["nodes"]] == [{"method": "focus", "var": "nom"}, {}, {"window": True, "method": "close"}, {}, {"window": True, "method": "sonner"}]
    texte = {vi: lit(d, vi + ".vi.json") for vi in ("Main", "Sans")}
    assert json.loads(texte["Main"])["format"] == 52 and json.loads(texte["Sans"])["format"] < 46
    assert '      {"id": "A", "type": "ihmcall", "x": 40, "y": 40, "props": {"method": "focus", "var": "nom"}},\n' in texte["Main"], texte["Main"]
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 58, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 57 : un cadre web sans variable sur la face-avant
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out


# --- ce que l'analyse en dit ------------------------------------------------------------------------------------------------

def test_les_broches_du_noeud(tmp_path):
    """Les entrées du nœud sont celles de sa méthode : la ligne à montrer, un entier. Que rien ne la câble, elle vaut −1, la
    dernière ligne. Une autre méthode n'a pas de broche ; aucune n'a de sortie."""
    cibles = {"scroll": {"var": "journal"}, "clear": {"var": "mesure"}, "show": {"decor": "w1"}}
    autre = {"id": "w1", "kind": "popup", "name": "Reglage", "x": 700, "y": 40, "w": 240, "h": 120}
    projet(tmp_path, {"Main": ([methode(f"M{k}", 200, 40 + 80 * k, quoi, cibles.get(quoi, FENETRE if "window" in METHODES[quoi][1] else {"var": "nom"}))
                                for k, quoi in enumerate(METHODES)], [], [STOP, *VARIABLES], [*FACE, autre])})
    res = analyse(tmp_path)
    assert res["diagnostics"] == [], res["diagnostics"]
    assert res["vis"]["Main"]["pins"] == {"M3.line": "i32"}, res["vis"]["Main"]["pins"]


def test_ce_que_l_analyse_refuse(tmp_path):
    """Un nœud sans cible, avec ou sans méthode ; une variable, une variable globale, un décor que le VI ou le projet n'a pas ;
    un élément que la vue web dessinée du projet n'a pas ; un nœud sans méthode ; une méthode inconnue de la table ; celle d'un
    élément pour la fenêtre du programme."""
    viser = " Choisissez la cible de ce nœud dans sa fiche, ou supprimez-le."
    aucune = ("Ce nœud ne vise aucun élément de l'IHM : choisissez sa cible dans sa fiche — une variable que l'IHM montre, un élément de la vue web, un décor de la face-avant, "
              "un élément reçu sur un fil, la fenêtre.")
    cas = {
        "SansRien": (None, {}, aucune),
        "SansCible": ("focus", {}, aucune), "SansFenetre": ("close", {}, aucune),
        "Variable": ("focus", {"var": "v9"}, "Ce nœud vise une variable que le VI n'a pas, ou n'a plus (« v9 »)." + viser),
        "Globale": ("reset", {"global": "g9"}, "Ce nœud vise une variable globale que le projet n'a pas, ou n'a plus (« g9 »)." + viser),
        "Decor": ("focus", {"decor": "d9"}, "Le décor que vise ce nœud n'est pas, ou n'est plus, sur la face-avant de ce VI." + viser),
        "Element": ("focus", {"element": "fantome"}, "La vue web « principale » n'a pas, ou n'a plus, d'élément « fantome »." + viser + " Ou redonnez cet ID à l'élément, dans "
                                                     "l'éditeur de la vue."),
        "SansMethode": (None, {"var": "nom"}, "Ce nœud n'appelle aucune méthode : choisissez-en une dans sa fiche."),
        "FenetreNue": (None, FENETRE, "Ce nœud n'appelle aucune méthode : choisissez-en une dans sa fiche."),
        "Inconnue": ("sonner", {"var": "nom"}, "Ce nœud appelle une méthode que les éléments d'une IHM n'ont pas (« sonner »)." + CHOISIR),
        "Clavier": ("focus", FENETRE, "« Donner le clavier » est une méthode d'un élément de l'IHM, et ce nœud vise la fenêtre." + CHOISIR),
        "Ouvre": ("show", FENETRE, "« Ouvrir la fenêtre » est une méthode d'un élément de l'IHM, et ce nœud vise la fenêtre." + CHOISIR),
    }
    d = vue(projet(tmp_path, {"Main": ([], [], [STOP]), **{nom: seul(quoi, cible) for nom, (quoi, cible, _) in cas.items()}}),
            {"format": 2, "window": {"title": "Banc", "w": 640, "h": 480, "stop": "stop"}, "items": [{"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc"}]}, {})
    code, lignes = bilan(d)
    assert code == 1 and sorted(lignes) == sorted(f"erreur [{nom} / M] : {message}" for nom, (_, _, message) in cas.items()), lignes


def test_ce_que_l_analyse_signale(tmp_path):
    """Des avertissements, qui n'empêchent pas de construire : la variable que ni la face-avant du VI ni la vue web ne montrent,
    la variable globale qu'aucune IHM ne montre, l'élément d'une vue quand le projet n'en a pas ; la méthode qu'aucun des
    éléments visés n'a ; le texte d'une ligne dont on veut montrer une ligne — une liste, elle, défile toujours. Un nœud qui
    vise la fenêtre ne dit rien, IHM ou non : le même VI se lance aussi depuis sa face-avant. Dans son C++, un commentaire
    remplace l'appel de la méthode que sa cible n'a pas, ou dont la cible ne se voit pas."""
    rien = " Ce nœud ne fait rien."
    poser = " Posez la variable sur l'IHM, ou retirez ce nœud."
    autre = rien + " Choisissez une autre méthode, ou une autre cible."
    vis = {
        "Locale": ("focus", {"var": "onglet"}, "La face-avant de ce VI ne montre pas « onglet »." + rien + poser),
        "Globale": ("reset", {"global": "g1"}, "Aucune IHM ne montre la variable globale « seuil » : ni une face-avant, ni la vue web du projet." + rien + " Posez-la sur l'IHM, ou "
                                               "retirez ce nœud."),
        "Element": ("focus", {"element": "titre"}, "Ce nœud vise l'élément « titre » d'une vue web dessinée, et le projet n'en a pas : il ne fait rien. Choisissez une vue web pour "
                                                   "IHM dans les propriétés du projet, ou donnez une autre cible à ce nœud."),
        "Indicateur": ("focus", {"var": "moyenne"}, "« Donner le clavier » n'est pas une méthode de « moyenne » (un champ)." + autre),
        "PasUnGraphe": ("clear", {"var": "nom"}, "« Effacer le graphe » n'est pas une méthode de « nom » (un texte)." + autre),
        "Texte": ("reset", {"decor": "d3"}, "« Remettre à la valeur initiale » n'est pas une méthode du décor « Titre » (un décor de face-avant)." + autre),
        "PasUneFenetre": ("close", {"var": "nom"}, "« Fermer la fenêtre » n'est pas une méthode de « nom » (un texte)." + autre),
        "UneLigne": ("scroll", {"var": "nom"}, "Ce qui montre « nom » est un texte d'une ligne : il n'a rien à faire défiler." + rien + " Donnez-lui plusieurs lignes dans sa fiche."),
        "Journal": ("scroll", {"var": "journal"}, None),
        "Fenetre": ("close", FENETRE, None),
    }
    liste = seul("scroll", {"var": "valeurs"}, [STOP, var("valeurs", "valeurs", "string[]", "out", [])], [{"var": "valeurs", "style": "list", "x": 40, "y": 40}])
    d = globales(projet(tmp_path, {"Main": seul("front", FENETRE), "Liste": liste, **{nom: seul(quoi, cible) for nom, (quoi, cible, _) in vis.items()}}),
                 [{"id": "g1", "name": "seuil", "type": "f64"}])
    code, lignes = bilan(d)
    assert code == 0 and sorted(lignes) == sorted(f"avertissement [{nom} / M] : {message}" for nom, (_, _, message) in vis.items() if message), lignes
    faits = {}
    for nom in (*vis, "Liste"):
        assert cli("gen", d, "--face", nom)[0] == 0
        cpp = genere(d, f"face_{nom}.cpp")
        faits[nom] = appels(cpp) or ["// L'IHM de ce programme ne montre pas sa cible : rien à faire." in cpp]
    assert faits == {**{nom: [True] for nom in ("Locale", "Globale", "Element", "Indicateur", "PasUnGraphe", "Texte", "PasUneFenetre")}, "UneLigne": ['method_scroll("nom", -1)'],
                     "Journal": ['method_scroll("journal", -1)'], "Fenetre": ["method_close()"], "Liste": ['method_scroll("valeurs", -1)']}, faits


# La vue web du projet d'essai : les mêmes éléments, nommés ; « absente » n'est la variable de rien.
DESSIN = {"format": 9, "window": {"title": "Banc", "w": 640, "h": 480, "stop": "stop"}, "items": [
    {"id": "champ", "kind": "text", "var": "nom", "role": "control", "x": 20, "y": 20}, {"id": "Journal", "kind": "text", "var": "journal", "x": 20, "y": 80, "lines": 4},
    {"id": "courbe", "kind": "chart", "var": "mesure", "x": 300, "y": 20, "more": ["moyenne"]},
    {"id": "Reglages", "kind": "panel", "x": 20, "y": 200, "w": 240, "h": 200}, {"id": "Feuillets", "kind": "tabs", "in": "Reglages", "x": 10, "y": 60, "w": 200, "h": 120,
                                                                                 "pages": PAGES, "var": "onglet"},
    {"id": "reglette", "kind": "slider", "var": "niveau", "role": "control", "in": "Reglages", "x": 10, "y": 10}, {"id": "bascule", "kind": "switch", "var": "mode", "role": "control",
                                                                                                                      "in": "Feuillets", "page": "deux", "x": 10, "y": 10},
    {"id": "arret", "kind": "button", "var": "stop", "role": "control", "x": 300, "y": 400}, {"id": "titre", "kind": "label", "x": 20, "y": 0, "text": "Banc"}]}


def test_ce_que_l_analyse_dit_a_l_editeur(tmp_path):
    """Pour offrir les méthodes d'une cible, l'éditeur les reçoit avec l'analyse, dans l'ordre de la table : par VI, celles de
    chaque variable et de chaque décor de sa face-avant (« #d1 »), celles de la vue web pour le VI principal ; pour le projet,
    celles de chaque variable globale et de chaque élément de la vue. Ce qui n'en a pas n'y est pas : un texte de décor, une
    variable que rien ne montre. Un journal, que le diagramme écrit, ne prend pas le clavier ; un graphe, si. Une variable
    globale que deux faces-avant montrent, l'une en commande, l'autre en indicateur, a les méthodes de l'une et de l'autre."""
    d = globales(vue(projet(tmp_path, {"Main": seul("front", FENETRE, elements=[{"global": "g1", "x": 40, "y": 40}]),
                                       "Face": seul("front", FENETRE, elements=[*FACE, {"global": "g1", "role": "control", "x": 9, "y": 500}])}),
                     DESSIN, {}), [{"id": "g1", "name": "seuil", "type": "f64"}])
    assert bilan(d) == (0, []), bilan(d)
    res = analyse(tmp_path)
    champ, journal, courbe, tient = ["focus", "reset", "scroll"], ["reset", "scroll"], ["focus", "reset", "clear"], ["focus", "reset"]
    assert res["vis"]["Face"]["ihm"]["methods"] == {"nom": champ, "journal": journal, "mesure": courbe, "moyenne": ["reset"], "niveau": tient, "mode": tient, "stop": tient,
                                                    "#d1": tient, "#d2": tient}, res["vis"]["Face"]["ihm"]["methods"]
    assert res["vis"]["Main"]["ihm"]["methods"]["nom"] == champ and res["vis"]["Main"]["ihm"]["methods"]["mesure"] == courbe
    assert res["ihm"]["methods"] == {"g1": tient, "#champ": champ, "#Journal": journal, "#courbe": courbe, "#Reglages": tient, "#Feuillets": tient, "#reglette": tient, "#bascule": tient,
                                     "#arret": tient}, res["ihm"]["methods"]


def test_une_globale_visee_ne_se_retire_pas(tmp_path):
    """Un nœud « Méthode » qui vise une variable globale, un élément de la vue web s'en sert, comme un nœud « Propriétés » :
    l'analyse dit quels VI les visent, sans compter la variable lue ni écrite. Tant qu'un VI enregistré la vise, le projet
    refuse de la retirer."""
    variables = [{"id": "g1", "name": "seuil", "type": "f64"}, {"id": "g2", "name": "libre", "type": "f64"}]
    d = globales(vue(projet(tmp_path, {"Main": seul("reset", {"global": "g1"}), "Autre": seul("focus", {"element": "champ"})}), DESSIN, {}), variables)
    assert bilan(d)[0] == 0
    with Server(workspace=str(tmp_path)) as srv:
        res = srv.post("/api/check", {"project": "P", "overrides": {}})[1]
        assert res["globals"]["g1"]["aimed"] == ["Main"] and (res["globals"]["g1"]["reads"], res["globals"]["g1"]["writes"]) == (0, 0) and "aimed" not in res["globals"]["g2"]
        assert {e["id"]: e["aimed"] for e in res["ihm"]["elements"] if "aimed" in e} == {"champ": ["Autre"]}
        refus = srv.post("/api/project/globals", {"project": "P", "globals": variables[1:]})
        assert refus == (400, {"error": "La variable globale « seuil » est encore utilisée par le VI « Main »."}), refus
        assert srv.post("/api/project/globals", {"project": "P", "globals": variables[:1]})[0] == 200


# --- le C++ généré ----------------------------------------------------------------------------------------------------------

ORDRES = {"a1": ("focus", {"var": "nom"}), "a2": ("scroll", {"var": "journal"}, 3), "a3": ("scroll", {"var": "journal"}), "a4": ("clear", {"var": "mesure"}),
          "a5": ("reset", {"var": "niveau"}), "a6": ("reset", {"decor": "d1"}), "a7": ("reset", {"decor": "d2"}), "a8": ("reset", FENETRE), "a9": ("front", FENETRE),
          "b1": ("close", FENETRE), "b2": ("focus", {"decor": "d1"}), "b3": ("reset", {"var": "mesure"})}


def test_le_code_d_un_vi_execute_seul(tmp_path):
    """Exécuté depuis sa face-avant, le VI appelle une méthode du runtime par nœud : sa cible nommée comme dans l'état (« nom »,
    « #d1 »), ses entrées. Un graphe s'efface avec toutes les variables qu'il trace. Remettre à la valeur initiale vaut pour
    la variable visée ; d'un panneau, pour les commandes de ce qu'il contient, à toute profondeur ; de la fenêtre, pour toutes
    celles qu'elle montre. Celle qui suit l'onglet montré n'en est pas : aucun élément ne la montre. Le même VI, dans un
    programme sans IHM, n'appelle rien : une ligne câblée est quand même évaluée. Le tout se compile sans avertissement."""
    d = projet(tmp_path, {"Main": banc(ORDRES)})
    assert bilan(d) == (0, []), bilan(d)
    assert cli("gen", d, "--face", "Main")[0] == 0
    cpp = genere(d, "face_Main.cpp")
    toutes = ", ".join(f'"{c}"' for c in sorted([*ORDRES, "mode", "niveau", "nom", "stop"]))
    assert appels(cpp) == ['method_focus("nom")', 'method_scroll("journal", 3)', 'method_scroll("journal", -1)', 'method_clear("mesure", {"mesure", "moyenne"})',
                           'method_reset({"niveau"})', 'method_reset({"mode", "niveau"})', 'method_reset({"mode"})', 'method_reset({' + toutes + "})", "method_front()", "method_close()",
                           'method_focus("#d1")', 'method_reset({"mesure"})'], appels(cpp)
    for titre in ("// Méthode « Donner le clavier » de « nom » [M0]", "// Méthode « Remettre à la valeur initiale » du décor « Reglages » [M5]", "// Méthode « Fermer la fenêtre » de la fenêtre [M9]"):
        assert titre in cpp, cpp
    strict(d, only=("face_Main.cpp", "face_Main_main.cpp"))
    # Sans IHM : rien ne voyage.
    assert cli("gen", d)[0] == 0
    cpp = genere(d, "vi_Main.cpp")
    assert appels(cpp) == [] and "fl_panel.h" not in cpp and "(void)(3);" in cpp, cpp
    assert cpp.count("// L'IHM de ce programme ne montre pas sa cible : rien à faire.\n") == 9 and cpp.count("// Ce programme n'a pas d'IHM : rien à faire.\n") == 3, cpp
    strict(d, only=("vi_Main.cpp", "main.cpp"))


def test_le_code_dans_une_vue_web(tmp_path):
    """Dans une vue web dessinée, un élément se vise aussi par son ID : ce qu'il montre se remet, ce que contient un panneau
    aussi. La méthode vaut pour tous les éléments qui montrent la variable visée. Une page que l'utilisateur a écrite ne dit
    pas ce qu'elle montre : remettre la fenêtre à sa valeur initiale vaut pour toutes les commandes liées, sauf celle qui
    dit l'écran. Un panneau sans commande n'a rien à remettre."""
    ordres = {"a1": ("focus", {"element": "champ"}), "a2": ("scroll", {"element": "Journal"}, 0), "a3": ("clear", {"element": "courbe"}), "a4": ("reset", {"element": "Reglages"}),
              "a5": ("reset", FENETRE), "a6": ("reset", {"element": "reglette"}), "a7": ("reset", {"element": "Vide"})}
    dessin = {**DESSIN, "items": [*DESSIN["items"], {"id": "Vide", "kind": "panel", "x": 300, "y": 300, "w": 90, "h": 60},
                                  {"id": "encore", "kind": "field", "var": "niveau", "role": "control", "x": 440, "y": 300}]}     # « niveau » une seconde fois : une fois dans les listes
    d = vue(projet(tmp_path, {"Main": banc(ordres, elements=[])}), dessin, {})
    assert bilan(d) == (0, []), bilan(d)
    assert cli("gen", d)[0] == 0
    cpp = genere(d, "face_Main.cpp")
    assert appels(cpp) == ['method_focus("#champ")', 'method_scroll("#Journal", 0)', 'method_clear("#courbe", {"mesure", "moyenne"})', 'method_reset({"niveau", "mode"})',
                           'method_reset({"nom", "niveau", "mode", "stop"})', 'method_reset({"niveau"})'], appels(cpp)
    assert "// Aucune commande ne s'y trouve : rien à remettre.\n" in cpp
    strict(d, only=("face_Main.cpp",))
    page = {"format": 3, "window": {"title": "Banc", "w": 640, "h": 480, "stop": "stop"}, "page": "index.html",
            "vars": [{"var": "nom"}, {"var": "journal"}, {"var": "niveau"}]}
    main = seul("reset", FENETRE, variables=[STOP, *VARIABLES], elements=[])
    d = vue(projet(tmp_path, {"Main": main}, nom="Libre"), page)
    assert bilan(d)[0] == 0, bilan(d)
    assert cli("gen", d)[0] == 0
    assert appels(genere(d, "face_Main.cpp")) == ['method_reset({"mode", "niveau", "nom", "stop"})'], genere(d, "face_Main.cpp")
    page["window"]["screen"] = "nom"
    page["screens"] = [{"id": "banc", "title": "Banc"}, {"id": "suite", "title": "Suite"}]
    d = vue(projet(tmp_path, {"Main": main}, nom="Ecrans"), page)
    assert bilan(d)[0] == 0 and cli("gen", d)[0] == 0, bilan(d)
    assert appels(genere(d, "face_Main.cpp")) == ['method_reset({"mode", "niveau", "stop"})'], genere(d, "face_Main.cpp")


# --- le programme qui tourne ------------------------------------------------------------------------------------------------

TRACES = {"mesure": 16, "moyenne": 16}   # ce que la page garde des écritures d'un graphe déroulant : elle le dit en arrivant


def ordres_de(e):
    """Ce que le dernier état dit faire aux éléments, sans l'instant d'un graphe effacé."""
    return [{k: v for k, v in o.items() if k != "t"} for o in e.etat().get("calls", [])]


def attend_ordre(e, delai=10):
    """Relit l'état jusqu'à ce qu'il porte un ordre, et rend ceux qu'il porte."""
    limite = time.time() + delai
    while time.time() < limite:
        if o := ordres_de(e):
            return o
    raise AssertionError("aucun ordre")


def joue(e, regle, valeurs):
    """Le déroulé commun à chaque IHM : regle(commande, valeur) règle une commande, valeurs() rend ce que la fenêtre sait."""
    assert "calls" not in e.etat(since=0)
    # Un ordre part avec l'état qui suit, une fois ; la page qui arrive ensuite ne le reçoit pas.
    regle("a1", True)
    assert attend_ordre(e) == [{"id": "nom", "do": "focus"}]
    assert "calls" not in e.etat() and "calls" not in e.etat(since=0)
    regle("a2", True)
    assert attend_ordre(e) == [{"id": "journal", "do": "scroll", "line": 3}]
    regle("a3", True)
    assert attend_ordre(e) == [{"id": "journal", "do": "scroll", "line": -1}]
    # Une commande que l'utilisateur a réglée reprend sa valeur initiale ; celles du panneau, sans toucher aux autres.
    regle("nom", "essai")
    regle("niveau", 42)
    regle("mode", True)
    e.attend(lambda _: valeurs().get("niveau") == 42 and valeurs().get("mode") is True and valeurs().get("mesure") == 42)
    # Le graphe s'efface : le rang de la prochaine écriture de chacune des variables qu'il trace. « mesure » a sa valeur
    # initiale, puis 42 ; « moyenne », que rien n'écrit, sa valeur initiale.
    regle("a4", True)
    assert attend_ordre(e) == [{"id": "mesure", "do": "clear", "trails": {"mesure": 2, "moyenne": 1}}]
    regle("a5", True)
    e.attend(lambda _: valeurs().get("niveau") == 7)
    assert valeurs()["mode"] is True and valeurs()["mesure"] == 42       # l'écriture du diagramme n'est pas un geste : « niveau » n'a pas « changé »
    regle("a6", True)
    e.attend(lambda _: valeurs().get("mode") is False)
    assert valeurs()["nom"] == "essai"
    regle("b3", True)
    e.attend(lambda _: valeurs().get("mesure") == 0)
    # Toutes les commandes de la fenêtre, celles des ordres eux-mêmes.
    regle("a8", True)
    e.attend(lambda _: valeurs().get("nom") == "banc" and valeurs().get("a8") is False and valeurs().get("a1") is False)


def test_sur_la_face_avant_d_un_vi_execute_seul(tmp_path):
    """Un VI exécuté depuis sa face-avant, comme le fait l'éditeur : chaque ordre arrive à la page avec l'état qui suit, une
    fois ; les commandes reprennent leur valeur initiale, sans événement. Mettre au premier plan n'y fait rien : l'éditeur n'a
    pas de fenêtre pour lui. « Fermer la fenêtre » finit le programme, comme une fenêtre qui se ferme."""
    d = projet(tmp_path, {"Main": banc(ORDRES)})
    e = lance_seul(d, "Main", traced=TRACES)
    try:
        def regle(ident, valeur):
            assert e.regle(ident, valeur) == OUI, (ident, valeur)
        joue(e, regle, lambda: e.values)
        regle("a9", True)
        e.attend(lambda v: v.get("a9") is True)
        regle("b1", True)
        valeurs, code, _, err = fini(e)
        assert code == 0 and err == "", err
        assert valeurs["stop"] is False                                  # la face-avant n'a pas de commande d'arrêt : la structure a reçu « fenêtre fermée »
    finally:
        if e.p.poll() is None:
            e.p.kill()


def test_dans_le_programme_a_face_avant(tmp_path, lance):
    """Le programme dont l'IHM est la face-avant de son VI principal : le même déroulé, dans sa fenêtre. « Fermer la fenêtre »
    le dit à la page, qui s'en va : la commande d'arrêt passe à vrai, le diagramme finit, et le programme avec lui."""
    d = avec_ihm(projet(tmp_path, {"Main": banc(ORDRES)}), IHM)
    construit(d)
    i = lance(programme(d), env=VITE, traced=TRACES)

    def regle(ident, valeur):
        assert i.regle(ident, valeur) == (200, OUI), (ident, valeur)
    joue(i, regle, lambda: i.valeurs)
    regle("b1", True)
    i.attend(lambda p: p.dernier.get("closing") is True)
    assert i.dernier["done"] is False and i.p.poll() is None              # il attend que la page se ferme
    i.au_revoir()
    assert i.sortie() == 0, i.erreurs
    assert i.sorties == ["journal = un", "deux", "moyenne = 0"], i.sorties   # ce qu'un graphe montre ne se réécrit pas dans la console


def test_une_commande_que_rien_ne_lit_se_remet_aussi(tmp_path, lance):
    """Deux variables locales posées en commandes, que le diagramme ne lit ni n'écrit : l'utilisateur les règle, donc une méthode
    les remet. L'une est visée ; l'autre, un sous-VI la remet avec toute la fenêtre. Dans un projet où aucune méthode ne la
    remet, celle-ci n'est pas dans le programme, comme avant ; une méthode qu'elle n'a pas n'y change rien."""
    locales = [var("reglage", "réglage", "i32", "local", 5), var("choix", "choix", "string", "local", "aucun")]
    face = [{"var": "reglage", "x": 300, "y": 40, "role": "control"}, {"var": "choix", "x": 300, "y": 120, "role": "control"}]

    def main(*cadres):
        return [tourne([structure([*cadres, cadre([change("stop"), FERMEE], *fin(0))])], [])], [], [STOP, var("un", "un", "bool", "in", False), var("tout", "tout", "bool", "in", False), *locales], face
    un = cadre([change("un")], [methode("M1", 200, 40, "reset", {"var": "reglage"})])
    tout = cadre([change("tout")], [node("s", "subvi", 200, 40, vi="Remettre")])
    d = avec_ihm(projet(tmp_path, {"Main": main(un, tout), "Remettre": ([methode("M", 40, 40, "reset", FENETRE)], [], [])}), IHM)
    construit(d)
    cpp = genere(d, "face_Main.cpp")
    assert 'flrt::Control<int32_t> reglage("reglage", "réglage", 5);' in cpp and 'flrt::Control<std::string> choix("choix", "choix", std::string("aucun"));' in cpp, cpp
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: "choix" in p.valeurs)                       # une variable locale naît avec son VI
    for commande, reste in (("un", "loin"), ("tout", "aucun")):
        assert i.regle("reglage", 42) == (200, OUI) and i.regle("choix", "loin") == (200, OUI)
        i.attend(lambda p: p.valeurs["reglage"] == 42 and p.valeurs["choix"] == "loin")
        assert i.regle(commande, True) == (200, OUI)
        i.attend(lambda p, reste=reste: p.valeurs["reglage"] == 5 and p.valeurs["choix"] == reste)
    # Sans la méthode qui la viserait : le programme ne la connaît pas.
    vain = cadre([change("tout")], [methode("M2", 200, 40, "clear", {"var": "choix"})])
    assert cli("gen", avec_ihm(projet(tmp_path / "autre", {"Main": main(un, vain)}), IHM))[0] == 0
    cpp = genere(str(tmp_path / "autre" / "P"), "face_Main.cpp")
    assert "reglage(" in cpp and "choix(" not in cpp, cpp


def test_sans_ihm(tmp_path):
    """Le même projet, construit sans IHM : ses nœuds ne font rien, « Fermer la fenêtre » non plus. La structure reçoit
    « fenêtre fermée » à sa première attente, et le programme finit."""
    d = avec_ihm(projet(tmp_path, {"Main": banc(ORDRES)}), IHM)
    construit(d, "--sans-ihm")
    r = subprocess.run([programme(d)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == "", (r.returncode, r.stderr)


def test_depuis_un_sous_vi(tmp_path, lance):
    """Un sous-VI vise la fenêtre du programme, une variable globale que l'IHM montre : la méthode vaut pour l'IHM du
    programme. Une variable à lui ne s'y voit pas : rien ne voyage, eût-elle l'identifiant d'une variable du VI principal, que
    l'IHM montre. Son source inclut alors fl_panel.h."""
    ranger = ([methode("M1", 40, 40, "reset", {"global": "g1"}), methode("M2", 40, 140, "focus", {"global": "g1"}), methode("M3", 40, 240, "focus", {"var": "go"}),
               methode("M4", 40, 340, "close", FENETRE)], [], [var("go", "x", "f64", "in", 0)], [{"var": "go", "x": 40, "y": 40}])
    main = ([tourne([structure([cadre([change("go")], [node("s", "subvi", 100, 40, vi="Ranger")]), cadre([change("stop"), FERMEE], *fin(0))])], [])], [],
            [STOP, var("go", "go", "bool", "in", False)], [{"global": "g1", "role": "control", "x": 300, "y": 40}])
    d = globales(projet(tmp_path, {"Main": main, "Ranger": ranger}), [{"id": "g1", "name": "seuil", "type": "f64", "default": 2.5}])
    avec_ihm(d, {**IHM, "stop": "stop"})
    assert bilan(d) == (0, []), bilan(d)
    construit(d)
    cpp = genere(d, "vi_Ranger.cpp")
    assert '#include "fl_runtime.h"\n#include "fl_panel.h"\n' in cpp and appels(cpp) == ['method_reset({"g1"})', 'method_focus("g1")', "method_close()"], cpp
    i = lance(programme(d), env=VITE)
    assert i.regle("g1", 9) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("g1") == 9)
    assert i.regle("go", True) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("g1") == 2.5 and p.dernier.get("closing") is True)
    i.au_revoir()
    assert i.sortie() == 0, i.erreurs


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoMethodes, un banc d'essai et son carnet, dont la face-avant est l'IHM du programme. Une remarque réglée s'ajoute au
    carnet, qui montre sa dernière ligne ; le champ redevient vide sans qu'une remarque vide ne s'ajoute, et reprend le
    clavier. « Nouvel essai » efface le graphe et rend à l'amplitude sa valeur initiale. « Quitter » ferme la fenêtre, comme sa
    croix. Sans IHM, le même projet est un programme de console, qui finit aussitôt."""
    d = str(tmp_path / "DemoMethodes")
    shutil.copytree(EXEMPLE, d)
    assert bilan(d) == (0, []), bilan(d)
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    assert vi["format"] == 52 and [n["props"]["method"] for n in noeuds_de(vi["diagram"]) if n["type"] == "ihmcall"] == ["scroll", "reset", "focus", "clear", "reset", "close", "front"]
    construit(d)
    i = lance(programme(d), env=VITE, traced={"v6": 200})
    for k, remarque in enumerate(("premier essai", "ça chauffe")):
        assert i.regle("v1", remarque) == (200, OUI)
        assert attend_ordre(i) == [{"id": "v7", "do": "scroll", "line": -1}, {"id": "v1", "do": "focus"}]
        i.attend(lambda p: p.valeurs["v1"] == "" and p.valeurs["v7"].endswith(remarque + "\n"))
    assert i.regle("v2", 2.5) == (200, OUI)
    i.attend(lambda p: p.valeurs["v2"] == 2.5 and abs(p.valeurs["v6"]) > 1.1)                       # vingt mesures par seconde, sur un sinus de 2,5 V
    arme = lambda ident: i.demande("POST", f"/set?t={i.jeton}", {"id": ident, "value": True, "latch": True})[1]["ok"]                        # noqa: E731 — un bouton armé
    assert arme("v3") is True
    (efface,) = attend_ordre(i)
    assert (efface["id"], efface["do"], list(efface["trails"])) == ("v6", "clear", ["v6"]) and efface["trails"]["v6"] > 1, efface
    i.attend(lambda p: p.valeurs["v2"] == 1)
    assert i.valeurs["v7"] == "premier essai\nça chauffe\n", i.valeurs["v7"]                        # aucune remarque vide n'est venue
    assert arme("v4") is True and arme("v5") is True
    i.attend(lambda p: p.dernier.get("closing") is True)
    assert i.au_revoir() == (200, {"ok": True}) and i.sortie() == 0, i.erreurs
    code, out = cli("run", d, "--sans-ihm")
    assert code == 0 and out.splitlines()[-2:] == ["carnet = ", "mesure = 0"], out


def noeuds_de(diagramme):
    """Les nœuds d'un diagramme, ceux de ses structures compris, dans l'ordre du fichier."""
    for n in diagramme["nodes"]:
        yield n
        for cadre_ in n.get("frames", []):
            yield from noeuds_de(cadre_)
