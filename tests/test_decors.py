"""Les traits, les formes, les cadres en relief et l'horloge sans variable d'une face-avant, dans le cœur et dans le programme (après
la 0.62 ; format 14 des vues, format 55 des VI) : ce qui s'en enregistre, et le format qui monte alors ; ce que reçoivent la page du
programme et sa fenêtre de bureau ; le diagramme qui les règle, les cache, attend un clic sur eux ; le C++ généré, sans
avertissement ; et le programme qui tourne.

Leur dessin : dans la page d'un programme et dans les deux éditeurs, tests/test_ui_decors.py ; dans une fenêtre de bureau,
tests/test_vue_bureau_decors.py. Leurs réglages, un à un : tests/test_elements.py.

    python3 -m pytest tests/test_decors.py
"""
import json
import os
import re

from harness import Server
from test_arrays import strict
from test_core import cli, wire
from test_evenements import STOP, cadre as volet, fin, structure, tourne as boucle
from test_face_avant import genere, projet
from test_fenetres_ihm import choisit_bureau, enregistre
from test_gestes import annonce, bilan, geste, note
from test_ihm import OUI, ZONE, avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_proprietes import analyse, banc, prop, seul
from test_variables import var, wr
from test_vue_web import lit, verifie, vue, vue_json

# Un trait, une forme et un cadre qui se servent de tout ce qu'ils ont à eux, tels qu'une vue les enregistre.
TRAIT = {"id": "trait", "kind": "line", "x": 20, "y": 20, "w": 300, "h": 24, "way": "up", "ends": "both", "color": "red", "thick": 3, "dash": "dashdot", "relief": "flat", "shadow": True}
FORME = {"id": "forme", "kind": "shape", "x": 20, "y": 60, "w": 200, "h": 120, "figure": "arrow", "turn": "down", "fill": "amber", "fade": "#ffffff", "border": "#202020", "borderWidth": 2,
         "dash": "dot", "radius": 6, "shadow": True}
VIDE = {"id": "vide", "kind": "shape", "x": 240, "y": 60, "w": 90, "h": 90, "figure": "ellipse", "hollow": True, "relief": "etched"}
CADRE = {"id": "cadre", "kind": "frame", "x": 20, "y": 200, "w": 240, "h": 140, "text": "Réglages", "fill": "blue", "fade": "#102030", "borderWidth": 3, "dash": "double", "relief": "sunken", "shadow": True}
HORLOGE = {"id": "heure", "kind": "clock", "x": 340, "y": 60, "dial": "seven", "seconds": False}


def nomme(element, ident, nom):
    """Le même, sur la face-avant d'un VI : son identifiant et son ID."""
    return {**element, "id": ident, "name": nom}


FACE = [nomme(TRAIT, "d1", "Trait1"), nomme(FORME, "d2", "Forme1"), nomme(VIDE, "d3", "Forme2"), nomme(CADRE, "d4", "Cadre1"), nomme(HORLOGE, "d5", "Horloge1")]


def vue_des_decors(racine, elements, nom="P", noeuds=(), fils=(), variables=(STOP,)):
    """Un projet dont l'IHM est la vue dessinée de ces éléments."""
    return vue(projet(racine, {"Main": (list(noeuds), list(fils), list(variables))}, nom=nom), {"format": 14, "window": {"w": 500, "h": 360, "stop": "stop"}, "items": list(elements)}, {})


# --- ce qui s'en enregistre ---------------------------------------------------------------------------------------------------

def test_format_14_des_vues(tmp_path):
    """Une vue s'enregistre au format 14 dès qu'elle a un trait ou une forme : un outil plus ancien refuse de la lire, au lieu de les
    perdre. Le relief, l'ombre, le dégradé, le style du trait d'un cadre n'en demandent pas : un outil plus ancien les garde et
    dessine le cadre sans eux. Leurs réglages restent tels quels, dans le fichier et dans la page du programme, dont la fenêtre —
    une page ou une fenêtre de bureau — les dessine tous : il n'y a rien à redire."""
    d = vue_des_decors(tmp_path, [])
    with Server(workspace=str(tmp_path)) as srv:
        def ecrit(elements):
            code, res = srv.post("/api/view/save", {"project": "P", "model": {"window": {"w": 500, "h": 360}, "items": elements}, "digest": ""})
            assert code == 200, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))

        assert [ecrit([x])["format"] for x in (CADRE, TRAIT, FORME, VIDE, {**HORLOGE})] == [2, 14, 14, 14, 11]
        assert ecrit([{"id": "nu", "kind": "line", "x": 0, "y": 0}])["format"] == 14
        tous = [TRAIT, FORME, VIDE, CADRE, HORLOGE]
        assert ecrit(tous) == {"format": 14, "window": {"w": 500, "h": 360}, "items": tous}
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert vue_json(d)["items"] == tous
    choisit_bureau(d)
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert vue_json(d)["items"] == tous


