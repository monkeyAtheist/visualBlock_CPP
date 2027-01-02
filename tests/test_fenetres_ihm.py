"""Plusieurs fenêtres dans l'IHM d'un programme, à la façon des panels de LabWindows/CVI (format 56 des VI, format 12 des vues),
dans le cœur et dans le programme : une fenêtre est un décor (« popup ») qui en contient d'autres, s'affiche dans celle dont elle
dépend (« parent ») ou à part, et que le programme ouvre et ferme. Ce qui s'en enregistre et le format qui monte alors ; ce que
l'outil met au propre, écarte ou signale ; ce que la page reçoit ; le C++ généré, sans avertissement ; et le programme qui tourne :
qui est ouvert, ce que ferme une fenêtre qu'on ferme, les gestes, les ordres, un VI de rappel.

Les fenêtres à l'écran, dans la page : tests/test_ui_fenetres.py, qui prend ici son banc ; dans des fenêtres de bureau :
tests/test_vue_bureau_fenetres.py ; dans l'éditeur : tests/test_ui_fenetres_editeur.py.

    python3 -m pytest tests/test_fenetres_ihm.py
"""
import json
import os
import re
import shutil
import subprocess

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_evenements import FERMEE, STOP, cadre, change, structure, tourne
from test_face_avant import genere, projet
from test_gestes import PRIS, annonce, bilan, fin, geste
from test_ihm import OUI, avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_methodes import FENETRE, analyse, appels, methode, ordres_de
from test_proprietes import prop
from test_rappels import execute
from test_variables import const, rd, var, wr
from test_vue_web import lit, verifie, vue, vue_json

VUE = "L'IHM « principale »"
MODELE = "ihm/principale/vue.ihm.json"
EXEMPLE = os.path.join(ROOT, "examples", "DemoVueFenetres")

# --- le banc des essais à l'écran, le même dans un navigateur (tests/test_ui_fenetres.py) et dans des fenêtres de bureau
# (tests/test_vue_bureau_fenetres.py) ---

# Ses fenêtres, et celle dont chacune dépend. « Reglages » et « Question », une modale, s'affichent dans celle du programme ;
# « Detail », dans « Reglages ». « Journal », ouverte au départ, et « Outils » n'en dépendent pas ; « Loupe » est dans « Outils ».
FENETRES = [
    {"id": "Reglages", "kind": "popup", "x": 20, "y": 420, "w": 280, "h": 160, "text": "Réglages", "parent": "!main", "at": [40, 60]},
    {"id": "Detail", "kind": "popup", "x": 340, "y": 420, "w": 160, "h": 90, "text": "Détail", "parent": "Reglages", "at": [100, 30], "resizable": False},
    {"id": "Question", "kind": "popup", "x": 520, "y": 420, "w": 200, "h": 90, "parent": "!main", "modal": True},
    {"id": "Journal", "kind": "popup", "x": 20, "y": 640, "w": 360, "h": 200, "text": "Journal", "shown": True},
    {"id": "Outils", "kind": "popup", "x": 420, "y": 640, "w": 320, "h": 220, "text": "Outils", "at": [700, 80]},
    {"id": "Loupe", "kind": "popup", "x": 760, "y": 640, "w": 150, "h": 80, "text": "Loupe", "parent": "Outils", "closable": False, "movable": False},
]
# Ce que chacune montre : (sa variable, sa forme, sa place). « texte » : ce que le diagramme note des gestes, une ligne chacun.
PLACES = [("niveau", "field", {"x": 20, "y": 44, "w": 120}), ("nom", "text", {"in": "Reglages", "x": 10, "y": 10, "w": 160}), ("marche", "switch", {"in": "Reglages", "x": 10, "y": 66}),
          ("seuil", "field", {"in": "Detail", "x": 10, "y": 6, "w": 110}), ("reponse", "text", {"in": "Question", "x": 10, "y": 10, "w": 150}),
          ("texte", "text", {"in": "Journal", "x": 10, "y": 10, "w": 330, "h": 120, "lines": 5}), ("mode", "switch", {"in": "Journal", "x": 10, "y": 150}),
          ("onde", "chart", {"in": "Outils", "x": 10, "y": 10, "w": 300, "h": 180}), ("grossi", "field", {"in": "Loupe", "x": 10, "y": 6, "w": 110})]
# Chaque commande donne un ordre quand elle change : la méthode, et la fenêtre qu'elle vise.
ORDRES = {"montre": ("show", "Reglages"), "detaille": ("show", "Detail"), "demande": ("show", "Question"), "journalise": ("show", "Journal"), "equipe": ("show", "Outils"),
          "grossit": ("show", "Loupe"), "replie": ("close", "Reglages"), "repond": ("close", "Question"), "referme": ("close", "Journal"), "devant": ("front", "Journal"),
          "avance": ("front", "Reglages")}
AUTRES = ["ecrit", "place", "lit", "avertit", "clavier", "efface", "ferme"]
LUES = ["Reglages", "Detail", "Journal"]
VARIABLES = [
    *[var(c, c, "bool", "in", False) for c in (*ORDRES, *AUTRES)], STOP, var("pas", "pas", "f64", "in", 0),
    var("niveau", "niveau", "i32", "in", 7), var("nom", "nom", "string", "in", "banc"), var("marche", "marche", "bool", "in", False), var("seuil", "seuil", "f64", "in", 2.5),
    var("reponse", "reponse", "string", "in", ""), var("mode", "mode", "bool", "in", False), var("grossi", "grossi", "i32", "in", 1), var("onde", "onde", "f64", "out", 0),
    var("texte", "texte", "string", "out", ""), var("faits", "faits", "i32", "out", 0), *[var("o" + nom, "o" + nom, "bool", "out", False) for nom in LUES]]
# Les gestes que le diagramme note : l'événement, et la fenêtre où il se fait ; « None » : celle du programme.
ATTENDUS = [*[("shut", f["id"]) for f in FENETRES if f.get("closable", True)], ("focus", "Reglages"), ("blur", "Reglages"), ("focus", "Journal"), ("blur", "Journal"),
            ("click", "Detail"), ("click", "Journal"), ("key", "Question"), ("click", None), ("key", None)]


