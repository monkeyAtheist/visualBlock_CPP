"""Les familles de design dans la fenêtre de bureau d'une vue (après la 0.62) — Encre, Moderne, Relief, Pupitre, Néon. Un programme compilé
une fois, joué sur un écran virtuel par le pilote de la fenêtre (tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit
ce qu'il faut pour cela).

Une famille est du code des deux côtés : une feuille de style dans la page (web/style.css), des tracés dans la fenêtre
(resources/desktop_transport.cpp). Ici, les deux dessinent les mêmes planches — chaque forme, une colonne par famille —, et leurs
images se comparent élément par élément, dans les deux thèmes, à l'échelle un et au double : au repos, réglées d'un fond, d'une
bordure, de lettres, puis enfoncées, un menu déroulé ; et quatre fois plus grandes, pour ce qu'un pixel cache. Enfin ce qu'une image
ne dit pas : la famille que le diagramme change pendant que le programme tourne, une famille que personne ne connaît.

La liste des familles et leur réglage : tests/test_familles.py ; la page d'un programme et les deux éditeurs : tests/test_ui_familles.py.

    python3 -m pytest tests/test_vue_bureau_familles.py
"""
import json
import os
import re
import types

import pytest

from test_core import wire
from test_face_avant import TYPES, projet
from test_familles import FAMILLES, TABLE
from test_proprietes import prop
from test_structures import struct
from test_variables import rd, var
from test_vue_bureau import a_l_ecran, construit, diagramme_de_tout, ecran_virtuel, elements_de_tout, joue, poste  # noqa: F401 (poste : pris par son nom)
from test_vue_bureau_decors import CARREAU, difference, page_qui_dessine, part  # noqa: F401
from test_vue_web import POINT_PNG, verifie, vue, vue_json

PIL = pytest.importorskip("PIL.Image")
ImageChops = pytest.importorskip("PIL.ImageChops")
ImageFilter = pytest.importorskip("PIL.ImageFilter")
ECRANS = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}, {"id": "trois", "title": "Trois"}]
PAS, BORD = 230, 16                # la largeur d'une colonne, une par famille, et la marge de la planche

# --- le programme ----------------------------------------------------------------------------------------------------------

# Ce que le diagramme change de famille : un cadran, un panneau, une fenêtre.
CIBLES = {"cadran": {"element": "cadran"}, "boite": {"element": "boite"}, "dedans": {"element": "dedans"}}


def diagramme():
    """Celui du programme « Tout » (tests/test_vue_bureau.py), qui recopie chaque entrée dans une sortie ; et, tant que « changer » est
    vrai, trois nœuds « Propriétés » écrivent la famille de trois éléments. Rien n'écrit « photo » : il n'y a pas d'image."""
    (boucle,), fils, variables = diagramme_de_tout()
    dedans = boucle["frames"][0]
    ecrits = [rd("rf", "famille", 20, 20), *(prop("P" + n, 200, 20 + 100 * k, ["=design"], cible) for k, (n, cible) in enumerate(CIBLES.items()))]
    dedans["nodes"] += [rd("rc", "changer", 40, 2000), struct("F", "case", 40, 2060, 420, 360, frames=[
        (ecrits, [wire(k, ("rf", "out"), ("P" + n, "=design")) for k, n in enumerate(CIBLES)]), ([], [])])]
    dedans["wires"] += [wire(900, ("rc", "out"), ("F", "sel"))]
    boucle["h"] = 2500
    return [boucle], fils, [*variables, var("famille", "famille", "string", "in", "neon"), var("changer", "changer", "bool", "in", False), var("photo", "photo", "image", "out")]