def test_format_55_des_vi(tmp_path):
    """Un VI passe au format 55 dès que sa face-avant a un trait, une forme ou une horloge sans variable, et reste au 56 quand elle a
    aussi une autre fenêtre. Un cadre en relief, un indicateur montré en horloge n'en demandent pas. Chacun prend un ID du nom de sa
    sorte, comme les autres décors. Leurs réglages arrivent tels quels à la fenêtre du programme dont cette face-avant est l'IHM."""
    racine = str(tmp_path)
    fenetre = {"id": "d9", "kind": "popup", "name": "Loupe", "x": 0, "y": 600, "w": 200, "h": 100}
    with Server(workspace=racine) as srv:
        formats = [enregistre(srv, racine, f"V{k}", elements)["format"] for k, elements in enumerate(([FACE[0]], [FACE[1]], [FACE[4]], [FACE[1], fenetre], [fenetre]))]
        assert formats == [55, 55, 55, 56, 56]
        assert enregistre(srv, racine, "Cadre", [FACE[3]])["format"] < 47
        assert enregistre(srv, racine, "Style", [{"var": "nom", "style": "clock", "x": 0, "y": 0}])["format"] < 47
        vi = enregistre(srv, racine, "Tous", FACE)
        assert vi["format"] == 55 and vi["panel"]["items"] == FACE
        # Relu, puis enregistré de nouveau : le même.
        code, lu = srv.get("/api/vi?project=P&vi=Tous")
        assert code == 200 and lu["panel"]["items"] == FACE and srv.post("/api/vi/save", {"project": "P", "vi": "Tous", "data": lu})[0] == 200
        assert json.loads(lit(os.path.join(racine, "P"), "Tous.vi.json")) == vi
        sans = [{k: v for k, v in x.items() if k != "name"} for x in (*FACE, {**FACE[1], "id": "d6"})]
        assert [x["name"] for x in enregistre(srv, racine, "Noms", sans)["panel"]["items"]] == ["Trait1", "Forme1", "Forme2", "Cadre1", "Horloge1", "Forme3"]
    d = avec_ihm(projet(racine, {"Main": ([], [], [STOP], FACE)}, nom="Face"), {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 360}, "stop": "stop"})
    assert cli("check", d) == (0, "Projet « Face » : 1 VI, aucune erreur.\n") and cli("gen", d)[0] == 0
    assert panel_de(genere(d, "main.cpp"))["items"] == FACE
    strict(d, only=("main.cpp", "fl_ihm_page.cpp"))


# --- le diagramme les règle ---------------------------------------------------------------------------------------------------

def lit_tout(cles, cible, nid="P", y=40):
    """Un nœud qui lit ces réglages, { clé : type }, chacun dans un indicateur de son type : les nœuds, les fils, les variables."""
    noeuds = [prop(nid, 300, y, list(cles), cible), *(wr(f"w{nid}{k}", f"lu{nid}{k}", 620, y + 60 * k) for k in range(len(cles)))]
    vides = {"string": "", "i32": 0, "bool": False}
    return noeuds, [wire(100 * ord(nid[0]) + k, (nid, cle), (f"w{nid}{k}", "in")) for k, cle in enumerate(cles)], [var(f"lu{nid}{k}", f"lu {nid} {k}", t, "out", vides[t]) for k, t in enumerate(cles.values())]