def banc(decor):
    """Le VI des essais à l'écran, une boucle autour d'une structure d'événements : chaque commande d'ORDRES donne son ordre ;
    « ecrit » écrit la propriété « Ouverte » du journal ; « place », la place, la taille et le titre des réglages ; « lit » lit si
    les réglages, leur détail et le journal sont ouverts, dans « oReglages », « oDetail » et « oJournal » ; « avertit » pose une question ;
    « clavier » le donne à « nom », dans les réglages ; « pas » s'écrit dans « onde », le graphe, qu'« efface » efface ; « ferme » ferme
    la fenêtre du programme. Chaque geste attendu (ATTENDUS) ajoute sa ligne à « texte » : son nom, sa source. decor : la clé sous laquelle ce VI
    vise une fenêtre (« decor » sur une face-avant, « element » dans une vue)."""
    cadres = [cadre([change(commande)], [methode(f"M{k}", 200, 40, quoi, {decor: nom})], []) for k, (commande, (quoi, nom)) in enumerate(ORDRES.items())]
    neuves = {"x": 120, "y": 30, "w": 240, "h": 130, "text": "Réglages du banc"}
    cadres += [
        cadre([change("ecrit")], [prop("Pe", 200, 40, ["=shown"], {decor: "Journal"})], [wire(200, ("E", "value"), ("Pe", "=shown"))]),
        cadre([change("place")], [*[const(f"c{k}", "string" if cle == "text" else "i32", v, 10, 30 + 34 * j) for j, (cle, v) in enumerate(neuves.items()) for k in [cle]],
                                  prop("Pp", 200, 40, ["=" + cle for cle in neuves], {decor: "Reglages"})], [wire(210 + j, (f"c{cle}", "out"), ("Pp", "=" + cle)) for j, cle in enumerate(neuves)]),
        cadre([change("lit")], [x for j, nom in enumerate(LUES) for x in (prop(f"L{j}", 40, 20 + 60 * j, ["shown"], {decor: nom}), wr(f"wl{j}", "o" + nom, 220, 24 + 60 * j))],
              [wire(220 + j, (f"L{j}", "shown"), (f"wl{j}", "in")) for j in range(len(LUES))]),
        cadre([change("avertit")], [const("q", "string", "Continuer ?", 40, 40), node("dlg", "dialog.message", 200, 40)], [wire(240, ("q", "out"), ("dlg", "text"))]),
        cadre([change("clavier")], [methode("Mc", 200, 40, "focus", {"var": "nom"})], []),
        cadre([change("pas")], [wr("wo", "onde", 200, 40)], [wire(250, ("E", "value"), ("wo", "in"))]),
        cadre([change("efface")], [methode("Mx", 200, 40, "clear", {"var": "onde"})], []),
        cadre([change("ferme")], [methode("Mf", 200, 40, "close", FENETRE)], []),
        cadre([geste(sorte, **({decor: nom} if nom else {})) for sorte, nom in ATTENDUS],
              [rd("rx", "texte", 10, 20), node("x1", "str.concat", 100, 20), const("barre", "string", "|", 10, 160), node("x2", "str.concat", 180, 20), node("x3", "str.concat", 250, 20),
               const("ligne", "string", "\n", 180, 160), node("x4", "str.concat", 300, 60), wr("wx", "texte", 330, 160)],
              [wire(260, ("rx", "out"), ("x1", "a")), wire(261, ("E", "what"), ("x1", "b")), wire(262, ("x1", "out"), ("x2", "a")), wire(263, ("barre", "out"), ("x2", "b")),
               wire(264, ("x2", "out"), ("x3", "a")), wire(265, ("E", "source"), ("x3", "b")), wire(266, ("x3", "out"), ("x4", "a")), wire(267, ("ligne", "out"), ("x4", "b")),
               wire(268, ("x4", "out"), ("wx", "in"))]),
        cadre([change("stop"), FERMEE], [const("vrai", "bool", True, 100, 40)], [wire(270, ("vrai", "out"), ("E", "t1"))]),
    ]
    # Chaque tour compte : un essai qui attend l'absence d'un geste sait ainsi que l'ordre a été donné.
    tour = [rd("rt", "faits", 40, 360), node("inc", "num.inc", 140, 360), wr("wt", "faits", 240, 364)]
    return [tourne([structure(cadres), *tour], [wire(150, ("rt", "out"), ("inc", "x")), wire(151, ("inc", "out"), ("wt", "in"))])], [], VARIABLES


# Ce que montre la fenêtre du programme : sur une vue, de quoi ouvrir et fermer ses fenêtres sans le diagramme.
ZONE = {"x": 0, "y": 0, "w": 560, "h": 360}
BOUTONS = [{"id": "Barre", "kind": "menu", "x": 0, "y": 0, "w": 560, "h": 30, "dock": "top", "menus": [
    {"id": "fenetres", "title": "Fenêtres", "items": [{"id": "outils", "title": "Outils", "to": "#Outils"}, {"id": "perdue", "title": "Perdue", "to": "#Perdue"}, {"id": "quitter", "title": "Quitter", "to": "!close"}]}]},
           {"id": "Ouvre", "kind": "goto", "x": 20, "y": 110, "text": "Réglages…", "to": "#Reglages"}, {"id": "Creuse", "kind": "goto", "in": "Reglages", "x": 10, "y": 110, "to": "#Detail"},
           {"id": "Finit", "kind": "goto", "in": "Detail", "x": 10, "y": 56, "to": "!close"}, {"id": "Journalise", "kind": "goto", "in": "Outils", "x": 200, "y": 190, "to": "#Journal"},
           {"id": "Interroge", "kind": "goto", "in": "Journal", "x": 150, "y": 150, "text": "Question…", "to": "#Question"},
           {"id": "Double", "kind": "field", "var": "niveau", "in": "Journal", "x": 250, "y": 150, "w": 90}]


def face():
    """Les éléments de la face-avant du banc."""
    montres = [{"var": nom, "style": forme, **place} for nom, forme, place in PLACES]
    dehors = [v["id"] for v in VARIABLES if v["id"] not in {nom for nom, _, _ in PLACES}]
    return [*montres, *[{**f, "name": f["id"]} for f in FENETRES], *[{"var": nom, "x": 1000, "y": 10 + 50 * k} for k, nom in enumerate(dehors)]]


