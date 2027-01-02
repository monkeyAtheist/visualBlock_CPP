"""« Suit une valeur » (« rules » ; après la 0.62 ; format 17 des vues, format 58 des VI) : ce qui, dans un élément d'une IHM, dépend de
ce que vaut une variable. Ici, le cœur : ce qui s'en enregistre et le format qui monte alors, ce qu'on en écarte et ce qu'on en dit, ce
que reçoit la fenêtre du programme, les images qu'une règle nomme ; dans un projet textuel, l'élément que suit un réglage ; et le calcul
lui-même, sous Node (tests/regles.test.mjs).

La fiche, « Essayer », la poignée qui tourne un élément, et la page d'un programme qui tourne : tests/test_ui_regles.py ; la fenêtre de
bureau, qui fait le même calcul : tests/test_vue_bureau_regles.py ; les pièces d'un élément à soi : tests/test_elements_personnels.py.

    python3 -m pytest tests/test_regles.py
"""
import json
import os
import re
import subprocess

from harness import ROOT, Server
from test_core import cli, node, wire
from test_evenements import STOP
from test_face_avant import genere, projet
from test_ihm import ZONE, avec_ihm, panel_de
from test_ihm_textuelle import dits, ihm, pose_ihm
from test_proprietes import prop
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_web import lit, verifie, vue, vue_json

VARIABLES = [STOP, var("ouverte", "ouverte", "bool", "out", False), var("position", "position", "f64", "out", 0), var("nom", "nom", "string", "out", ""), var("courbe", "courbe", "f64[]", "out", [])]
VOLET = {"id": "volet", "kind": "line", "x": 20, "y": 20, "w": 120, "h": 20, "angle": 90, "rules": [{"key": "angle", "var": "position", "map": [[0, 90], [100, 0]]}]}
CORPS = {"id": "corps", "kind": "shape", "x": 20, "y": 60, "w": 90, "h": 90,
         "rules": [{"key": "fill", "var": "ouverte", "map": [[False, "red"], [True, "green"]]}, {"key": "x", "var": "position", "map": [[0, 0], [100, -50]]}]}


def vue_de(racine, elements, nom="P", format=17, variables=tuple(VARIABLES), fichiers=None):
    """Un projet dont l'IHM est la vue dessinée de ces éléments."""
    modele = {"format": format, "window": {"w": 500, "h": 360, "stop": "stop"}, "items": list(elements)}
    return vue(projet(racine, {"Main": ([], [], list(variables))}, nom=nom), modele, fichiers or {})


def forme(*regles, **reglages):
    return {"id": "forme", "kind": "shape", "x": 10, "y": 10, "w": 80, "h": 60, **reglages, "rules": list(regles)}


# --- un programme, que jouent la page (tests/test_ui_regles.py) et la fenêtre de bureau (tests/test_vue_bureau_regles.py) ------------

TYPES = [{"id": "t1", "name": "Marche", "kind": "enum", "values": [{"id": "m1", "name": "arrêt", "value": 0}, {"id": "m2", "name": "marche", "value": 4}, {"id": "m3", "name": "défaut", "value": 9}]}]
# (l'identifiant d'une sortie du programme, son type, sa valeur de départ) ; l'entrée « r_… » la règle, et le diagramme la recopie.
PAIRES = [("ouverte", "bool", False), ("position", "f64", 0), ("mot", "string", ""), ("etat", "Marche", "m1"), ("grand", "i64", "0"), ("octet", "u8", 0)]


def regle(cle, variable, *lignes):
    return {"key": cle, "var": variable, "map": [list(ligne) for ligne in lignes]}