def test_leurs_reglages_sur_le_diagramme(tmp_path):
    """Un nœud « Propriétés » lit et écrit tout ce que dit leur fiche : chaque réglage a son type, et part de ce que la fiche en dit,
    ou de sa valeur d'office. Un réglage d'une autre sorte se signale. Le C++ généré se compile sans un avertissement."""
    tous = [TRAIT, FORME, VIDE, CADRE, HORLOGE]
    # L'élément, puis chaque réglage : son type, son nom, ce que le programme en lit tant que rien ne l'a écrit.
    lus = {"trait": {"way": ("string", "Direction", '"up"'), "ends": ("string", "Pointes de flèche", '"both"'), "color": ("string", "Couleur", '"red"'), "thick": ("i32", "Épaisseur du trait", "3"),
                     "dash": ("string", "Style du trait", '"dashdot"'), "relief": ("string", "Relief", '"flat"'), "shadow": ("bool", "Ombre", "true")},
           "vide": {"figure": ("string", "Forme", '"ellipse"'), "turn": ("string", "Pointe", '""'), "hollow": ("bool", "Sans fond", "true"), "fade": ("string", "Dégradé vers", '""'),
                    "borderWidth": ("i32", "Épaisseur de la bordure", "-1"), "dash": ("string", "Style du trait", '"solid"'), "relief": ("string", "Relief", '"etched"'), "shadow": ("bool", "Ombre", "false")},
           "cadre": {"relief": ("string", "Relief", '"sunken"'), "fade": ("string", "Dégradé vers", '"#102030"'), "dash": ("string", "Style du trait", '"double"')}}
    en_cpp = {"string": "std::string", "i32": "int32_t", "bool": "bool"}
    for nom, cles in lus.items():
        noeuds, fils, variables = lit_tout({c: t for c, (t, _, _) in cles.items()}, {"element": nom})
        d = vue_des_decors(tmp_path, tous, f"Lit_{nom}", noeuds, fils, [STOP, *variables])
        assert bilan(d) == (0, []) and cli("gen", d)[0] == 0, bilan(d)
        lues = re.findall(rf'flrt::property<([\w:]+)>\("#{nom}\.(\w+)", "(.+?) de l\'élément « {nom} »", (.+?)\)\.get\(\)', genere(d, "face_Main.cpp"))
        assert {c: (t, dit, vaut) for t, c, dit, vaut in lues} == {c: (en_cpp[t], dit, vaut) for c, (t, dit, vaut) in cles.items()}
        strict(d, only=("face_Main.cpp",))
    # Écrits, chacun avec une constante du sien ; « Forme » n'est pas un réglage d'un trait, ni « Texte » celui d'une forme.
    noeuds, fils, variables = seul(["=figure", "=turn", "=fade", "=dash", "=relief", "=x", "=w"], {"element": "forme"})
    d = vue_des_decors(tmp_path, tous, "Ecrit", noeuds, fils, [STOP, *variables])
    assert bilan(d) == (0, []) and cli("gen", d)[0] == 0, bilan(d)
    assert set(re.findall(r'property<([\w:]+)>\("#forme\.(\w+)"', genere(d, "face_Main.cpp"))) == {("std::string", c) for c in ("figure", "turn", "fade", "dash", "relief")} | {("int32_t", c) for c in ("x", "w")}
    strict(d, only=("face_Main.cpp",))
    for nom, cible, cle, dit in (("Trait", "trait", "figure", "« Forme » n'est pas un réglage de l'élément « trait » (un trait)"),
                                 ("Texte", "forme", "text", "« Texte » n'est pas un réglage de l'élément « forme » (une forme)"),
                                 ("Epais", "vide", "thick", "« Épaisseur du trait » n'est pas un réglage de l'élément « vide » (une forme)")):
        code, dits = bilan(vue_des_decors(tmp_path, tous, nom, [prop("P", 300, 40, [cle], {"element": cible})]))
        assert code == 0 and len(dits) == 1 and dits[0].startswith(f"avertissement [Main / P] : {dit} : cette ligne ne change rien"), dits
    # Sur une face-avant, le décor se vise par son identifiant, et se nomme par son ID.
    morceaux = [lit_tout({"thick": "i32", "way": "string"}, {"decor": "d1"}, "P"), lit_tout({"figure": "string"}, {"decor": "d2"}, "Q", 240), lit_tout({"dial": "string"}, {"decor": "d5"}, "R", 340)]
    noeuds, fils, variables = ([x for m in morceaux for x in m[k]] for k in range(3))
    d = avec_ihm(projet(tmp_path, {"Main": (noeuds, fils, [STOP, *variables], FACE)}, nom="Face"), {"on": True, "zone": ZONE, "stop": "stop"})
    assert bilan(d) == (0, []) and cli("gen", d)[0] == 0, bilan(d)
    cpp = genere(d, "face_Main.cpp")
    for attendu in ('<int32_t>("#d1.thick", "Épaisseur du trait du décor « Trait1 »", 3)', '<std::string>("#d1.way", "Direction du décor « Trait1 »", "up")',
                    '<std::string>("#d2.figure", "Forme du décor « Forme1 »", "arrow")',
                    '<std::string>("#d5.dial", "Affichage du décor « Horloge1 »", "seven")'):
        assert "flrt::property" + attendu in cpp, (attendu, cpp)
    assert analyse(tmp_path, "Face")["diagnostics"] == []