def dessin(elements=(), sans=(), **fenetre):
    """Le modèle de la vue du banc. elements : d'autres éléments ; sans : ceux qu'on retire ; fenetre : d'autres réglages de la sienne."""
    montres = [{"id": "e_" + nom, "kind": forme, "var": nom, **place} for nom, forme, place in PLACES]
    dehors = [{"var": v["id"]} for v in VARIABLES if v["id"] not in {nom for nom, _, _ in PLACES} and v["id"] != "stop"]
    tout = [e for e in [*montres, *BOUTONS, *FENETRES, *elements] if e["id"] not in sans]
    return {"format": 12, "window": {"title": "Banc des fenêtres", "w": ZONE["w"], "h": ZONE["h"], "stop": "stop", **fenetre}, "vars": dehors, "items": tout}


def programme_du_banc(racine, nom, **fenetre):
    """Le projet du banc : sa face-avant (« Face… ») ou sa vue dessinée est l'IHM du programme."""
    if nom.startswith("Face"):
        return avec_ihm(projet(racine, {"Main": (*banc("decor"), face())}, nom=nom), {"on": True, "title": "Banc des fenêtres", "zone": ZONE, "stop": "stop", **fenetre})
    return vue(projet(racine, {"Main": banc("element")}, nom=nom), dessin(**fenetre), {})


# --- ce qui s'en enregistre --------------------------------------------------------------------------------------------------

def enregistre(srv, racine, nom, elements, noeuds=()):
    """Enregistre un VI dont la face-avant est faite de ces éléments, par l'outil ; rend ce qu'il a écrit."""
    if not os.path.isdir(os.path.join(racine, "P")):
        projet(racine, {"Main": ([], [], [STOP])})
    data = {"format": 1, "variables": [STOP, var("nom", "nom", "string", "in", "banc")], "diagram": {"nodes": list(noeuds), "wires": []}, "panel": {"items": list(elements)}}
    code, res = srv.post("/api/vi/save", {"project": "P", "vi": nom, "data": data})
    assert code == 200, res
    return json.loads(lit(os.path.join(racine, "P"), nom + ".vi.json"))


def test_format_56_des_vi(tmp_path):
    """Un VI passe au format 56 dès que sa face-avant a une autre fenêtre, qu'un cadre ou un VI de rappel attend qu'on la ferme,
    qu'un nœud l'ouvre, la met devant, la ferme ou s'occupe d'un réglage qu'elle est seule à avoir — et pas quand un nœud ferme
    la fenêtre du programme. Un format à venir ne se lit pas, ni celui qu'un autre lot a pris."""
    racine = str(tmp_path)
    popup = {"id": "d1", "kind": "popup", "name": "Reglages", "x": 600, "y": 20, "w": 240, "h": 160}
    texte = {"id": "d2", "kind": "text", "name": "Titre", "x": 10, "y": 10, "text": "Banc"}
    with Server(workspace=racine) as srv:
        assert enregistre(srv, racine, "Fenetre", [popup])["format"] == 56
        assert enregistre(srv, racine, "Rappel", [{**texte, "onClose": "Main"}])["format"] == 56
        for k, (quoi, cible, attendu) in enumerate((("show", {"decor": "d2"}, 56), ("front", {"decor": "d2"}, 56), ("close", {"element": "titre"}, 56), ("close", FENETRE, 52), ("front", FENETRE, 52),
                                                    ("focus", {"decor": "d2"}, 52))):
            assert enregistre(srv, racine, f"Appel{k}", [texte], [methode("M", 40, 40, quoi, cible)])["format"] == attendu, (quoi, cible)
        formats = {cle: enregistre(srv, racine, f"Prop{k}", [texte], [prop("P", 40, 40, [cle], {"decor": "d2"})])["format"]
                   for k, cle in enumerate(("shown", "=shown", "modal", "parent", "at", "text", "=text", "x"))}
        assert {cle: f == 56 for cle, f in formats.items()} == {"shown": True, "=shown": True, "modal": True, "parent": True, "at": True, "text": False, "=text": False, "x": False}, formats
        E = structure([cadre([geste("shut", decor="d1")], [], [])])
        assert enregistre(srv, racine, "Attend", [texte], [E])["format"] == 56
        assert enregistre(srv, racine, "Clic", [texte], [structure([cadre([geste("click", decor="d2")], [], [])])])["format"] == 51
        assert enregistre(srv, racine, "Sans", [texte])["format"] < 47
        with open(os.path.join(racine, "P", "Demain.vi.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 59, "description": "", "diagram": {"nodes": [], "wires": []}}, f)
        code, dit = cli("check", os.path.join(racine, "P"))
        assert code == 1 and "avertissement : Demain.vi.json : format de VI plus récent que cette version de l'outil" in dit, dit


# Ce que l'éditeur garde d'une face-avant, du même fichier que le cœur.
LU = "import { Doc } from './web/js/doc.js'; process.stdout.write(JSON.stringify(new Doc('P', 'Main', JSON.parse(process.argv[1])).panel));"


def test_une_face_avant_met_ses_fenetres_au_propre(tmp_path):
    """Ce qu'une fenêtre dit de travers est écarté à la lecture : un réglage à sa valeur d'office, une place qui n'est pas deux
    nombres, ou hors de tout écran ; ce qui la contiendrait, son onglet, son rang de tabulation, « invisible » : elle n'est dans
    rien, et s'ouvre ou se ferme. Un parent que la face-avant n'a pas, qui dépend déjà d'elle, une chaîne de plus de huit : elle
    n'en a plus. Ce qu'elle contient garde sa place, comptée de son coin. L'éditeur en garde autant, du même fichier (Doc,
    web/js/doc.js)."""
    racine = str(tmp_path)

    def popup(ident, **reglages):
        return {"id": ident, "kind": "popup", "name": ident.upper(), "x": 0, "y": 600, "w": 200, "h": 100, **reglages}

    elements = [popup("a", parent="!main", shown=False, modal=False, top=False, closable=True, movable=True, resizable=True, at=[10.4, -5]),
                popup("b", parent="a", shown=True, modal=True, top=True, closable=False, movable=False, resizable=False, at=[3, 1e9]),
                popup("c", parent="nulle", at=[1], **{"in": "p", "page": "un", "tab": 3, "invisible": True}), popup("d", parent="d", at="ici"), popup("e", parent="f"), popup("f", parent="e", at=[1, "x"]),
                {"id": "p", "kind": "panel", "name": "Panneau", "x": 0, "y": 0, "w": 200, "h": 100}, {"var": "nom", "in": "a", "x": 5, "y": 6},
                *[popup(f"g{k}", **({"parent": f"g{k - 1}"} if k else {})) for k in range(12)]]
    with Server(workspace=racine) as srv:
        ecrit = {e.get("id", e.get("var")): e for e in enregistre(srv, racine, "Main", elements)["panel"]["items"]}
    if shutil.which("node"):
        r = subprocess.run(["node", "--input-type=module", "-e", LU, json.dumps({"format": 56, "panel": {"items": elements}})], capture_output=True, text=True, timeout=60, cwd=ROOT)
        assert r.returncode == 0, r.stderr
        assert {e.get("id", e.get("var")): e for e in json.loads(r.stdout)} == ecrit
    place = {"x": 0, "y": 600, "w": 200, "h": 100}
    propre = {k: {c: v for c, v in e.items() if c not in ("id", "kind", "name")} for k, e in ecrit.items()}
    assert propre["a"] == {**place, "parent": "!main", "at": [10, 0]}
    assert propre["b"] == {**place, "parent": "a", "shown": True, "modal": True, "top": True, "closable": False, "movable": False, "resizable": False, "at": [3, 100000]}
    assert [propre[k] for k in "cde"] == [place, place, {**place, "parent": "f"}] and propre["f"] == place       # la boucle s'ouvre à la seconde
    assert ecrit["nom"] == {"var": "nom", "in": "a", "x": 5, "y": 6}
    assert [k for k in range(12) if "parent" not in propre[f"g{k}"]] == [0, 8]                                     # huit au plus, l'une de l'autre


def vue_de(racine, elements, nom="P", noeuds=(), fils=(), fichiers=None, **modele):
    """Un projet dont l'IHM est la vue dessinée de ces éléments."""
    d = projet(racine, {"Main": (list(noeuds), list(fils), [STOP, var("nom", "nom", "string", "in", "banc")])}, nom=nom)
    return vue(d, {"format": 12, "window": {"w": 500, "h": 300}, "items": list(elements), **modele}, fichiers or {})


def choisit_bureau(d):
    """La même vue, dans une fenêtre de bureau."""
    chemin = os.path.join(d, "ihm", "principale", "vue.ihm.json")
    with open(chemin, encoding="utf-8") as f:
        modele = json.load(f)
    modele["window"]["kind"] = "desktop"
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(modele, f)


def test_format_12_des_vues(tmp_path):
    """Une vue s'enregistre au format 12 dès qu'elle a une autre fenêtre, ou un bouton, un article de menu qui en ouvre une ou
    referme la sienne : un outil plus ancien refuse de la lire, au lieu d'en poser le contenu dans la fenêtre du programme. Les
    autres gardent leur format. Un format à venir ne se lit pas."""
    d = vue_de(str(tmp_path), [])
    fenetre = {"id": "Reglages", "kind": "popup", "x": 0, "y": 340, "w": 200, "h": 100, "parent": "!main", "at": [10, 20], "shown": True}
    menu = lambda **article: {"id": "Barre", "kind": "menu", "x": 0, "y": 0, "w": 500, "h": 30, "menus": [{"id": "f", "title": "F", "items": [{"id": "a", "title": "A", **article}]}]}  # noqa: E731
    ecrans = {"screens": [{"id": "un"}, {"id": "deux"}]}
    with Server(workspace=str(tmp_path)) as srv:
        def format_(elements, **modele):
            code, res = srv.post("/api/view/save", {"project": "P", "model": {"window": {"w": 500, "h": 300}, "items": elements, **modele}, "digest": ""})
            assert code == 200, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))["format"]

        assert format_([fenetre]) == 12 and '"parent": "!main", "at": [10, 20], "shown": true}' in lit(d, "ihm", "principale", "vue.ihm.json")
        aller = {"id": "Va", "kind": "goto", "x": 0, "y": 0}
        assert [format_([{**aller, "to": to}], **ecrans) for to in ("#Reglages", "!close", "deux", "+1")] == [12, 12, 3, 3]
        assert [format_([menu(to=to)], **ecrans) for to in ("#Reglages", "!close", "deux")] == [12, 12, 6]
        assert format_([{"id": "t", "kind": "label", "x": 0, "y": 0, "onClose": "Main"}]) == 12
        assert srv.post("/api/view/save", {"project": "P", "model": {"format": 18, "items": []}, "digest": ""}) == (400, {"error": "Le modèle de la vue ne se lit pas."})
        vue(d, {"format": 18, "window": {}, "items": []}, {})
        assert verifie(d)[:2] == (1, [MODELE + " : format plus récent que cette version de l'outil."])