def programme():
    """Une boucle de cinq millisecondes par tour, jusqu'à « arrêter » : chaque entrée est recopiée dans sa sortie, et, tant que
    « écrire » est vrai, un nœud « Propriétés » écrit le fond de la vanne (« teinte »)."""
    dedans, fils = [], []
    for k, (nom, _, _) in enumerate(PAIRES):
        dedans += [rd("l_" + nom, "r_" + nom, 40, 40 + 50 * k), wr("e_" + nom, nom, 240, 40 + 50 * k)]
        fils.append(wire(k, ("l_" + nom, "out"), ("e_" + nom, "in")))
    ecrit = ([rd("rt", "teinte", 20, 20), prop("PV", 200, 20, ["=fill"], {"element": "vanne"})], [wire(1, ("rt", "out"), ("PV", "=fill"))])
    dedans += [rd("re", "ecrire", 40, 400), struct("C", "case", 200, 400, 400, 160, frames=[ecrit, ([], [])]), const("c5", "i32", 5, 640, 40), node("at", "time.wait", 760, 40), rd("ra", "arreter", 640, 140)]
    fils += [wire(20, ("re", "out"), ("C", "sel")), wire(21, ("c5", "out"), ("at", "ms")), wire(22, ("ra", "out"), ("L", "stop"))]
    variables = [var("arreter", "arrêter", "bool", "in", False), var("ecrire", "écrire", "bool", "in", False), var("teinte", "teinte", "string", "in", "red")]
    for nom, sorte, defaut in PAIRES:
        variables += [var("r_" + nom, "régler " + nom, sorte, "in", defaut), var(nom, nom, sorte, "out", defaut)]
    return [{"id": "L", "type": "while", "x": 40, "y": 40, "w": 900, "h": 640, "tunnels": [], "frames": [{"nodes": dedans, "wires": fils}]}], [], variables


# Ce que montre la fenêtre : une vanne, son volet, un niveau qui monte, un mot, une alerte, un cadran, un panneau qui glisse avec ce
# qu'il contient ; puis de quoi régler chaque entrée.
DEDANS = [
    {"id": "vanne", "kind": "shape", "figure": "ellipse", "x": 20, "y": 20, "w": 100, "h": 100, "fill": "amber", "rules": [regle("fill", "ouverte", [False, "red"], [True, "green"])]},
    {"id": "volet", "kind": "line", "x": 30, "y": 65, "w": 80, "thick": 8, "color": "#ffffff", "angle": 90, "rules": [regle("angle", "position", [0, 90], [100, 0])]},
    {"id": "niveau", "kind": "shape", "x": 150, "y": 110, "w": 40, "h": 10, "borderWidth": 0, "fill": "blue", "rules": [regle("h", "position", [0, 10], [100, 110]), regle("y", "position", [0, 0], [100, -100])]},
    {"id": "dit", "kind": "label", "x": 220, "y": 20, "text": "?", "rules": [regle("text", "etat", ["m1", "à l'arrêt"], ["m2", "en marche"], ["m3", None])]},
    {"id": "alerte", "kind": "label", "x": 220, "y": 60, "text": "Trop haut", "ink": "red", "rules": [regle("invisible", "grand", [0, True], [1000, False])]},
    {"id": "cadran", "kind": "bar", "var": "position", "x": 220, "y": 100, "w": 160, "max": 100, "rules": [regle("label", "mot", ["", None], ["chaud", "Température"]), regle("max", "octet", [0, 100], [200, 300])]},
    {"id": "tiroir", "kind": "panel", "x": 20, "y": 160, "w": 120, "h": 60, "rules": [regle("x", "position", [0, 0], [100, 200])]},
    {"id": "dedans", "kind": "shape", "in": "tiroir", "x": 10, "y": 10, "w": 40, "h": 20, "rules": [regle("fill", "ouverte", [True, "green"])]},
    *({"id": "r_" + nom, "kind": {"bool": "switch", "string": "text", "Marche": "select"}.get(sorte, "field"), "var": "r_" + nom, "x": 420, "y": 10 + 48 * k, "w": 150} for k, (nom, sorte, _) in enumerate(PAIRES)),
    {"id": "ecrire", "kind": "switch", "var": "ecrire", "x": 420, "y": 300}, {"id": "teinte", "kind": "text", "var": "teinte", "x": 420, "y": 340, "w": 150},
]


# --- le calcul ----------------------------------------------------------------------------------------------------------------