def test_un_clic_sur_eux(tmp_path, lance):
    """Un trait, une forme, un cadre laissent passer la souris vers ce qui est derrière eux — sauf si le programme attend un clic de l'un
    d'eux : un cadre d'une structure d'événements, un VI de rappel. Rien n'est alors à redire, et le programme reçoit l'endroit du
    clic. Ils ne prennent pas le clavier : attendre une touche d'eux se signale, comme d'un texte."""
    attend = [volet([geste("click", element="forme")], *note(0, "x", "y")), volet([geste("double", element="trait")], *note(1)), volet([geste("click", element="fin")], *fin(9))]
    variables = [STOP, *(var(nom, nom, "i32", "out", 0) for nom in ("x", "y", "compte"))]
    elements = [TRAIT, {**FORME, "onDouble": "Rappel"}, {"id": "fin", "kind": "shape", "x": 240, "y": 60}, {"id": "compte", "kind": "field", "var": "compte", "x": 0, "y": 300}]
    d = vue(projet(tmp_path, {"Main": ([boucle([structure(attend)], [])], [], variables), "Rappel": ([], [], [])}, nom="Clic"),
            {"format": 14, "window": {"w": 500, "h": 360, "stop": "stop"}, "vars": [{"var": "x"}, {"var": "y"}], "items": elements}, {})
    code, dits = bilan(d)
    assert code == 0 and [x for x in dits if "attend" in x or "clic" in x] == [], dits
    construit(d)
    i = lance(programme(d), env=VITE)
    assert annonce(i, "#forme", "click", x=12, y=34) == OUI
    i.attend(lambda x: x.valeurs.get("compte") == 1)
    assert (i.valeurs["x"], i.valeurs["y"]) == (12, 34)
    assert annonce(i, "#trait", "double", x=1, y=2) == OUI
    i.attend(lambda x: x.valeurs.get("compte") == 2)
    assert annonce(i, "#fin", "click", x=0, y=0) == OUI
    i.attend(lambda x: x.fini)
    touche = [volet([geste("key", element=nom)], *fin(k)) for k, nom in enumerate(("trait", "forme"))]
    d = vue_des_decors(tmp_path, [TRAIT, FORME], "Touche", [boucle([structure(touche)], [])])
    dits = [x for x in bilan(d)[1] if "touche" in x]
    assert len(dits) == 2 and all(x.startswith("avertissement [Main / E]") for x in dits), bilan(d)


def test_dans_le_programme(tmp_path, lance):
    """Le programme qui tourne : un nœud lit d'abord ce que dit la fiche d'un trait — sa couleur, sa largeur —, puis ce que le diagramme
    y écrit ; un réglage qu'il écrit part à la fenêtre avec l'état. Il en va de même sur une face-avant."""
    noeuds, fils, variables, _ = banc({"element": "trait"}, lues=("color", "x", "w"), ecrites=("color", "w"))
    vues = {"Vue": (vue_des_decors(tmp_path, [TRAIT, FORME], "Vue", noeuds, fils, variables), "#trait")}
    noeuds, fils, variables, _ = banc({"decor": "d1"}, lues=("color", "x", "w"), ecrites=("color", "w"))
    face = [*FACE, *({"var": v["id"], "x": 0, "y": 400 + 40 * k} for k, v in enumerate(variables))]
    vues["Face"] = (avec_ihm(projet(tmp_path, {"Main": (noeuds, fils, variables, face)}, nom="Face"), {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 1000}, "stop": "stop"}), "#d1")
    for nom, (d, cible) in vues.items():
        construit(d)
        i = lance(programme(d), env=VITE)
        i.attend(lambda x: x.valeurs.get("tours", 0) >= 3)
        assert (i.valeurs["lu_unite"], i.valeurs["lu_place"]) == ("red", 300) and not [k for k in i.valeurs if "." in k], (nom, i.valeurs)
        for cle, valeur in (("texte", "#00ff00"), ("chiffres", 120), ("ecrire", True)):
            assert i.regle(cle, valeur)[1]["ok"] is True, (nom, cle)
        i.attend(lambda x: (x.valeurs.get(cible + ".color"), x.valeurs.get(cible + ".w"), x.valeurs.get("lu_unite")) == ("#00ff00", 120, "#00ff00"))
        assert i.regle("stop", True)[1]["ok"] is True
        i.attend(lambda x: x.fini)