# De quoi emporter dans le programme tout ce que montrent les planches : choisir un fichier, une page, des fenêtres.
AUTRES = [{"id": "chemin", "kind": "text", "var": "a_mot", "browse": "open", "x": 20, "y": 620}, {"id": "dossier", "kind": "files", "var": "a_mot", "x": 20, "y": 700},
          {"id": "page", "kind": "web", "var": "s_mot", "x": 300, "y": 700}, {"id": "image", "kind": "picture", "var": "photo", "x": 500, "y": 700}, {"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 700, "y": 700},
          {"id": "boite", "kind": "panel", "x": 700, "y": 900}, *({"id": n, "kind": "popup", "parent": "!main", "x": 0, "y": 1100, "shown": True} for n in ("dedans", *("fen_" + f for f in FAMILLES)))]


@pytest.fixture(scope="module")
def familles(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Familles », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = projet(str(tmp_path_factory.mktemp("familles")), {"Main": diagramme()}, types=TYPES, nom="Familles")
    vue(d, {"format": 15, "window": {"title": "Familles", "w": 900, "h": 600, "stop": "arreter", "kind": "desktop"},
            "items": [*({k: v for k, v in e.items() if k != "screen"} for e in elements_de_tout() if e["kind"] not in ("nav", "goto", "html")), *AUTRES]}, {"logo.png": POINT_PNG})
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == [] and len(avertissements) == 1 and "le cadre web « page » ne montre pas sa page" in avertissements[0], (erreurs, avertissements)
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@pytest.fixture(scope="module")
def ecran():
    """Un écran où tient une planche deux fois plus grande, ou quatre."""
    yield from ecran_virtuel(2600, 2400)


@pytest.fixture
def jeu(familles, ecran, tmp_path):
    """Joue un scénario dans la fenêtre de « Familles » ; elements : ce qu'elle montre."""
    passes = []

    def jouer(scenario, elements, w, h, theme="clair", echelle=1, args=ARGUMENTS, **reglages):
        modele = {**json.loads(json.dumps(familles.vue)), "items": elements, "w": w, "h": h, "screens": ECRANS}
        env = {**({"FILAIRE_BUREAU_THEME": "dark"} if theme == "sombre" else {}), **({"FILAIRE_BUREAU_ECHELLE": str(echelle)} if echelle != 1 else {}), **reglages}
        p = joue(ecran, tmp_path / str(len(passes)), familles.exe, scenario, *args, env=env, vue=modele)
        assert p.code == 0, p.erreurs
        passes.append(p)
        return p
    return jouer


# --- les planches ----------------------------------------------------------------------------------------------------------

# Ce que valent les variables : les entrées par la ligne de commande, les sorties du diagramme, qui les recopie.
VALEURS = {"marche": False, "option": True, "pct": 72, "entier": 42, "simple": 1.5, "reel": 1798641015, "mot": "Bonjour", "notes": "Une ligne\nUne autre, plus longue que son champ\nTrois", "couleur": "v2",
           "mots": ["un", "deux", "trois"], "serie": [1, 4, 2, 8, 5, 7], "mat": [[1, 2], [3, 4.5]], "point": {"f1": 0, "f2": 1.5}, "pts": [{"f1": k, "f2": y} for k, y in enumerate((0, 2, 1, 3))]}
ARGUMENTS = ["--marche=false", "--option=true", "--taux=72", "--entier=42", "--simple=1.5", "--reel=1798641015", "--mot=Bonjour", "--notes=" + VALEURS["notes"]]
SEUILS = {"max": 100, "zones": [{"from": 40, "color": "amber"}, {"from": 65, "color": "red"}]}
PAGES = [{"id": "a", "title": "Page"}, {"id": "b", "title": "Mesures"}, {"id": "c", "title": "Fin"}]
MENUS = [{"id": "f", "title": "Fichier", "items": [{"id": "o", "title": "Ouvrir"}, {"id": "s1", "sep": True}, {"id": "q", "title": "Quitter"}]}, {"id": "un", "title": "Un", "to": "un"},
         {"id": "x", "title": "Absent", "to": "absent"}]


def des_booleens():
    return [(14, {"kind": "button", "var": "a_marche", "w": 96, "text": "Marche"}), (14, {"kind": "button", "var": "a_option", "x": 108, "w": 96, "text": "Marche", "action": "switch-press"}),
            (62, {"kind": "lit", "var": "a_marche", "w": 96, "text": "Pompe"}), (62, {"kind": "lit", "var": "a_option", "x": 108, "w": 96, "text": "Pompe"}),
            *((y, {"kind": forme, "var": v, "x": x, "w": 100}) for y, forme in ((110, "switch"), (166, "rocker"), (226, "toggle")) for x, v in ((0, "a_marche"), (108, "a_option"))),
            (306, {"kind": "check", "var": "a_marche", "w": 66}), (306, {"kind": "check", "var": "a_option", "x": 72, "w": 66}), (306, {"kind": "check", "var": "s_option", "x": 144, "w": 66}),
            (360, {"kind": "led", "var": "s_marche", "w": 66}), (360, {"kind": "led", "var": "s_option", "x": 72, "w": 66}),
            (360, {"kind": "led", "var": "s_option", "x": 144, "w": 66, "shape": "square", "color": "amber"}),
            (416, {"kind": "lit", "var": "a_option", "w": 96, "text": "Pompe", "color": "amber"}), (416, {"kind": "lit", "var": "a_marche", "x": 108, "w": 96, "text": "Pompe", "color": "#8a2be2"})]


def des_niveaux():
    s = {"var": "s_pct"}
    return [(14, {"kind": "bar", **s, "w": 200, "max": 100}), (58, {"kind": "bar", **s, "w": 200, "max": 100, "scale": True, "mark": 40}),
            (116, {"kind": "bar", **s, "w": 200, "h": 60, "scale": True, **SEUILS, "paint": "zones"}), (190, {"kind": "bar", **s, "w": 60, "h": 170, "dir": "v", "scale": True, "mark": 80, **SEUILS}),
            (190, {"kind": "tank", **s, "x": 66, "w": 74, "h": 170, "max": 100, "scale": True, "mark": 30}), (190, {"kind": "thermo", **s, "x": 146, "w": 60, "h": 170, "max": 100, "scale": True, "mark": 80}),
            (372, {"kind": "tank", **s, "w": 64, "h": 150, "lid": "flat", "hideLabel": True, **SEUILS, "paint": "blend"}), (372, {"kind": "tank", **s, "x": 70, "w": 64, "h": 150, "max": 100, "lid": "dome", "hideLabel": True}),
            (372, {"kind": "bar", **s, "x": 142, "w": 66, "h": 150, "dir": "v", "hideLabel": True, "readout": False, **SEUILS, "paint": "zones"}),
            (530, {"kind": "thermo", **s, "w": 64, "h": 130, "hideLabel": True, **SEUILS}), (530, {"kind": "thermo", **s, "x": 70, "w": 64, "h": 130, "hideLabel": True, **SEUILS, "paint": "blend"})]


def des_cadrans():
    return [(14, {"kind": "gauge", "var": "s_simple", "w": 104, "h": 100, "max": 2, "unit": "bar"}), (14, {"kind": "gauge", "var": "s_pct", "x": 110, "w": 104, "h": 100, "mark": 80, "hideLabel": True, **SEUILS}),
            (124, {"kind": "gauge", "var": "s_pct", "w": 214, "h": 170, "mark": 30, "unit": "%", **SEUILS}), (304, {"kind": "knob", "var": "a_simple", "w": 104, "h": 110, "max": 2}),
            (304, {"kind": "knob", "var": "a_pct", "x": 110, "w": 104, "h": 110, "mark": 30, "readout": False, **SEUILS}),
            (424, {"kind": "clock", "var": "s_reel", "w": 104, "h": 124}), (424, {"kind": "clock", "var": "s_reel", "x": 110, "w": 104, "h": 124, "numerals": True, "date": True, "seconds": False})]


def des_afficheurs():
    return [(14, {"kind": "clock", "var": "s_reel", "w": 214, "h": 60, "dial": "seven"}), (82, {"kind": "clock", "var": "s_reel", "w": 214, "h": 90, "dial": "seven", "date": True, "color": "green"}),
            (180, {"kind": "clock", "var": "s_reel", "w": 104, "h": 60, "dial": "digits"}), (180, {"kind": "seven", "var": "s_entier", "x": 110, "w": 104, "places": 4}),
            (262, {"kind": "seven", "var": "s_simple", "w": 104, "unit": "bar", "ghost": False, "color": "amber"}), (262, {"kind": "big", "var": "s_pct", "x": 110, "w": 104, "h": 70, "color": "green"}),
            (346, {"kind": "slider", "var": "a_pct", "w": 156, "max": 100}), (346, {"kind": "slider", "var": "a_pct", "x": 164, "w": 50, "h": 130, "max": 100, "dir": "v", "hideLabel": True}),
            (400, {"kind": "slider", "var": "a_pct", "w": 104, "max": 100}), (484, {"kind": "big", "var": "s_reel", "w": 200, "font": "mono"}),
            (560, {"kind": "big", "var": "s_reel", "w": 200, "h": 70, "unit": "s", "font": "mono"})]      # coupés, dans une police qui n'a qu'une sorte de chiffres


def des_champs():
    return [(14, {"kind": "field", "var": "a_entier", "w": 104}), (14, {"kind": "field", "var": "s_entier", "x": 110, "w": 104, "unit": "tr/min"}), (66, {"kind": "field", "var": "a_simple", "w": 104, "h": 60}),
            (66, {"kind": "text", "var": "s_mot", "x": 110, "w": 104}), (134, {"kind": "text", "var": "a_mot", "w": 156}), (184, {"kind": "text", "var": "a_mot", "w": 156, "browse": "open"}),
            (234, {"kind": "select", "var": "a_couleur", "w": 104}), (234, {"kind": "field", "var": "s_couleur", "x": 110, "w": 104}),
            (284, {"kind": "text", "var": "a_notes", "w": 104, "h": 90, "lines": 3}), (284, {"kind": "text", "var": "s_notes", "x": 110, "w": 104, "h": 90, "lines": 3}),
            (384, {"kind": "group", "var": "a_point", "w": 124}), (384, {"kind": "group", "var": "s_point", "x": 130, "w": 84}), (496, {"kind": "text", "var": "a_pts", "w": 150})]   # la dernière ne se règle pas : une entrée, qu'on lit


def des_listes():
    branches = [{"title": "Bonjour", "id": "Bonjour", "open": True, "items": [{"title": "Deux", "id": "deux"}, {"title": "Trois", "id": "trois"}]}, {"title": "Quatre", "id": "quatre"}]
    # Chacun a la place de tout montrer : Chromium cache les barres de défilement d'une page qu'on pilote, la fenêtre a les siennes.
    return [(14, {"kind": "list", "var": "s_mots", "w": 104, "h": 150}), (14, {"kind": "list", "var": "s_serie", "x": 110, "w": 104, "h": 150}), (174, {"kind": "table", "var": "a_mat", "w": 222, "h": 130}),
            (314, {"kind": "table", "var": "s_mots", "w": 108, "h": 126, "head": True, "cols": [{"id": "0", "title": "Nom", "w": 60}]}),
            (314, {"kind": "tree", "var": "a_mot", "x": 114, "w": 104, "h": 126, "nodes": branches, "unfolded": True}),
            (450, {"kind": "graph", "var": "s_serie", "w": 214, "h": 150, "xLabel": "rang", "yLabel": "valeur"}), (610, {"kind": "graph", "var": "s_serie", "w": 104, "h": 100, "plot": "bar", "hideLabel": True}),
            (610, {"kind": "picture", "var": "photo", "x": 110, "w": 104, "h": 100})]


def des_decors():
    return [(14, {"kind": "goto", "w": 104, "h": 30, "text": "Aller", "to": "deux"}), (14, {"kind": "goto", "x": 110, "w": 104, "h": 30, "text": "Absent", "to": "absent"}), (56, {"kind": "nav", "w": 214, "h": 30}),
            (98, {"kind": "panel", "w": 104, "h": 80, "text": "Panneau"}), (98, {"kind": "panel", "x": 110, "w": 104, "h": 80}), (190, {"kind": "tabs", "w": 214, "h": 90, "pages": PAGES}),
            (292, {"kind": "tabs", "w": 214, "h": 90, "pages": PAGES[:2], "side": "left"}), (394, {"kind": "tabs", "w": 60, "h": 80, "pages": [{"id": "a", "title": "A"}], "side": "bottom"}),
            (394, {"kind": "tabs", "x": 66, "w": 148, "h": 80, "pages": [{"id": "a", "title": "A"}, {"id": "b", "title": "B"}], "side": "right"}), (486, {"kind": "menu", "w": 214, "h": 30, "menus": MENUS}),
            (528, {"kind": "menu", "w": 100, "h": 70, "menus": MENUS[:2], "dock": "left"}), (528, {"kind": "nav", "x": 110, "w": 104, "h": 98, "dir": "v"}),
            (640, {"kind": "popup", "w": 180, "h": 50, "text": "Réglages", "parent": "!main", "shown": True})]


PLANCHES = {"booleens": des_booleens, "niveaux": des_niveaux, "cadrans": des_cadrans, "afficheurs": des_afficheurs, "champs": des_champs, "listes": des_listes, "decors": des_decors}


def planche(lignes, familles=FAMILLES, pas=PAS, **reglages):
    """La largeur, la hauteur et les éléments d'une planche : les mêmes lignes — (la hauteur où l'élément est posé, ses réglages) — dans une
    colonne par famille. reglages : ce qu'on règle en plus à chacun, quand sa forme le prend."""
    elements = []
    for c, famille in enumerate(familles):
        for k, (y, e) in enumerate(lignes):
            prises = {**TABLE["forms"], **TABLE["decors"]}[e["kind"]]["keys"] + TABLE["common"]
            x = BORD + pas * c + e.get("x", 0)
            elements.append({"id": ("fen_" + famille) if e["kind"] == "popup" else f"{famille}_{k}", "design": famille, **e, **{c_: v for c_, v in reglages.items() if c_ in prises}, "x": x, "y": y})
            if e["kind"] == "popup":
                elements[-1]["at"] = [x, y]
    return BORD + pas * len(familles), max(e["y"] + e.get("h", 60) for e in elements) + 40, elements


def de_la_page(familles):
    """Ce que la page doit savoir d'un programme pour dessiner ses éléments : ses variables, ses types, ses valeurs, ses écrans."""
    valeurs = {cote + "_" + nom: v for nom, v in VALEURS.items() for cote in "as"}
    return {"variables": familles.vue["variables"], "types": familles.vue.get("types", []), "values": valeurs, "screens": ECRANS}



# --- la mesure -------------------------------------------------------------------------------------------------------------

def mesures(page, fenetre, boites, echelle, carreau=None):
    """Pour chaque élément, de combien de ses points, sur cent, les deux images diffèrent : nettement (de plus de 60 sur une couleur),
    dans sa boîte ; à peine (de plus de 8), et jusqu'à huit pixels autour d'elle, où va une ombre, une lueur ; dans le pire de ses
    carreaux de 24 pixels, pour ce que sa taille noierait ; carreau : un autre côté, en points de l'image. L'anticrénelage de deux moteurs
    passe (tests/test_vue_bureau_decors.py) : ce sont surtout des lettres, avec une carte graphique ou sans."""
    ecarts, lues = difference(page, fenetre, True), {}
    for nom, (x, y, w, h) in boites.items():
        en_points = lambda marge: [int(round(v * echelle)) for v in (x - marge, y - marge, w + 2 * marge, h + 2 * marge)]      # noqa: B023, E731
        (gauche, haut, large, grand), cote = en_points(8), carreau or CARREAU * echelle
        carreaux = [part(ecarts, i, j, min(cote, gauche + large - i), min(cote, haut + grand - j), 12)
                    for j in range(haut, haut + grand - cote // 3, cote) for i in range(gauche, gauche + large - cote // 3, cote)]
        lues[nom] = (part(ecarts, *en_points(0), 60), part(ecarts, gauche, haut, large, grand, 8), max(carreaux))
    return lues


# Ce qu'un élément peut s'écarter de la page, dans chacune des trois mesures : un peu plus que ce que donnent deux dessins justes.
# Où il en faut davantage, Encre s'écarte autant : les rangées d'une liste d'indicateurs sont, dans la fenêtre, un demi-pixel plus
# hautes, des lettres y tombent un demi-pixel plus loin, le bord d'un onglet, d'un réservoir, un trait d'un pixel et demi entre deux
# points ; les « : » d'une heure n'y ont pas la hauteur que leur donne une page.
D_OFFICE = (1, 1.6, 8)
PLUS_LARGES = {"big": (1.7, 2.1, 14), "bar": (1.4, 3.2, 14), "tank": (1.6, 1.8, 8), "thermo": (2, 3, 18), "clock": (3.1, 2.7, 13), "text": (1.6, 2.4, 12), "group": (1.7, 1.6, 12), "nav": (1.2, 1.6, 8), "tabs": (2.1, 2.4, 15),
               "menu": (1.8, 2.3, 8), "list": (1.4, 6.4, 26)}


def autres_dessins(page, p, nom, elements, echelle):
    """Les éléments que la fenêtre ne dessine pas comme la page : {élément : ce qui diffère}. Encre a les essais de sa forme."""
    fenetre = PIL.open(os.path.join(p.dossier, nom + ".bmp")).convert("RGB")
    assert fenetre.size == page.size, (fenetre.size, page.size)
    lus = p.etat("vu")["items"]
    boites = {e["id"]: lus[e["id"]]["rect"] for e in elements if e["design"] != "ink"}
    formes, trop = {e["id"]: e["kind"] for e in elements}, {}
    for ident, trois in mesures(page, fenetre, boites, echelle).items():
        if any(n > limite for n, limite in zip(trois, PLUS_LARGES.get(formes[ident], D_OFFICE))):
            trop[ident] = tuple(round(n, 1) for n in trois)
    return trop


# --- au repos ----------------------------------------------------------------------------------------------------------------

@a_l_ecran
@pytest.mark.parametrize("theme, echelle", [("clair", 1), ("sombre", 2)], ids=["clair", "sombre-double"])
@pytest.mark.parametrize("nom", PLANCHES)
def test_chaque_famille_est_celle_de_la_page(familles, jeu, page_qui_dessine, nom, theme, echelle):  # noqa: F811
    """Chaque forme, dans chaque famille, est dans la fenêtre ce qu'elle est dans la page ; et sa famille ne change ni sa place, ni sa
    largeur."""
    w, h, elements = planche(PLANCHES[nom]())
    p = jeu("attendre:300\netat:vu\ncapture:vu\nfermer", elements, w, h, theme, echelle)
    page = page_qui_dessine(elements, w, h, theme, echelle, **de_la_page(familles))
    assert autres_dessins(page, p, "vu", elements, echelle) == {}, (nom, theme, echelle)
    poses = [e for e in elements if e["kind"] != "popup"]                                    # d'une fenêtre, on lit aussi le trait
    assert {e["id"]: p.etat("vu")["items"][e["id"]]["rect"][:3] for e in poses} == {e["id"]: [e["x"], e["y"], e["w"]] for e in poses}


# --- de près -----------------------------------------------------------------------------------------------------------------

# Ce qu'une planche ne montre qu'à un ou deux pixels près — un anneau, un dégradé, un petit arrondi, le bout d'un trait —, quatre fois
# plus grand : des dessins seuls, sans libellé ni état. Une quatrième mesure y cherche leur pire endroit : un carré de neuf points,
# qu'on promène sur eux.
LOUPE = 4
# Une barre s'arrête un tiers de pixel plus tôt : la place de ses chiffres s'y mesure autrement. Les petites lettres d'une date, d'une
# graduation n'y tombent pas toutes au même endroit ; et sans carte graphique, un trait sombre laisse un filet le long d'un fond sombre.
VU_DE_PRES = (0.5, 0.6, 12, 35)
A_LA_LOUPE = {"bar": (0.5, 1.2, 12, 35), "clock": (0.5, 0.6, 30, 75), "gauge": (0.5, 0.6, 12, 55), "menu": (0.5, 0.8, 12, 35), "popup": (0.5, 1.1, 12, 35), "text": (1.5, 1.1, 18, 53)}
DE_PRES = {
    "commandes": [(10, {"kind": "led", "var": "s_marche", "w": 34}), (10, {"kind": "led", "var": "s_option", "x": 40, "w": 34}), (10, {"kind": "led", "var": "s_option", "x": 80, "w": 34, "shape": "square", "color": "amber"}),
                  *((y, {"kind": forme, "var": v, "x": x, "w": 70, "text": "OK"}) for y, forme in ((56, "lit"), (102, "button"), (148, "switch"), (188, "rocker"), (232, "toggle")) for x, v in ((0, "a_marche"), (76, "a_option"))),
                  (296, {"kind": "check", "var": "a_marche", "w": 34}), (296, {"kind": "check", "var": "a_option", "x": 40, "w": 34}), (336, {"kind": "slider", "var": "a_pct", "w": 146, "max": 100}), (384, {"kind": "text", "var": "a_pts", "w": 66})],
    "matieres": [(10, {"kind": "gauge", "var": "s_pct", "w": 72, "h": 72, "max": 100, "readout": False}), (10, {"kind": "knob", "var": "a_pct", "x": 76, "w": 72, "h": 72, "max": 100, "readout": False}),
                 (90, {"kind": "clock", "var": "s_reel", "w": 72, "h": 72}), (90, {"kind": "thermo", "var": "s_pct", "x": 76, "w": 50, "h": 110, "max": 100, "mark": 80}),
                 (206, {"kind": "tank", "var": "s_pct", "w": 60, "h": 100, "max": 100, "lid": "dome", "mark": 40}), (206, {"kind": "tank", "var": "s_pct", "x": 70, "w": 60, "h": 100, "lid": "flat", **SEUILS, "paint": "blend"}),
                 (312, {"kind": "bar", "var": "s_pct", "w": 146, "h": 30, "max": 100, "mark": 40}), (342, {"kind": "bar", "var": "s_pct", "w": 146, "h": 30, **SEUILS, "paint": "zones"})],
    "ecritures": [(10, {"kind": "clock", "var": "s_reel", "w": 146, "h": 70, "dial": "seven", "date": True, "color": "green"}), (88, {"kind": "seven", "var": "s_entier", "w": 72, "h": 60, "unit": "bar", "places": 3, "color": "amber"}),
                  (88, {"kind": "gauge", "var": "s_simple", "x": 76, "w": 72, "h": 72, "max": 2, "unit": "bar"}), (168, {"kind": "goto", "w": 70, "h": 30, "text": "Aller", "to": "deux"}), (168, {"kind": "goto", "x": 76, "w": 70, "h": 30, "text": "Absent", "to": "absent"}),
                  (206, {"kind": "nav", "w": 146, "h": 30}), (242, {"kind": "tabs", "w": 146, "h": 44, "pages": PAGES}), (294, {"kind": "menu", "w": 146, "h": 30, "menus": MENUS}),
                  *((y, {"kind": "tabs", "w": 146, "h": 62, "pages": PAGES[:2], "side": cote}) for y, cote in ((332, "left"), (400, "right"))),
                  (470, {"kind": "popup", "w": 120, "h": 20, "text": "Titre", "parent": "!main", "shown": True})]}


@a_l_ecran
@pytest.mark.parametrize("theme", ["clair", "sombre"])
@pytest.mark.parametrize("nom", DE_PRES)
def test_de_pres(familles, jeu, page_qui_dessine, nom, theme):  # noqa: F811
    """Un voyant, un bouton, un levier, un cadran, une cuve, quatre fois plus grands : leurs anneaux, leurs dégradés, leurs arrondis, le bout
    de leurs traits sont dans la fenêtre ceux de la page."""
    w, _, elements = planche(DE_PRES[nom], FAMILLES[1:], 154, hideLabel=True, hideText=True)
    h = max(e["y"] + e.get("h", 40) + (34 if e["kind"] == "popup" else 0) for e in elements) + 16
    p = jeu("attendre:300\netat:vu\ncapture:vu\nfermer", elements, w, h, theme, LOUPE)
    page, fenetre = page_qui_dessine(elements, w, h, theme, LOUPE, **de_la_page(familles)), PIL.open(os.path.join(p.dossier, "vu.bmp")).convert("RGB")
    assert fenetre.size == page.size, (fenetre.size, page.size)
    boites, formes, trop = {e["id"]: p.etat("vu")["items"][e["id"]]["rect"] for e in elements}, {e["id"]: e["kind"] for e in elements}, {}
    serre = difference(page, fenetre, True).point(lambda v: 255 if v > 30 else 0).filter(ImageFilter.BoxBlur(4))
    for ident, trois in mesures(page, fenetre, boites, LOUPE, CARREAU).items():
        x, y, w, h = (int(v * LOUPE) for v in boites[ident])
        lues = *trois, serre.crop((x, y, x + w, y + h)).getextrema()[1] / 2.55
        if any(n > limite for n, limite in zip(lues, A_LA_LOUPE.get(formes[ident], VU_DE_PRES))):
            trop[ident] = tuple(round(n, 1) for n in lues)
    assert trop == {}


# --- ce qu'on lui règle ------------------------------------------------------------------------------------------------------

REGLES = {"fond": {"fill": "#2160c4"}, "trait-et-lettres": {"border": "#c42160", "borderWidth": 3, "radius": 5, "ink": "#8a2be2", "labelInk": "#107040"}, "grise": {"dimmed": True}}


@a_l_ecran
@pytest.mark.parametrize("regle, theme, echelle", [("fond", "clair", 2), ("trait-et-lettres", "sombre", 2), ("grise", "clair", 1)], ids=REGLES)
@pytest.mark.parametrize("nom", PLANCHES)
def test_ce_qu_on_regle_passe_devant(familles, jeu, page_qui_dessine, nom, regle, theme, echelle):  # noqa: F811
    """Un fond, une bordure, des lettres réglés, un élément grisé : ce qui reste d'une famille, et ce qui s'efface devant le réglage, sont
    dans la fenêtre ce qu'ils sont dans la page."""
    w, h, elements = planche(PLANCHES[nom](), **REGLES[regle])
    p = jeu("attendre:300\netat:vu\ncapture:vu\nfermer", elements, w, h, theme, echelle)
    assert autres_dessins(page_qui_dessine(elements, w, h, theme, echelle, **de_la_page(familles)), p, "vu", elements, echelle) == {}, (nom, regle)


# --- au travers d'un panneau -------------------------------------------------------------------------------------------------

def panneaux_sans_fond(famille, x):
    """Des panneaux sans fond, dans une famille : sur une plaque, sans bordure, avec des pièces jusqu'à son bord, et leur ombre au-delà ; sur
    la vue, avec sa bordure et son titre ; dans un panneau qui a son fond ; grisé, sur une plaque ; grisée, l'une de ses pièces."""
    ids = {n: f"{famille}_{n}" for n in ("plaque", "nu", "titre", "dehors", "dedans", "autre", "gris")}
    plaque = {"kind": "shape", "x": x, "w": 214, "fill": "#8fb7e8", "fade": "#3f6fae", "borderWidth": 0, "radius": 8}
    panneau = {"kind": "panel", "hollow": True, "borderWidth": 0, "design": famille}
    tenus = [("nu", {"kind": "led", "var": "s_option", "x": 0, "y": 0, "w": 80}), ("nu", {"kind": "button", "var": "a_marche", "x": 98, "y": 0, "w": 96, "text": "Marche"}),
             ("nu", {"kind": "slider", "var": "a_pct", "x": 0, "y": 40, "w": 86, "max": 100}), ("nu", {"kind": "bar", "var": "s_pct", "x": 98, "y": 40, "w": 96, "h": 46, "max": 100}),
             ("titre", {"kind": "gauge", "var": "s_pct", "x": 6, "y": 6, "w": 84, "h": 94, "max": 100}), ("titre", {"kind": "field", "var": "a_entier", "x": 98, "y": 6, "w": 104}),
             ("titre", {"kind": "toggle", "var": "a_option", "x": 98, "y": 58, "w": 104, "dimmed": True}),
             ("dedans", {"kind": "text", "var": "a_mot", "x": 0, "y": 0, "w": 90}), ("dedans", {"kind": "tank", "var": "s_pct", "x": 110, "y": 0, "w": 76, "h": 100, "max": 100, "dimmed": True}),
             ("dedans", {"kind": "check", "var": "a_option", "x": 0, "y": 56, "w": 90}),
             ("gris", {"kind": "rocker", "var": "a_option", "x": 0, "y": 0, "w": 90}), ("gris", {"kind": "seven", "var": "s_entier", "x": 104, "y": 0, "w": 90, "h": 60, "places": 3})]
    return [{**plaque, "id": ids["plaque"], "y": 10, "h": 110}, {**panneau, "id": ids["nu"], "x": x + 10, "y": 20, "w": 194, "h": 90},
            {"id": ids["titre"], "kind": "panel", "hollow": True, "design": famille, "x": x, "y": 134, "w": 214, "h": 136, "text": "Pression"},
            {"id": ids["dehors"], "kind": "panel", "design": famille, "x": x, "y": 284, "w": 214, "h": 150, "text": "Dehors"}, {**panneau, "id": ids["dedans"], "in": ids["dehors"], "x": 10, "y": 10, "w": 194, "h": 104},
            {"id": ids["autre"], "kind": "shape", "x": x, "y": 448, "w": 214, "h": 84, "fill": "#8fb7e8", "borderWidth": 0}, {**panneau, "id": ids["gris"], "x": x + 10, "y": 460, "w": 194, "h": 60, "dimmed": True},
            *({**e, "id": f"{famille}_{k}", "design": famille, "in": ids[ou]} for k, (ou, e) in enumerate(tenus))]


@a_l_ecran
@pytest.mark.parametrize("theme, echelle", [("clair", 1), ("sombre", 2)], ids=["clair", "sombre-double"])
def test_au_travers_d_un_panneau(familles, jeu, page_qui_dessine, theme, echelle):  # noqa: F811
    """Un panneau sans fond laisse voir ce qu'il y a dessous ; ce qu'il contient est dessiné comme sans lui, avec le papier de ce qui le tient ;
    sans bordure, il ne coupe pas l'ombre d'une pièce posée à son bord. La fenêtre le montre comme la page."""
    elements = [e for c, famille in enumerate(FAMILLES) for e in panneaux_sans_fond(famille, BORD + PAS * c)]
    w, h = BORD + PAS * len(FAMILLES), 548
    p = jeu("attendre:300\netat:vu\ncapture:vu\nfermer", elements, w, h, theme, echelle)
    page = page_qui_dessine(elements, w, h, theme, echelle, **de_la_page(familles))
    assert autres_dessins(page, p, "vu", [{**e, "design": e.get("design", "soft")} for e in elements], echelle) == {}


# --- sous la main ------------------------------------------------------------------------------------------------------------

# Ce qu'on tient enfoncé — un bouton éteint, un bouton d'écran, un bouton lumineux éteint puis allumé, un cadran qu'on tourne et qui garde
# le fond qu'on lui règle —, et ce qu'on survole : le pas de plus d'un nombre, le petit dossier d'un champ.
TENUS = [(14, {"kind": "button", "var": "a_marche", "w": 96, "text": "Marche"}), (14, {"kind": "goto", "x": 108, "w": 96, "h": 30, "text": "Aller", "to": "deux"}),
         (62, {"kind": "lit", "var": "a_tenu", "w": 96, "text": "Pompe"}), (62, {"kind": "lit", "var": "a_option", "x": 108, "w": 96, "text": "Pompe"}), (110, {"kind": "knob", "var": "a_pct", "w": 104, "h": 110, "max": 100, "fill": "#2160c4"})]
OU = {"knob": (0.85, 0.5)}                                         # où l'on appuie ; ailleurs, au milieu, un peu plus bas que les lettres
SURVOLES = {"plus": (110, {"kind": "field", "var": "a_entier", "x": 110, "w": 104}), "parcourir": (160, {"kind": "text", "var": "a_mot", "x": 110, "w": 104, "browse": "open"})}


@a_l_ecran
@pytest.mark.parametrize("theme, echelle", [("clair", 1), ("sombre", 2)], ids=["clair", "sombre-double"])
def test_enfonce_ou_survole(familles, jeu, page_qui_dessine, theme, echelle):  # noqa: F811
    """Un bouton, un cadran qu'on tient, un petit bouton qu'on survole : chacun, dans chaque famille, change comme dans la page."""
    w, h, elements = planche([*TENUS, *SURVOLES.values()])
    elements = [e for e in elements if e["design"] != "ink"]
    vises = {"field": "/plus", "text": "/parcourir"}
    ailleurs = "survol:#fenetre@0.99,0.99\n"

    def ou(e):
        return OU.get(e["kind"], (0.5, 0.7))

    def geste(e):
        """On vise l'élément, on le regarde ; un bouton se lâche plus loin, pour ne pas changer d'écran, et un bouton lumineux se remet."""
        if e["kind"] in vises:
            return f"survol:{e['id']}{vises[e['kind']]}\nattendre:150\ncapture:{e['id']}\n"
        fin = {"knob": "lacher\n", "lit": f"lacher\nclic:{e['id']}\n"}.get(e["kind"], "glisser:0,400\nlacher\n")
        return f"appuyer:{e['id']}@{ou(e)[0]},{ou(e)[1]}\nattendre:150\ncapture:{e['id']}\n{fin}{ailleurs}"
    p = jeu(ailleurs + "attendre:300\netat:vu\ncapture:vu\n" + "".join(map(geste, elements)) + "fermer", elements, w, h, theme, echelle)
    vu = p.etat("vu")

    def vise(page, e):
        x0, y0, x1, y1 = (v / echelle for v in vu["zones"][e["id"] + vises.get(e["kind"], "")])
        fx, fy = (0.5, 0.5) if e["kind"] in vises else ou(e)
        page.mouse.up()
        page.mouse.move(w - 2, h - 2)
        page.evaluate("redessine()")
        page.mouse.move(x0 + fx * (x1 - x0), y0 + fy * (y1 - y0))
        if e["kind"] not in vises:
            page.mouse.down()
    repos, *photos = page_qui_dessine(elements, w, h, theme, echelle, gestes=[lambda _: None, *((lambda page, e=e: vise(page, e)) for e in elements)], **de_la_page(familles))
    trop = {}
    for e, photo in zip(elements, photos):
        trop.update(autres_dessins(photo, p, e["id"], [e], echelle))
        x, y, large, haut = (int(v * echelle) for v in vu["items"][e["id"]]["rect"])
        ici = (x, y, x + large, y + haut)
        assert ImageChops.difference(photo.crop(ici), repos.crop(ici)).getbbox(), (e["id"], "rien ne change dans la page")
    assert trop == {}


@a_l_ecran
@pytest.mark.parametrize("theme", ["clair", "sombre"])
def test_un_menu_deroule(familles, jeu, page_qui_dessine, theme):  # noqa: F811
    """La liste d'un menu est de la famille de sa barre : son fond, son trait, l'ombre qu'elle jette, l'article qu'on désigne."""
    w, h, elements = planche([(14, {"kind": "menu", "w": 214, "h": 30, "menus": MENUS})])
    h = 180
    p = jeu("etat:vu\n" + "".join(f"clic:{e['id']}/f\nattendre:150\nsurvol:{e['id']}/o\nattendre:150\ncapture:{e['id']}\ntouche:Échap\nattendre:100\n" for e in elements) + "fermer", elements, w, h, theme)

    def deroule(page, e):
        page.keyboard.press("Escape")
        page.locator(f'[data-key="{e["id"]}"] .fd-menu-title').first.click()
        page.locator(f'[data-key="{e["id"]}"]').get_by_text("Ouvrir").hover()
    photos = page_qui_dessine(elements, w, h, theme, 1, gestes=[(lambda page, e=e: deroule(page, e)) for e in elements], **de_la_page(familles))
    trop = {}
    for e, photo in zip(elements, photos):
        fenetre = PIL.open(os.path.join(p.dossier, e["id"] + ".bmp")).convert("RGB")
        trois = mesures(photo, fenetre, {e["id"]: (e["x"], e["y"], 214, 130)}, 1)[e["id"]]
        if any(n > limite for n, limite in zip(trois, D_OFFICE)):
            trop[e["id"]] = tuple(round(n, 1) for n in trois)
    assert trop == {}


# --- pendant que le programme tourne -----------------------------------------------------------------------------------------

def les_cibles(famille=None, **autres):
    """Un cadran, un panneau et ce qu'il contient, une fenêtre : ce que le diagramme change de famille ; ce que le panneau contient garde
    la sienne."""
    design = {"design": famille} if famille else {}
    return [{"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 16, "y": 14, "w": 130, "h": 120, "max": 100, **design, **autres},
            {"id": "boite", "kind": "panel", "x": 160, "y": 14, "w": 150, "h": 120, "text": "Panneau", **design, **autres},
            {"id": "contenu", "kind": "field", "var": "a_entier", "in": "boite", "x": 20, "y": 20, "w": 104, "design": "relief"},
            {"id": "dedans", "kind": "popup", "parent": "!main", "at": [16, 150], "x": 0, "y": 400, "w": 220, "h": 70, "text": "Réglages", "shown": True, **design, **autres}]


@a_l_ecran
def test_le_diagramme_change_de_famille(jeu):
    """Le nœud « Propriétés » écrit la famille d'un élément pendant que le programme tourne : il est aussitôt ce qu'il serait s'il était né
    avec elle. Un texte vide rend celle d'office, Encre ; un nom que personne ne connaît aussi, qu'il vienne du diagramme ou du fichier
    de la vue."""
    def montre(elements, *args):
        return PIL.open(os.path.join(jeu("attendre:500\ncapture:vu\nfermer", elements, 330, 260, args=[*ARGUMENTS, *args]).dossier, "vu.bmp")).convert("RGB")
    nes = {f: montre(les_cibles(f)) for f in ("ink", "neon", "relief")}
    memes = lambda a, b: ImageChops.difference(a, b).getbbox() is None                                                                                     # noqa: E731
    assert not memes(nes["neon"], nes["relief"]) and not memes(nes["ink"], nes["relief"])
    assert memes(montre(les_cibles("soft"), "--changer=true", "--famille=neon"), nes["neon"])
    assert memes(montre(les_cibles("neon"), "--changer=true", "--famille=relief"), nes["relief"])
    for famille in ("", "chrome"):
        assert memes(montre(les_cibles("neon"), "--changer=true", "--famille=" + famille), nes["ink"]), famille
    assert memes(montre(les_cibles("chrome")), nes["ink"]) and memes(montre(les_cibles(None)), nes["ink"])


@a_l_ecran
def test_les_memes_gestes(jeu):
    """Un interrupteur, une glissière, un cadran, une case se commandent de même dans chaque famille : un clic au même endroit."""
    w, h, elements = planche([(14, {"kind": "switch", "var": "a_marche", "w": 100}), (14, {"kind": "check", "var": "a_option", "x": 110, "w": 100}), (80, {"kind": "slider", "var": "a_pct", "w": 200, "max": 100}),
                              (140, {"kind": "field", "var": "s_pct", "w": 100}), (140, {"kind": "led", "var": "s_marche", "x": 110, "w": 100, "onText": "marche", "offText": "arrêt"})])
    etapes = []
    for k, famille in enumerate(FAMILLES):
        allume = k % 2 == 0
        etapes += [f"clic:{famille}_0@0.12,0.75", f"voir:{famille}_4={'marche' if allume else 'arrêt'}", f"clic:{famille}_2@0.02,0.65", f"voir:{famille}_3=0", f"clic:{famille}_2@0.8,0.65", f"voir:{famille}_3~8"]
    p = jeu("attendre:200\n" + "\n".join(etapes) + "\nfermer", elements, w, h)
    assert p.code == 0, p.erreurs


@a_l_ecran
def test_une_ombre_se_garde_d_une_image_a_l_autre(jeu):
    """Une ombre, une lueur se calcule point par point, et c'est long : une image reprend celles de la précédente, et ne calcule que ce qui
    a bougé. Ce qui ne sert plus s'oublie : une fenêtre ouverte des jours n'en garde pas davantage. Une valeur qui change emmène sa
    lueur : ce qu'on voit est ce qu'on verrait si la fenêtre s'était ouverte avec elle."""
    fixes = [{"id": f"{f}_{k}", **e, "y": 14 + 74 * i, "design": f} for i, f in enumerate(("soft", "relief", "desk", "neon")) for k, e in enumerate((
        {"kind": "button", "var": "a_marche", "x": 16, "w": 90, "text": "Marche"}, {"kind": "switch", "var": "a_option", "x": 120, "w": 90}, {"kind": "field", "var": "a_mot", "x": 224, "w": 120}))]
    tours = {"id": "tours", "kind": "field", "var": "tours", "x": 16, "y": 320, "w": 90, "design": "ink"}                                        # une image à chaque tour
    onde = {"kind": "bar", "var": "onde", "min": -1, "max": 1, "y": 320, "w": 100, "h": 40, "design": "neon"}

    def compte(*elements):
        p = jeu("attendre:2500\nfermer", [*fixes, tours, *elements], 360, 400, FILAIRE_BUREAU_CHRONO="1")
        return [int(re.search(motif, p.erreurs)[1]) for motif in (r"(\d+) images", r"(\d+) flous calculés", r"(\d+) gardés")]
    images, calcules, gardes = compte()
    assert images > 20 and gardes > 4 and calcules <= 3 * gardes, (images, calcules, gardes)
    encore, bouges, restes = compte({**onde, "id": "a", "x": 120}, {**onde, "id": "b", "x": 236})
    assert encore > 20 and bouges - calcules > 20 and restes <= gardes + 12, (encore, bouges, restes)

    niveaux = [{"id": f"{f}_{k}", "kind": k, "var": "s_pct", "max": 100, "x": 16 + 170 * i, "y": 14 + 130 * j, "w": 150, "h": 120, "design": f}
               for i, f in enumerate(("soft", "relief", "desk", "neon")) for j, k in enumerate(("bar", "gauge", "tank"))]
    champs = [{"id": "taux", "kind": "field", "var": "a_pct", "x": 16, "y": 420, "w": 100}, {"id": "lu", "kind": "field", "var": "s_pct", "x": 140, "y": 420, "w": 100}]
    vues = []
    for avant, taux in (("attendre:400\nclic:taux\ntouche:Ctrl+A\ntaper:20\ntouche:Entrée\n", 90), ("", 20)):
        p = jeu(avant + "voir:lu=20\nattendre:400\ncapture:vu\nfermer", [*niveaux, *champs], 700, 480, args=[f"--taux={taux}"])
        vues.append(PIL.open(os.path.join(p.dossier, "vu.bmp")).convert("RGB").crop((0, 0, 700, 410)))
    assert ImageChops.difference(*vues).getbbox() is None