def test_le_calcul():
    """Ce qu'une règle donne à son réglage, selon ce que vaut sa variable (web/js/rules.js)."""
    p = subprocess.run(["node", os.path.join(ROOT, "tests", "regles.test.mjs")], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stdout + p.stderr
    assert re.search(r"règles : \d+ essais", p.stdout)


def test_les_reglages_entiers():
    """Les réglages qui se comptent en entiers sont les mêmes pour la table des éléments, pour la page et pour la fenêtre de bureau."""
    with open(os.path.join(ROOT, "resources", "ihm.elements.json"), encoding="utf-8") as f:
        table = {k for k, info in json.load(f)["keys"].items() if info["type"] == "int"}
    with open(os.path.join(ROOT, "web", "js", "rules.js"), encoding="utf-8") as f:
        page = re.search(r"WHOLE = new Set\(\[(.*?)\]\)", f.read(), re.S).group(1)
    with open(os.path.join(ROOT, "resources", "desktop_transport.cpp"), encoding="utf-8") as f:
        fenetre = re.search(r"kWhole\[\] = \{(.*?)\}", f.read(), re.S).group(1)
    assert set(re.findall(r"'(\w+)'", page)) == set(re.findall(r'"(\w+)"', fenetre)) == table


# --- ce qui s'en enregistre -----------------------------------------------------------------------------------------------------

def test_format_17_des_vues(tmp_path):
    """Une vue s'enregistre au format 17 dès qu'un élément a une règle : un outil plus ancien refuse de la lire, au lieu de montrer un
    élément qui ne bouge plus. Un élément tourné n'en demande pas : un outil plus ancien garde son angle, et le dessine droit. La place
    d'un élément tourné, celle de sa boîte droite, peut être à gauche du bord, ou au-dessus ; celle d'un élément droit, non."""
    d = vue_de(tmp_path, [])
    with Server(workspace=str(tmp_path)) as srv:
        def ecrit(*elements):
            code, res = srv.post("/api/view/save", {"project": "P", "model": {"window": {"w": 500, "h": 360}, "items": list(elements)}, "digest": ""})
            assert code == 200, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))

        assert [ecrit(x)["format"] for x in (VOLET, CORPS, {**CORPS, "rules": []}, {**CORPS, "rules": None}, {k: v for k, v in VOLET.items() if k != "rules"})] == [17, 17, 14, 14, 14]
        assert ecrit({"id": "texte", "kind": "label", "x": 0, "y": 0, "text": "Débit", "angle": -90})["format"] == 2
        assert ecrit(VOLET, CORPS) == {"format": 17, "window": {"w": 500, "h": 360}, "items": [VOLET, CORPS]}
        # Sans variable encore, ou avec la valeur du modèle qu'elle suit : la règle attend, et s'enregistre telle quelle.
        attend = forme({"key": "fill", "value": "v1", "map": [[True, "green"]]}, {"key": "angle", "map": []})
        assert ecrit(attend)["items"] == [attend]
        places = [(x["x"], x["y"]) for x in ecrit({**VOLET, "x": -40, "y": -30}, {**VOLET, "id": "droit", "angle": 0, "x": -40, "y": -30})["items"]]
        assert places == [(-40, -30), (0, 0)]