# --- ce que l'outil écarte, ce qu'il signale -------------------------------------------------------------------------------------

def test_ce_qu_une_vue_a_fenetres_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement, et le programme s'en passe : une fenêtre qui se dit dans un élément, ou sur
    un écran ; qui dépend d'une fenêtre que la vue n'a pas, ou qui dépend d'elle ; un élément dans une fenêtre qui dit un onglet ;
    un bouton, un article de menu qui ouvre une fenêtre que la vue n'a pas. « !close » est bon partout : dans la fenêtre du
    programme, il la ferme."""
    d = vue_de(str(tmp_path), [
        {"id": "p", "kind": "panel", "x": 0, "y": 40, "w": 200, "h": 100},
        {"id": "Un", "kind": "popup", "x": 0, "y": 340, "w": 200, "h": 100, "in": "p", "screen": "a", "shown": True},
        {"id": "Deux", "kind": "popup", "x": 220, "y": 340, "parent": "p", "shown": True},
        {"id": "Trois", "kind": "popup", "x": 440, "y": 340, "parent": "Quatre", "shown": True}, {"id": "Quatre", "kind": "popup", "x": 660, "y": 340, "parent": "Trois", "shown": True},
        {"id": "nom", "kind": "text", "var": "nom", "in": "Un", "page": "un", "x": 0, "y": 0},
        {"id": "va", "kind": "goto", "x": 0, "y": 0, "to": "#Cinq"}, {"id": "ferme", "kind": "goto", "x": 100, "y": 0, "to": "!close"}, {"id": "ouvre", "kind": "goto", "x": 200, "y": 0, "to": "#Un"},
        {"id": "Barre", "kind": "menu", "x": 0, "y": 160, "menus": [{"id": "f", "to": "#Six"}, {"id": "g", "items": [{"id": "h", "to": "#nom"}, {"id": "i", "to": "#Deux"}, {"id": "j", "to": "!close"}]}]},
    ], screens=[{"id": "a"}])
    fenetre = MODELE + " : la fenêtre "
    assert verifie(d) == (0, [], [
        fenetre + "« Un » se dit dans « p » (« in ») : une fenêtre n'est contenue dans aucun élément. Celle dont elle dépend se dit par « parent ».",
        fenetre + "« Un » se dit sur l'écran « a » : une fenêtre se voit quel que soit l'écran. Ce réglage est ignoré.",
        fenetre + "« Deux » se dit dépendre de « p » (« parent »), qui n'est pas une fenêtre de la vue. Elle ne dépend d'aucune.",
        fenetre + "« Quatre » se dit dépendre de « Trois » (« parent »), qui dépend déjà d'elle. Elle ne dépend d'aucune.",
        MODELE + " : l'élément « nom » dit un onglet (« page ») dans « Un », qui est une fenêtre. Ce réglage est ignoré.",
        VUE + " : le bouton d'écran « va » ouvre « Cinq », une fenêtre que la vue n'a pas : il ne fait rien.",
        VUE + " : l'article « f » de la barre de menus « Barre » ouvre « Six », une fenêtre que la vue n'a pas : il est grisé, et ne se choisit pas.",
        VUE + " : l'article « h » de la barre de menus « Barre » ouvre « nom », une fenêtre que la vue n'a pas : il est grisé, et ne se choisit pas.",
    ]), verifie(d)


def test_ce_que_la_page_recoit(tmp_path):
    """La page d'un programme n'a que faire de la planche où l'éditeur pose les fenêtres : leur « x » et leur « y » y sont ceux de
    leur ouverture (« at »), s'ils sont dits — sinon, elles s'ouvrent au milieu. De même sur une face-avant."""
    fenetres = [{"id": "Un", "kind": "popup", "x": 0, "y": 340, "w": 200, "h": 100, "text": "Première", "parent": "!main", "at": [10, 20], "shown": True},
                {"id": "Deux", "kind": "popup", "x": 220, "y": 340, "w": 100, "h": 80, "shown": True, "modal": True}]
    dedans = {"id": "nom", "kind": "text", "var": "nom", "in": "Un", "x": 5, "y": 6}
    d = vue_de(str(tmp_path), [*fenetres, dedans])
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    recues = [{"kind": "popup", "x": 10, "y": 20, "w": 200, "h": 100, "text": "Première", "parent": "!main", "shown": True}, {"kind": "popup", "w": 100, "h": 80, "shown": True, "modal": True}]
    assert vue_json(d)["items"] == [{"id": "Un", **recues[0]}, {"id": "Deux", **recues[1]}, dedans]
    d = avec_ihm(projet(str(tmp_path), {"Main": ([], [], [STOP, var("nom", "nom", "string", "in", "banc")], [*[{**f, "name": f["id"]} for f in fenetres], {"var": "nom", "in": "Un", "x": 5, "y": 6}])}, nom="F"),
                 {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 300}})
    assert cli("gen", d)[0] == 0
    assert panel_de(genere(d, "main.cpp"))["items"] == [{"id": "Un", "name": "Un", **recues[0]}, {"id": "Deux", "name": "Deux", **recues[1]}, {"var": "nom", "in": "Un", "x": 5, "y": 6}]


def test_une_fenetre_que_rien_n_ouvre(tmp_path):
    """Une fenêtre qui n'est pas ouverte au départ, et que ni un bouton, ni un menu, ni le diagramme n'ouvre, se signale : on ne la
    verrait jamais. Un nœud qui l'ouvre, qui écrit « Ouverte », un nœud dont l'élément arrive sur un fil suffisent ; de même, dans
    un navigateur, une balise d'un bloc de HTML qui y mène, ou un script qui ouvre des fenêtres : on ne sait pas lesquelles."""
    popup = {"id": "Un", "kind": "popup", "x": 0, "y": 340, "w": 200, "h": 100, "parent": "!main"}
    jamais = VUE + " : rien n'ouvre la fenêtre « Un ». Elle n'est pas ouverte au départ, et ni un bouton, ni un menu, ni le diagramme ne l'ouvre (nœud « Méthode », « Ouvrir la fenêtre »)."
    ouvre = [{"id": "va", "kind": "goto", "x": 0, "y": 0, "to": "#Un"}, {"id": "Barre", "kind": "menu", "x": 0, "y": 160, "menus": [{"id": "f", "items": [{"id": "h", "to": "#Un"}]}]}]
    cas = {"rien": ([popup], []), "ferme": ([popup, {"id": "va", "kind": "goto", "x": 0, "y": 0, "to": "!close"}], []), "devant": ([popup], [methode("M", 40, 40, "front", {"element": "Un"})]),
           "lue": ([popup], [prop("P", 40, 40, ["shown"], {"element": "Un"})])}
    for nom, (elements, noeuds) in cas.items():
        d = vue_de(str(tmp_path), elements, nom, noeuds)
        assert verifie(d) == (0, [], [jamais]), (nom, verifie(d))
    cas = {"ouverte": ([{**popup, "shown": True}], []), "bouton": ([popup, ouvre[0]], []), "menu": ([popup, ouvre[1]], []), "methode": ([popup], [methode("M", 40, 40, "show", {"element": "Un"})]),
           "ecrite": ([popup], [const("v", "bool", True, 40, 160), prop("P", 240, 40, ["=shown"], {"element": "Un"})]),
           "recue": ([popup], [const("v", "string", "Un", 40, 160), methode("M", 240, 40, "show", {"wired": True, "kind": "popup"})])}
    fils = {"ecrite": [wire(1, ("v", "out"), ("P", "=shown"))], "recue": [wire(1, ("v", "out"), ("M", "id"))]}
    for nom, (elements, noeuds) in cas.items():
        d = vue_de(str(tmp_path), elements, nom, noeuds, fils.get(nom, ()))
        assert verifie(d) == (0, [], []), (nom, verifie(d), cli("check", d))
    # Le HTML et le script de l'utilisateur : ce qu'ils ouvrent, et ce qui ne l'ouvre pas. Une fenêtre de bureau n'a ni l'un ni l'autre.
    bloc = lambda html: {"id": "b", "kind": "html", "x": 0, "y": 0, "w": 100, "h": 40, "html": html}  # noqa: E731
    ouvrent = {"Balise": ('<a data-goto="#Un">x</a>', None), "Nue": ("<a class=y data-goto=#Un>x</a>", None), "Clic": ("<a onclick=\"filaire.open('Un')\">x</a>", None),
               "Script": ("<p>x</p>", "document.onclick = () => filaire.open('Un');"),
               # Les noms d'avant, en français.
               "BaliseAvant": ('<a data-vers="#Un">x</a>', None), "ScriptAvant": ("<p>x</p>", "document.onclick = () => filaire.ouvrir('Un');")}
    pas = {"Autre": ('<a data-goto="#Une">#Un</a> <b data-goto="Un">x</b>', "filaire.showScreen('Un');"), "Fermer": ('<a data-goto="!close">x</a>', "filaire.close('Un');"),
           "FermerAvant": ('<a data-vers="!close">x</a>', "filaire.fermer('Un');"), "Mot": ("<p>x</p>", "const opened = filaire.windows.length;")}   # un mot de plus n'est pas l'ordre
    for nom, (html, script) in {**ouvrent, **pas}.items():
        d = vue_de(str(tmp_path), [popup, bloc(html)], nom, fichiers={"perso.js": script} if script else {})
        assert verifie(d) == (0, [], [jamais] if nom in pas else []), (nom, verifie(d))
        choisit_bureau(d)
        assert jamais in verifie(d)[2], (nom, verifie(d))
    # Sur la face-avant qui est l'IHM du programme : le message nomme la fenêtre par son nom, et l'éditeur la montre.
    decor = {**popup, "id": "d1", "name": "Reglages"}
    for nom, noeuds, vu in (("Face", [], ["d:d1"]), ("FaceOuvre", [methode("M", 40, 40, "show", {"decor": "d1"})], [])):
        avec_ihm(projet(str(tmp_path), {"Main": (noeuds, [], [STOP], [decor])}, nom=nom), {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 300}})
        dits = analyse(tmp_path, nom)["diagnostics"]
        assert [x["element"] for x in dits] == vu, dits
        assert not vu or dits[0]["message"] == ("Rien n'ouvre la fenêtre « Reglages » de la face-avant : elle n'est pas ouverte au départ, et le diagramme ne l'ouvre pas "
                                                "(nœud « Méthode », « Ouvrir la fenêtre »)."), dits