def test_format_58_des_vi(tmp_path):
    """Un VI passe au format 58 dès qu'un élément de sa face-avant a une règle — une variable, un décor. Une règle dont la variable a été
    supprimée s'en va ; un réglage que l'élément n'a pas, s'il montre une variable, reste : on ne sait qu'à l'analyse de quelle sorte il
    est. Ce que la fenêtre du programme en reçoit est ce qui est enregistré."""
    racine = str(tmp_path)
    regle = {"key": "ink", "var": "ouverte", "map": [[True, "red"]]}
    element = {"var": "position", "x": 10, "y": 10, "rules": [regle]}
    texte = {"id": "d1", "kind": "text", "name": "Texte1", "x": 10, "y": 90, "text": "Débit", "angle": -90, "rules": [{"key": "invisible", "var": "ouverte", "map": [[False, True]]}]}
    cadre = {"id": "d2", "kind": "frame", "name": "Cadre1", "x": 10, "y": 150, "w": 90, "h": 60}
    with Server(workspace=racine) as srv:
        projet(racine, {"Main": ([], [], VARIABLES)})

        def ecrit(nom, *elements):
            data = {"format": 1, "variables": VARIABLES, "diagram": {"nodes": [], "wires": []}, "panel": {"items": list(elements)}}
            code, res = srv.post("/api/vi/save", {"project": "P", "vi": nom, "data": data})
            assert code == 200, res
            return json.loads(lit(os.path.join(racine, "P"), nom + ".vi.json"))

        assert [ecrit(f"V{k}", x)["format"] for k, x in enumerate((element, texte))] == [58, 58]
        assert ecrit("Sans", {k: v for k, v in texte.items() if k != "rules"})["format"] < 47
        tous = ecrit("Tous", element, texte, cadre)
        assert tous["panel"]["items"] == [element, texte, cadre]
        # Ce qui ne se lit pas s'en va : une variable qui n'est plus là, un réglage qu'un cadre n'a pas, une règle d'une fenêtre.
        perdue = ecrit("Perdue", {**element, "rules": [regle, {"key": "ink", "var": "partie", "map": [[True, "red"]]}]}, {**cadre, "rules": [{"key": "angle", "var": "position", "map": [[0, 0]]}]},
                       {"id": "d9", "kind": "popup", "name": "Loupe", "x": 0, "y": 600, "w": 200, "h": 100, "rules": [{"key": "text", "var": "nom", "map": [["a", "b"]]}]})
        assert [x.get("rules") for x in perdue["panel"]["items"]] == [[regle], None, None]
    d = avec_ihm(projet(racine, {"Main": ([], [], VARIABLES, [element, texte])}, nom="Face"), {"on": True, "zone": ZONE, "stop": "stop"})
    assert cli("check", d)[0] == 0 and cli("gen", d)[0] == 0
    assert panel_de(genere(d, "main.cpp"))["items"] == [element, texte]


# --- ce que reçoit la fenêtre, ce qu'on en dit ------------------------------------------------------------------------------------

def test_ce_que_recoit_la_fenetre(tmp_path):
    """La fenêtre d'un programme reçoit les règles qui suivent une variable, sans la valeur du modèle qu'elles suivaient, et cette
    variable comme si un élément la montrait : une variable locale y entre, en indicateur ; celle qu'un autre élément règle reste une
    commande. Une règle qui attend n'y est pas. Une variable se nomme par son identifiant ou par son nom."""
    tourne = {"key": "angle", "var": "tenue", "value": "v2", "map": [[0, 0], [100, 90]]}
    d = vue_de(tmp_path, [forme({"key": "fill", "value": "v1", "map": [[True, "green"]]}, tourne), {"id": "seule", "kind": "shape", "x": 0, "y": 90, "rules": [{"key": "fill", "value": "v1", "map": []}]},
                          {**CORPS, "rules": [{"key": "invisible", "var": "marche", "map": [[False, True]]}]}, {"id": "bouton", "kind": "button", "var": "marche", "role": "control", "x": 200, "y": 0}],
               variables=[*VARIABLES, var("marche", "en marche", "bool", "local", False), var("tenue", "tenue", "f64", "local", 0.0), var("autre", "autre", "bool", "local", False)])
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    lue = vue_json(d)
    assert [x.get("rules") for x in lue["items"]] == [[{"key": "angle", "var": "tenue", "map": [[0, 0], [100, 90]]}], None, [{"key": "invisible", "var": "marche", "map": [[False, True]]}], None]
    assert {v["id"]: v["role"] for v in lue["variables"] if v["id"] in ("tenue", "marche", "autre")} == {"tenue": "indicator", "marche": "control"}, lue["variables"]
    nomme = vue_de(tmp_path, [{**CORPS, "rules": [{"key": "invisible", "var": "en marche", "map": [[False, True]]}]}], nom="Nom", variables=[*VARIABLES, var("marche", "en marche", "bool", "in", False)])
    assert verifie(nomme) == (0, [], []) and cli("gen", nomme)[0] == 0
    assert vue_json(nomme)["items"][0]["rules"][0]["var"] == "marche"


def test_ce_qui_ne_va_pas(tmp_path):
    """Une règle qui ne se lit pas est écartée, et l'outil le dit : pas de réglage, un réglage que l'élément n'a pas, une ligne qui n'en
    est pas une, une règle sur une fenêtre. Une variable absente, ou d'un type qu'une règle ne suit pas, est une erreur ; des lignes qui
    ne disent rien d'une variable de ce type, un avertissement."""
    dit = " : l'élément « forme » a une règle"
    cas = [
        (forme({"var": "ouverte", "map": []}), "remarque", dit + " qui ne dit pas son réglage (« key ») ou ses lignes (« map »). Elle est ignorée."),
        (forme({"key": "fill", "var": "ouverte"}), "remarque", dit + " qui ne dit pas son réglage (« key ») ou ses lignes (« map »). Elle est ignorée."),
        (forme({"key": "unit", "var": "ouverte", "map": [[True, "V"]]}), "remarque", dit + " sur « unit », un réglage qui ne suit pas une valeur sur cette sorte d'élément"),
        (forme({"key": "fill", "var": "ouverte", "map": [[True, "red"], [False], [False, 3], "x"]}), "remarque", "sa règle sur « Couleur du fond » a des lignes qui ne se lisent pas"),
        (forme({"key": "fill", "var": "partie", "map": [[True, "red"]]}), "erreur", "« Couleur du fond » de l'élément « forme » suit « partie »"),
        (forme({"key": "fill", "var": "courbe", "map": [[1, "red"]]}), "erreur", "un réglage suit un booléen, un nombre, un texte ou une énumération"),
        (forme({"key": "fill", "var": "ouverte", "map": [[1, "red"]]}), "avertissement", "aucune de ses lignes ne dit une valeur de ce type : il garde le réglage de sa fiche"),
        ({"id": "loupe", "kind": "popup", "x": 0, "y": 400, "w": 100, "h": 80, "rules": [{"key": "text", "var": "nom", "map": [["a", "b"]]}]}, "remarque", "sur « text », un réglage qui ne suit pas"),
    ]
    for k, (element, sorte, attendu) in enumerate(cas):
        code, sortie = cli("check", vue_de(tmp_path, [element], nom=f"P{k}"))
        assert code == (1 if sorte == "erreur" else 0), sortie
        assert attendu in sortie, (attendu, sortie)
    # Trop de règles, trop de lignes : les premières comptent.
    beaucoup = forme(*({"key": "fill", "var": "position", "map": [[n, "red"] for n in range(70)]} for _ in range(40)))
    d = vue_de(tmp_path, [beaucoup], nom="Trop")
    code, sortie = cli("check", d)
    assert code == 0 and "a plus de 32 règles. Les suivantes sont ignorées." in sortie and "ou plus de 64. Elles sont ignorées." in sortie, sortie
    assert cli("gen", d)[0] == 0
    lues = vue_json(d)["items"][0]["rules"]
    assert (len(lues), {len(x["map"]) for x in lues}) == (32, {64})


def test_les_images_qu_une_regle_nomme(tmp_path):
    """L'image que nomme une règle est une image de la vue : son absence se dit, et elle entre dans le programme."""
    point = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005050101a0f0a5d30000000049454e44ae426082")
    image = {"id": "photo", "kind": "image", "x": 0, "y": 0, "w": 60, "h": 60, "src": "a.png", "rules": [{"key": "src", "var": "ouverte", "map": [[True, "b.png"]]}]}
    d = vue_de(tmp_path, [image], fichiers={"a.png": point})
    assert "l'image « photo » nomme « b.png », qui n'est pas dans le dossier de la vue" in cli("check", d)[1]
    with open(os.path.join(d, "ihm", "principale", "b.png"), "wb") as f:
        f.write(point)
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0 and "b.png" in genere(d, "fl_ihm_page.cpp")


# --- dans un projet textuel ---------------------------------------------------------------------------------------------------------