def test_fermer_une_fenetre_dans_un_cadre(tmp_path):
    """« fenêtre fermée » ne vient que d'une fenêtre que l'utilisateur ferme : par sa croix, par un bouton, un article ou un titre de
    menu posés dans elle, même au fond d'un panneau. D'un autre élément, d'une fenêtre que seul le programme ferme, le cadre l'attendrait en vain,
    et l'analyse le dit."""
    base = {"kind": "popup", "x": 0, "y": 340, "w": 200, "h": 100, "shown": True}
    elements = [{"id": "Un", **base}, {"id": "Deux", **base, "closable": False}, {"id": "Trois", **base, "closable": False}, {"id": "Quatre", **base, "closable": False}, {"id": "Cinq", **base, "closable": False},
                {"id": "p", "kind": "panel", "in": "Trois", "x": 0, "y": 0, "w": 100, "h": 80}, {"id": "ferme", "kind": "goto", "in": "p", "x": 0, "y": 0, "to": "!close"},
                {"id": "Barre", "kind": "menu", "in": "Quatre", "x": 0, "y": 0, "menus": [{"id": "f", "items": [{"id": "h", "to": "!close"}]}]},
                {"id": "Titres", "kind": "menu", "in": "Cinq", "x": 0, "y": 0, "menus": [{"id": "f", "title": "Fermer", "to": "!close"}]}, {"id": "titre", "kind": "label", "x": 0, "y": 0, "text": "T"}]
    cadres = [cadre([geste("shut", element=ident)], [], []) for ident in ("Un", "Deux", "Trois", "Quatre", "Cinq", "titre")]
    noeuds = [tourne([structure([*cadres, cadre([change("stop"), FERMEE], *fin(0))])], [])]
    code, dits = bilan(vue_de(str(tmp_path), elements, noeuds=noeuds))
    attend = "avertissement [Main / E] : Un cadre de la structure d'événements attend « fenêtre fermée » de « %s », qui ne viendra jamais : %s."
    seul, autre = attend % ("Deux", "cette fenêtre n'a pas de croix, et seul le programme la ferme"), attend % ("titre", "cet élément n'est pas une fenêtre")
    assert code == 0 and [x for x in dits if "attend" in x] == [seul, autre], dits
    # Une balise d'un bloc de HTML posé dans elle la ferme aussi, et un script qui ferme des fenêtres : on ne sait pas lesquelles.
    html = {"id": "b", "kind": "html", "in": "Deux", "x": 0, "y": 0, "w": 100, "h": 40, "html": "<a data-goto='!close'>x</a>"}
    avant = {**html, "html": "<a data-vers='!close'>x</a>"}
    for nom, (plus, fichiers, vus) in {"Html": ([html], {}, [autre]), "Dehors": ([{**html, "in": "Un"}], {}, [seul, autre]), "Script": ([], {"perso.js": "filaire.close('Deux')"}, [autre]),
                                       "Ouvre": ([], {"perso.js": "filaire.open('Deux')"}, [seul, autre]), "HtmlAvant": ([avant], {}, [autre]),
                                       "ScriptAvant": ([], {"perso.js": "filaire.fermer('Deux')"}, [autre]),
                                       "Mot": ([], {"perso.js": "document.onclick = (e) => e.target.closest('#Deux')"}, [seul, autre])}.items():
        dits = bilan(vue_de(str(tmp_path), [*elements, *plus], nom, noeuds, fichiers=fichiers))[1]
        assert [x for x in dits if "attend" in x] == vus, (nom, dits)


# --- le C++ généré ---------------------------------------------------------------------------------------------------------------

def test_le_code_genere(tmp_path):
    """Le programme déclare ses fenêtres avant d'ouvrir la sienne : chacune, le nom de sa propriété « Ouverte », celle dont elle
    dépend, et si elle est ouverte au départ. Les nœuds les ouvrent, les mettent devant et les ferment par leur nom ; « Fermer la
    fenêtre » du programme reste ce qu'elle était. Un VI exécuté depuis sa face-avant les déclare aussi : la feuille de l'éditeur
    montre lesquelles il ouvre. Un programme sans autre fenêtre n'en dit rien, ni celui dont la page est écrite à la main. Tout se
    compile sans un avertissement."""
    declarees = [("Reglages", "", "false"), ("Detail", "#Reglages", "false"), ("Question", "", "false"), ("Journal", "", "true"), ("Outils", "", "false"), ("Loupe", "#Outils", "false")]
    for nom, dite in (("Face", "du décor"), ("Vue", "de l'élément")):
        d = programme_du_banc(str(tmp_path), nom)
        assert cli("gen", d)[0] == 0
        principal = genere(d, "main.cpp")
        assert re.findall(r'^        \{"#(\w+)", "Ouverte ' + dite + r' « \1 »", "(#?\w*)", (true|false)\},?$', principal, re.M) == declarees, principal
        assert principal.index("flrt::panel_popups({") < principal.index("flrt::panel_window(ihm)")
        attendus = [f'method_{quoi}("#{cible}")' for quoi, cible in ORDRES.values()]
        assert [a for a in appels(genere(d, "face_Main.cpp")) if a.startswith(("method_show", "method_close", "method_front"))] == [*attendus, "method_close()"]
        strict(d, only=("main.cpp", "face_Main.cpp"))
    sans = vue_de(str(tmp_path), [{"id": "titre", "kind": "label", "x": 0, "y": 0, "text": "T"}], "Sans")
    main_ = vue(projet(str(tmp_path), {"Main": ([], [], [STOP])}, nom="Main"), {"page": "index.html", "items": [{"id": "Un", "kind": "popup", "x": 0, "y": 0}]}, {"index.html": "<p>Banc</p>"})
    for d in (sans, main_):
        assert cli("gen", d)[0] == 0 and "panel_popups" not in genere(d, "main.cpp"), d
    # Sa page en ouvrira d'autres : il le dit quand il en a qui ne dépendent d'aucune, sauf en plein écran, où elles sont dans elle.
    d_autres = "    ihm.others = true;   // sa page en ouvrira d'autres\n"
    titre = {"id": "titre", "kind": "label", "x": 0, "y": 0, "text": "T"}
    dedans = {"id": "Un", "kind": "popup", "x": 0, "y": 340, "w": 200, "h": 100, "parent": "!main", "shown": True}
    for nom, elements, reglages, dite in (("Apart", [titre, {**dedans, "parent": ""}], {"start": "maximized"}, True), ("Dedans", [titre, dedans], {"start": "maximized"}, False),
                                          ("ASaTaille", [titre, {**dedans, "parent": ""}], {}, True), ("DedansASaTaille", [titre, dedans], {}, False), ("Pleine", [titre, {**dedans, "parent": ""}], {"start": "fullscreen"}, False)):
        d = vue_de(str(tmp_path), [{k: v for k, v in x.items() if v != ""} for x in elements], nom, window={"w": 500, "h": 300, **reglages})
        assert cli("gen", d)[0] == 0 and (d_autres in genere(d, "main.cpp")) is dite and "panel_popups" in genere(d, "main.cpp"), nom
    d = str(tmp_path / "Face")
    assert cli("gen", d, "--face", "Main")[0] == 0
    assert re.findall(r'^        \{"#(\w+)", "Ouverte du décor « \1 »", "(#?\w*)", (true|false)\},?$', genere(d, "face_Main_main.cpp"), re.M) == declarees, genere(d, "face_Main_main.cpp")