# Un pupitre que jouent aussi la fenêtre de bureau (tests/test_vue_bureau_textuel.py) et, à peu près, l'éditeur (tests/test_ui_ihm_textuelle.py).
SUIVEURS = [
    {"id": "Opening", "kind": "slider", "x": 20, "y": 20, "w": 200, "max": 100, "default": 0, "on": "OnOpening"},
    {"id": "Mode", "kind": "select", "x": 20, "y": 90, "w": 200, "choices": ["Arrêt", "Marche", "Défaut"]},
    {"id": "Running", "kind": "led", "x": 20, "y": 160, "w": 200, "h": 30},
    {"id": "Butterfly", "kind": "shape", "x": 260, "y": 60, "w": 80, "h": 20, "fill": "gray", "rules": [
        {"key": "angle", "var": "Opening", "map": [[0, 90], [100, 0]]}, {"key": "fill", "var": "Running", "map": [[False, "red"], [True, "green"]]}]},
    {"id": "Said", "kind": "label", "x": 260, "y": 160, "text": "?", "rules": [{"key": "text", "var": "Mode", "map": [["v0", "à l'arrêt"], ["v1", "en marche"]]}]},
]
SUIVI = """#include "ui.h"
#include <stdio.h>
/* Au-dessus de la moitié, la vanne est ouverte ; tout en haut, le code écrit lui-même la couleur du volet. */
void OnOpening(const UiEvent *event)
{
    ui_set(UI_RUNNING, event->value > 50);
    ui_set(UI_MODE, event->value > 50 ? UI_MODE_MARCHE : UI_MODE_ARRET);
    if (event->value > 99) ui_set_prop_text(UI_BUTTERFLY, UI_PROP_FILL_COLOR, "blue");
    printf("%g\\n", event->value);
    fflush(stdout);
}
int main(void) { return ui_run(); }
"""


def test_dans_un_projet_textuel(tmp_path):
    """Dans l'IHM d'un projet textuel, un réglage suit la valeur d'un autre élément, que « var » désigne par son ID : le programme la
    reçoit comme celle d'une variable, un choix par son rang. Rien n'en paraît dans ui.h. Un ID que personne ne porte, un élément sans
    valeur ou qui en a plusieurs : l'outil le dit sans parler de variable, et le programme garde le réglage de la fiche."""
    d = pose_ihm(str(tmp_path / "Vanne"), {**ihm(SUIVEURS), "format": 17}, {"main.c": SUIVI})
    assert dits(d) == [] and cli("gen", d)[0] == 0
    lue = vue_json(d)
    assert {x["id"]: x.get("rules") for x in lue["items"]} == {e["id"]: e.get("rules") for e in SUIVEURS}
    sortes = {v["id"]: v["type"] for v in lue["variables"]}
    assert (sortes["Opening"], sortes["Running"]) == ("f64", "bool")
    assert [v["id"] for v in next(t for t in lue["types"] if t["name"] == sortes["Mode"])["values"]] == ["v0", "v1", "v2"]
    assert "rule" not in lit(d, "code", "ui.h").lower()
    faux = [
        {"key": "fill", "var": "Closing", "map": [[True, "red"]]}, {"key": "border", "var": "Wave", "map": [[1, "red"]]}, {"key": "angle", "var": "Title", "map": [[0, 0]]},
        {"key": "angle", "map": [[0, 0]]}, {"key": "borderWidth", "var": "Mode", "map": [["v1", 3]]},
    ]
    elements = [{**e, **({"rules": faux} if e["id"] == "Butterfly" else {})} for e in SUIVEURS] + [
        {"id": "Wave", "kind": "graph", "x": 20, "y": 220, "w": 200, "h": 120}, {"id": "Title", "kind": "label", "x": 20, "y": 360, "text": "Vanne"}]
    d = pose_ihm(str(tmp_path / "Faux"), {**ihm(elements), "format": 17}, {"main.c": SUIVI})
    sorte = "un réglage suit un élément qui vaut vrai ou faux, un nombre, un texte ou un choix"
    assert [m.split("(", 1)[0].strip() for _, m in dits(d)] == [
        f"« {nom} » de l'élément « Butterfly » suit « {de} » : {pourquoi}. Il garde celui de sa fiche."
        for nom, de, pourquoi in (("Couleur du fond", "Closing", "aucun élément n'a cet ID"), ("Couleur de la bordure", "Wave", sorte), ("Angle", "Title", sorte))], dits(d)
    assert {s for s, _ in dits(d)} == {"avertissement"} and cli("gen", d)[0] == 0
    assert next(x for x in vue_json(d)["items"] if x["id"] == "Butterfly")["rules"] == faux[-1:]