# --- le programme qui tourne ---------------------------------------------------------------------------------------------------

def ouvertes(i):
    """Les fenêtres que le programme dit ouvertes."""
    return sorted(k[1:-len(".shown")] for k, v in i.valeurs.items() if k.startswith("#") and k.endswith(".shown") and v is True)


def verifie_le_programme(i):
    """Le déroulé commun aux deux IHM. Au départ, l'état ne dit que la fenêtre ouverte ; une propriété que rien n'a écrite ne se
    dit pas. Un nœud ouvre les autres, et un ordre part avec l'état qui suit : la mettre devant. La page les ouvre et les ferme
    aussi ; fermer une fenêtre ferme celles qui en dépendent, et elles seules."""
    assert {k: v for k, v in i.etat(since=0)["values"].items() if k.startswith("#")} == {"#Journal.shown": True}

    def ordonne(*commandes):
        for commande in commandes:
            assert i.regle(commande, not i.valeurs.get(commande, False)) == (200, PRIS_A(i)), commande

    def suit(quoi, *attendues):
        i.attend(lambda _: ouvertes(i) == sorted(attendues)) if ouvertes(i) != sorted(attendues) else None
        assert ouvertes(i) == sorted(attendues), (quoi, i.valeurs)

    ordonne("montre")
    vus = []
    for _ in range(200):
        vus = ordres_de(i)
        if vus:
            break
    assert vus == [{"id": "#Reglages", "do": "front"}]
    suit("ouverte par un nœud", "Reglages", "Journal")
    ordonne("detaille", "equipe", "grossit")
    suit("et les autres", "Detail", "Journal", "Loupe", "Outils", "Reglages")
    ordonne("replie")
    suit("une fermée, celle qui en dépend aussi", "Journal", "Loupe", "Outils")
    assert i.regle("#Outils.shown", False)[1]["ok"] is True                                   # par sa croix
    suit("de même quand la page la ferme", "Journal")
    assert i.regle("#Reglages.shown", 1) == (200, {"ok": False, "error": "un booléen est attendu"})
    assert i.regle("#Detail.shown", True)[1]["ok"] is True                                    # celle dont elle dépend est fermée : ouverte, elle ne se verra qu'avec elle
    suit("ouverte par la page", "Detail", "Journal")
    # Ce que le diagramme lit ; ce qu'il écrit.
    ordonne("lit")
    i.attend(lambda _: i.valeurs.get("oDetail") is True)
    assert (i.valeurs["oReglages"], i.valeurs["oJournal"]) == (False, True)
    ordonne("ecrit")
    i.attend(lambda _: i.valeurs.get("ecrit") is True)
    assert i.regle("ecrit", False)[1]["ok"] is True
    suit("fermée par sa propriété", "Detail")
    # Le geste : ce que l'utilisateur ferme arrive au diagramme, avec son nom.
    assert annonce(i, "#Journal", "shut") == PRIS
    assert annonce(i, "#Reglages", "focus") == PRIS
    i.attend(lambda _: i.valeurs.get("texte") == "fenêtre fermée|Journal\nfocus reçu|Reglages\n")


def PRIS_A(i):
    """Ce que le programme répond à un réglage pris : l'instant où il l'a pris."""
    return {"ok": True, "version": Version()}


class Version:
    """Égale à n'importe quel numéro d'état."""
    def __eq__(self, autre):
        return isinstance(autre, int)


def test_dans_le_programme_a_face_avant(tmp_path, lance):
    """Les fenêtres d'un programme dont l'IHM est la face-avant de son VI principal."""
    d = programme_du_banc(str(tmp_path), "Face")
    construit(d)
    i = lance(programme(d), env=VITE)
    verifie_le_programme(i)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0


def test_dans_une_vue_web(tmp_path, lance):
    """Celles d'une vue web dessinée : les mêmes règles, les mêmes mots."""
    d = programme_du_banc(str(tmp_path), "Vue")
    construit(d)
    i = lance(programme(d), env=VITE)
    verifie_le_programme(i)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0


def test_un_vi_de_rappel_a_la_fermeture(tmp_path, lance):
    """Une fenêtre nomme un VI de rappel, « onClose » : le programme l'appelle quand l'utilisateur la ferme, avec son nom. Il peut
    ainsi la rouvrir : c'est ce que fait celui-ci. Le même VI de rappel sur un élément qui n'est pas une fenêtre se signale."""
    popup = {"id": "d1", "kind": "popup", "name": "Reglages", "x": 600, "y": 20, "w": 240, "h": 160, "shown": True, "onClose": "Fermee"}
    fermee = ([rd("s", "source", 40, 40), wr("g", "g1", 200, 40), rd("n", "g2", 40, 120), node("inc", "num.inc", 140, 120), wr("w", "g2", 240, 124)],
              [wire(1, ("s", "out"), ("g", "in")), wire(2, ("n", "out"), ("inc", "x")), wire(3, ("inc", "out"), ("w", "in"))], [var("source", "source", "string", "in", "")], None)
    globales = [{"id": "g1", "name": "qui", "type": "string"}, {"id": "g2", "name": "fois", "type": "i32"}]
    elements = [popup, {"id": "t", "kind": "text", "name": "Titre", "x": 0, "y": 0, "text": "Banc"}, {"global": "g1", "role": "indicator", "x": 0, "y": 40}, {"global": "g2", "role": "indicator", "x": 0, "y": 80}]
    d = projet(str(tmp_path), {"Main": execute(elements), "Fermee": fermee[:3]})
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "variables": globales}, f)
    avec_ihm(d, {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 300}, "stop": "stop"})
    code, dits = bilan(d)
    assert (code, dits) == (0, []), dits
    construit(d)
    i = lance(programme(d), env=VITE)
    i.etat(since=0)
    assert i.dernier["hears"] == {"#d1": ["shut"]}
    assert annonce(i, "#d1", "shut") == PRIS
    i.attend(lambda _: i.valeurs.get("g2") == 1)
    assert i.valeurs["g1"] == "Reglages"
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    projet(str(tmp_path), {"Main": execute([{**elements[1], "onClose": "Fermee"}, *elements[2:]]), "Fermee": fermee[:3]})
    avec_ihm(d, {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 300}, "stop": "stop"})
    code, dits = bilan(d)
    assert code == 0 and len(dits) == 1 and "« Fermee »" in dits[0] and "cet élément n'est pas une fenêtre" in dits[0], dits


# --- l'exemple -------------------------------------------------------------------------------------------------------------------

def test_l_exemple(tmp_path, lance):
    """DemoVueFenetres, une étuve simulée dont la vue a six fenêtres, joué ici sans écran. Le projet se vérifie sans une remarque.
    Aucune fenêtre n'est ouverte au départ, que celle du programme. La consigne passe au-dessus du seuil : la température y monte,
    « Alarme » s'ouvre d'elle-même, le sous-VI Noter ajoute une ligne au journal, et « Journal » s'ouvre. Fermer « Réglages »
    note la consigne. La température redescendue, « Alarme » se ferme, et le journal reste. « Oui » finit le programme."""
    d = str(tmp_path / "DemoVueFenetres")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    construit(d)
    i = lance(programme(d), env=VITE)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    fenetres = [x for x in v["items"] if x["kind"] == "popup"]
    assert [(x["id"], x.get("parent", ""), x.get("modal", False)) for x in fenetres] == [
        ("reglages", "!main", False), ("seuils", "reglages", False), ("journal", "", False), ("sortie", "!main", True), ("alarme", "!main", False)]
    i.etat(since=0)
    assert ouvertes(i) == [] and i.valeurs["g1"] == [] and i.dernier["hears"] == {"#reglages": ["shut"]}
    assert i.regle("#reglages.shown", True)[1]["ok"] is True and i.regle("v1", 120)[1]["ok"] is True
    i.attend(lambda _: ouvertes(i) == ["alarme", "journal", "reglages"])
    assert i.valeurs["v3"] > 80 and [(x["f2"], x["f3"] > 80) for x in i.valeurs["g1"]] == [("Trop chaud", True)], i.valeurs["g1"]
    assert i.regle("v1", 30)[1]["ok"] is True
    assert i.regle("#reglages.shown", False)[1]["ok"] is True and annonce(i, "#reglages", "shut") == PRIS                 # par sa croix
    i.attend(lambda _: ouvertes(i) == ["journal"] and len(i.valeurs["g1"]) == 2)
    assert i.valeurs["v3"] <= 80 and [(x["f2"], x["f3"]) for x in i.valeurs["g1"]][1] == ("Consigne", 30)
    assert all(re.fullmatch(r"\d\d:\d\d:\d\d", x["f1"]) for x in i.valeurs["g1"])
    assert i.regle("v4", True)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0


def test_l_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : ses VI et son modèle, relus puis enregistrés par l'outil, ne changent pas
    d'un octet. La vue est au format 12, le VI principal au 56, que demande le geste « fenêtre fermée » d'une fenêtre ; Noter, qui
    n'en vise aucune, reste à un format plus ancien."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueFenetres")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "Noter.vi.json", "project.json", "types.json", "globals.json", MODELE)}
    with Server(workspace=str(ws)) as srv:
        for vi in ("Main", "Noter"):
            code, res = srv.post("/api/vi/save", {"project": "DemoVueFenetres", "vi": vi, "data": json.loads(avant[vi + ".vi.json"])})
            assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueFenetres")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueFenetres", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueFenetres", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    assert [json.loads(avant[f])["format"] for f in (MODELE, "Main.vi.json")] == [12, 56] and json.loads(avant["Noter.vi.json"])["format"] < 55
