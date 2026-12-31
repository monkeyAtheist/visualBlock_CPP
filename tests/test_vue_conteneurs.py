"""Un panneau, des onglets, dans le cœur : les deux décors d'une vue web qui contiennent d'autres éléments (« panel »,
« tabs »). Le format 5 de vue.ihm.json, que ne prend qu'une vue qui en a ; ce qu'un élément dit de ce qui le contient
(« in ») et de son onglet (« page ») ; ce que l'outil en lit, en écarte et en refuse — les règles qui gardent un arbre
sont celles de l'éditeur et de la page (holdersOf, web/js/viewsheet.js), et l'essai les joue des deux côtés — ; la
variable qui dit l'onglet montré (« var ») et le rôle qu'elle a ; ce que vue.json en porte, pour la page du programme.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La page dans un navigateur — ce qui est posé dedans, coupé à
leur bord, l'onglet montré, le clavier — et l'onglet « Vue web » de l'éditeur sont dans tests/test_ui_vue_conteneurs.py.
L'exemple DemoVueOnglets est joué ici sans fenêtre, par ses variables.

    python3 -m pytest tests/test_vue_conteneurs.py
"""
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_core import cli
from test_face_avant import genere, projet
from test_globales_ihm import globales
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_vue_dessinee import MODELE as SANS_CONTENEUR, FICHIERS
from test_vue_ecrans import ECRANS, navigue, roles
from test_vue_web import compteur, lit, verifie, vue, vue_json

# Les onglets de la vue d'essai : le troisième n'a pas de titre, son nom en tient lieu.
ONGLETS = [{"id": "mesures", "title": "Mesures"}, {"id": "courbes", "title": "Courbes"}, {"id": "reglages"}]
# La vue d'essai : un panneau et ses commandes ; des onglets — sur le premier, deux indicateurs, dont un qui ne dit pas son
# onglet ; sur le deuxième, un graphe ; sur le troisième, un panneau, et dedans un texte. « courbe » est écrit avant ce qui
# le contient : l'ordre de la liste est celui du dessin entre voisins, pas celui des conteneurs.
ELEMENTS = [
    {"id": "titre", "kind": "label", "x": 20, "y": 8, "text": "Conteneurs", "size": 18},
    {"id": "courbe", "kind": "chart", "var": "tours", "in": "vues", "page": "courbes", "x": 8, "y": 8, "w": 250, "h": 200},
    {"id": "commandes", "kind": "panel", "x": 10, "y": 40, "w": 200, "h": 220, "text": "Commandes"},
    {"id": "saisie", "kind": "field", "var": "saisie", "in": "commandes", "x": 12, "y": 12, "w": 120},
    {"id": "appui", "kind": "button", "var": "appui", "in": "commandes", "x": 12, "y": 70, "text": "Tenir", "action": "switch-hold"},
    {"id": "arret", "kind": "button", "var": "arreter", "in": "commandes", "x": 12, "y": 130, "text": "Arrêter"},
    {"id": "vues", "kind": "tabs", "x": 220, "y": 40, "w": 270, "h": 300, "pages": ONGLETS},
    {"id": "recu", "kind": "field", "var": "recu", "in": "vues", "page": "mesures", "x": 12, "y": 12, "w": 120},
    {"id": "allume", "kind": "led", "var": "allume", "in": "vues", "x": 12, "y": 70},
    {"id": "dedans", "kind": "panel", "in": "vues", "page": "reglages", "x": 10, "y": 10, "w": 240, "h": 120, "text": "Un panneau dans un onglet"},
    {"id": "vu", "kind": "text", "var": "vu", "in": "dedans", "x": 10, "y": 10, "w": 200},
]
NOM_D_ONGLET = (" ne convient pas au nom d'un onglet (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »). "
                "L'onglet est ignoré.")
VUE = "ihm/principale/vue.ihm.json"
EXEMPLE = os.path.join(ROOT, "examples", "DemoVueOnglets")


def modele(variable=None, elements=ELEMENTS, **autre):
    """Le modèle de la vue d'essai. variable : celle qui dit l'onglet montré par « vues »."""
    fenetre = {"title": "Conteneurs", "w": 500, "h": 380, "stop": "arrêter", **autre.pop("window", {})}
    items = [{**e, **({"var": variable} if variable and e["id"] == "vues" else {})} for e in elements]
    return {"format": 5, "window": fenetre, "items": items, **autre}


def conteneurs(root, vue_=None, fichiers=None, nom="Conteneurs"):
    """Un projet dont le VI principal est « navigue » (tests/test_vue_ecrans.py), et dont la vue web a un panneau et des
    onglets."""
    return vue(projet(root, {"Main": navigue()}, nom=nom), modele() if vue_ is None else vue_, fichiers or {})


def elements_de(d):
    return {x["id"]: x for x in vue_json(d)["items"]}


def tenus(elements):
    """Ce que l'éditeur et la page comprennent de ce qui contient quoi (holdersOf, web/js/viewsheet.js) : {élément: conteneur}."""
    script = ("import { holdersOf } from './web/js/viewsheet.js';"
              "process.stdout.write(JSON.stringify(Object.fromEntries(holdersOf(JSON.parse(process.argv[1])))));")
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(elements)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# --- ce que l'outil lit, ce qu'il génère ------------------------------------------------------------------------------------

def test_une_vue_a_conteneurs(tmp_path):
    """Un modèle qui a un panneau et des onglets se vérifie sans une remarque. vue.json porte chaque élément tel que le
    modèle le dit : ce qui le contient (« in ») et son onglet (« page »), sa place comptée dans son conteneur ; les onglets,
    leurs « pages », et la variable qui dit l'onglet montré par son identifiant, qu'on l'ait écrite par son nom ou par son
    identifiant. Rien d'autre ne change dans le programme : c'est sa page qui pose chaque élément dans son conteneur, et le
    C++ du diagramme est celui de la même vue sans conteneurs."""
    d = conteneurs(tmp_path, modele("écran"))
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0, out
    v = vue_json(d)
    assert v["drawn"] is True and "screens" not in v
    assert [(x["id"], x["kind"], x.get("in"), x.get("page")) for x in v["items"]] == [
        ("titre", "label", None, None), ("courbe", "chart", "vues", "courbes"), ("commandes", "panel", None, None), ("saisie", "field", "commandes", None),
        ("appui", "button", "commandes", None), ("arret", "button", "commandes", None), ("vues", "tabs", None, None), ("recu", "field", "vues", "mesures"),
        ("allume", "led", "vues", None), ("dedans", "panel", "vues", "reglages"), ("vu", "text", "dedans", None)]
    elements = elements_de(d)
    assert elements["vues"] == {"id": "vues", "kind": "tabs", "var": "ecran", "x": 220, "y": 40, "w": 270, "h": 300, "pages": ONGLETS}
    assert elements["commandes"] == {"id": "commandes", "kind": "panel", "x": 10, "y": 40, "w": 200, "h": 220, "text": "Commandes"}
    assert elements["recu"] == {"id": "recu", "kind": "field", "var": "recu", "x": 12, "y": 12, "w": 120, "in": "vues", "page": "mesures"}
    assert elements["vu"] == {"id": "vu", "kind": "text", "var": "vu", "x": 10, "y": 10, "w": 200, "in": "dedans"}
    # « écran », une entrée, est une commande : la fenêtre la règle quand on change d'onglet. Les variables que rien ne
    # montre restent liées comme sur toute vue : une entrée, une sortie le sont d'office.
    assert roles(d)["ecran"] == "control" and roles(d)["tours"] == "indicator"
    principal, face = genere(d, "main.cpp"), genere(d, "face_Main.cpp")
    par_identifiant = conteneurs(tmp_path / "id", modele("ecran"))
    assert cli("gen", par_identifiant)[0] == 0 and vue_json(par_identifiant) == v
    # La même vue à plat, au format 2 : le même C++.
    plats = [{k: x for k, x in e.items() if k not in ("in", "page")} for e in ELEMENTS if e["kind"] not in ("panel", "tabs")]
    sans = conteneurs(tmp_path / "sans", {"format": 2, "window": modele()["window"], "items": plats})
    assert verifie(sans) == (0, [], []) and cli("gen", sans)[0] == 0
    assert genere(sans, "main.cpp") == principal and genere(sans, "face_Main.cpp") == face
    # Sans variable, des onglets n'en lient aucune, et leur élément n'en nomme pas.
    libre = conteneurs(tmp_path / "libre")
    assert verifie(libre) == (0, [], []) and cli("gen", libre)[0] == 0 and "var" not in elements_de(libre)["vues"]


def test_le_modele_tel_que_l_outil_l_ecrit(tmp_path):
    """L'outil écrit le modèle à sa façon : chaque élément sur sa ligne, ses clés connues d'abord — son nom, sa sorte, où
    il est (son écran, ou ce qui le contient et son onglet), sa variable, sa place —, puis ses réglages, tels qu'ils sont
    dits. Les onglets d'un « tabs » s'écrivent nom puis titre,
    sans blancs autour, le titre absent s'il est vide. Le format est 5 dès que la vue a un panneau ou des onglets — ce
    qu'une version d'avant écarterait en lisant, en laissant leurs éléments à une place qui n'est plus la leur — et
    reste celui d'avant pour toute autre vue : une vue sans conteneur s'écrit comme avant, à l'octet près. Un élément dans
    un conteneur est sur l'écran de celui-ci : le sien n'a rien à dire, et s'en va."""
    d = conteneurs(tmp_path, {"format": 2, "items": []})
    items = [
        {"kind": "tabs", "x": 10, "y": 6, "w": 300, "var": "étage", "side": "left", "pages": [{"title": "  Un  ", "id": "un", "inconnu": 1}, {"id": "deux", "title": ""}]},
        {"id": "boite", "text": "Boîte", "kind": "panel", "y": 100, "x": 20, "in": "e1", "page": "deux"},
        {"id": "champ", "var": "saisie", "page": "un", "in": "e1", "kind": "field", "x": 20, "y": 60, "screen": "accueil"},
        {"id": "texte", "kind": "label", "text": "Dans la boîte", "x": 0, "y": 0, "in": "boite"},
    ]
    with Server(workspace=str(tmp_path)) as srv:
        code, lue = srv.get("/api/view?project=Conteneurs")
        assert code == 200 and lue["model"] == {"format": 2, "window": {"w": 640, "h": 480}, "items": []}
        envoye = {"window": {"w": 500, "h": 300}, "screens": ECRANS[:2], "items": items}
        code, res = srv.post("/api/view/save", {"project": "Conteneurs", "model": envoye, "digest": lue["digest"]})
        assert code == 200 and res["ok"] is True, res
        texte = lit(d, "ihm", "principale", "vue.ihm.json")
        assert texte == """{
  "format": 5,
  "window": {"w": 500, "h": 300},
  "screens": [
    {"id": "accueil", "title": "Accueil"},
    {"id": "mesures", "title": "Mesures"}
  ],
  "items": [
    {"id": "e1", "kind": "tabs", "var": "étage", "x": 10, "y": 6, "w": 300, "side": "left", "pages": [{"id": "un", "title": "Un"}, {"id": "deux"}]},
    {"id": "boite", "kind": "panel", "in": "e1", "page": "deux", "x": 20, "y": 100, "text": "Boîte"},
    {"id": "champ", "kind": "field", "in": "e1", "page": "un", "var": "saisie", "x": 20, "y": 60},
    {"id": "texte", "kind": "label", "in": "boite", "x": 0, "y": 0, "text": "Dans la boîte"}
  ]
}
"""
        # Relu, il est ce que l'outil a écrit ; enregistré tel qu'il a été relu, il ne change pas d'un octet.
        code, relue = srv.get("/api/view?project=Conteneurs")
        assert relue["digest"] == res["digest"] and relue["model"] == json.loads(texte)
        assert srv.post("/api/view/save", {"project": "Conteneurs", "model": relue["model"], "digest": relue["digest"]})[1]["digest"] == res["digest"]
        assert lit(d, "ihm", "principale", "vue.ihm.json") == texte
        ecrit = lambda m: (srv.post("/api/view/save", {"project": "Conteneurs", "model": m, "digest": ""})[0], json.loads(lit(d, "ihm", "principale", "vue.ihm.json")))  # noqa: E731
        # Un panneau seul, des onglets seuls, sans rien dedans : le format 5.
        assert ecrit({"items": [{"id": "p", "kind": "panel", "x": 0, "y": 0}]}) == (200, {"format": 5, "window": {"w": 640, "h": 480}, "items": [{"id": "p", "kind": "panel", "x": 0, "y": 0}]})
        assert ecrit({"items": [{"id": "t", "kind": "tabs", "x": 0, "y": 0}]})[1] == {"format": 5, "window": {"w": 640, "h": 480}, "items": [{"id": "t", "kind": "tabs", "x": 0, "y": 0, "pages": []}]}
        # Sans conteneur : une vue comme avant. Ce qui se disait dans un conteneur que la vue n'a plus revient dans la fenêtre.
        assert ecrit({"items": [e for e in items if e["kind"] not in ("panel", "tabs")]}) == (200, {"format": 2, "window": {"w": 640, "h": 480}, "items": [
            {"id": "champ", "kind": "field", "var": "saisie", "x": 20, "y": 60}, {"id": "texte", "kind": "label", "x": 0, "y": 0, "text": "Dans la boîte"}]})
    # La vue d'essai de tests/test_vue_dessinee.py, qui n'a pas de conteneur : l'outil l'écrit au format 2, comme avant.
    simple = compteur(tmp_path / "simple", SANS_CONTENEUR, FICHIERS)
    with Server(workspace=str(tmp_path / "simple")) as srv:
        lue = srv.get("/api/view?project=Compteur")[1]
        assert srv.post("/api/view/save", {"project": "Compteur", "model": lue["model"], "digest": lue["digest"]})[0] == 200
    relu = json.loads(lit(simple, "ihm", "principale", "vue.ihm.json"))
    assert relu == SANS_CONTENEUR and list(relu) == ["format", "window", "items"]


# --- ce que l'onglet « Erreurs » dit des conteneurs ---------------------------------------------------------------------------

def test_ce_qu_une_vue_a_conteneurs_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement, et la fenêtre s'en passe. Un élément qui se dit dans un élément que la
    vue n'a pas, ou qui n'est ni un panneau ni des onglets, est posé dans la fenêtre. Deux conteneurs qui se contiennent
    l'un l'autre : dans l'ordre de la liste, celui qui ferme la boucle revient dans la fenêtre, et l'autre reste dans lui.
    Un onglet que les onglets n'ont pas : l'élément est montré sur le premier ; un onglet dit dans un panneau, ou hors de
    tout conteneur, est ignoré. Une ligne de « pages » qui ne dit pas son nom, un nom qui ne convient pas — la règle est
    celle du nom d'un élément —, un nom porté deux fois ; des onglets sans aucun onglet. L'éditeur et la page comprennent
    la même chose de ce qui contient quoi."""
    elements = [
        {"id": "perdu", "kind": "field", "var": "saisie", "in": "ailleurs", "page": "un", "x": 0, "y": 0},
        {"id": "dans-un-champ", "kind": "label", "in": "perdu", "x": 0, "y": 40, "text": "Dans un champ"},
        {"id": "a", "kind": "panel", "in": "b", "x": 0, "y": 80},
        {"id": "b", "kind": "panel", "in": "a", "x": 0, "y": 0},
        {"id": "seul", "kind": "panel", "in": "seul", "x": 300, "y": 0},
        {"id": "t", "kind": "tabs", "x": 0, "y": 200, "pages": [{"title": "Sans nom"}, "texte", {"id": "un", "title": "Un"}, {"id": "é1"}, {"id": "filaire-onglet"}, {"id": "un", "title": "Encore"}, {"id": "deux"}]},
        {"id": "ailleurs", "kind": "label", "in": "t", "page": "trois", "x": 0, "y": 0, "text": "Sur un onglet inconnu"},
        {"id": "dans-b", "kind": "label", "in": "b", "page": "un", "x": 0, "y": 0, "text": "Un onglet dans un panneau"},
        {"id": "dehors", "kind": "label", "page": "un", "x": 300, "y": 300, "text": "Un onglet hors de tout"},
        {"id": "vide", "kind": "tabs", "x": 300, "y": 200},
        {"id": "dans-vide", "kind": "label", "in": "vide", "x": 0, "y": 0, "text": "Sans barre"},
    ]
    d = conteneurs(tmp_path, modele(elements=elements))
    code, erreurs, avertissements = verifie(d)
    assert (code, erreurs) == (0, [])
    assert avertissements == [
        VUE + " : les onglets « t » : une ligne de « pages » ne dit pas le nom de son onglet (« id »). Elle est ignorée.",
        VUE + " : les onglets « t » : une ligne de « pages » ne dit pas le nom de son onglet (« id »). Elle est ignorée.",
        VUE + " : les onglets « t » : « é1 »" + NOM_D_ONGLET,
        VUE + " : les onglets « t » : « filaire-onglet »" + NOM_D_ONGLET,
        VUE + " : les onglets « t » : deux onglets portent le nom « un ». Le second est ignoré.",
        VUE + " : les onglets « vide » n'ont aucun onglet (« pages ») : ce qu'ils contiennent est montré sans barre d'onglets.",
        VUE + " : l'élément « perdu » se dit dans « ailleurs » (« in »), qui n'est ni un panneau, ni des onglets, ni une fenêtre de la vue. Il est posé dans la fenêtre principale.",
        VUE + " : l'élément « dans-un-champ » se dit dans « perdu » (« in »), qui n'est ni un panneau, ni des onglets, ni une fenêtre de la vue. Il est posé dans la fenêtre principale.",
        VUE + " : l'élément « b » se dit dans « a », qui est déjà dans lui : l'un ne peut pas contenir l'autre. Il est posé dans la fenêtre principale.",
        VUE + " : l'élément « seul » se dit dans « seul », qui est déjà dans lui : l'un ne peut pas contenir l'autre. Il est posé dans la fenêtre principale.",
        VUE + " : l'élément « ailleurs » est sur l'onglet « trois », que les onglets « t » n'ont pas. Il est montré sur le premier.",
        VUE + " : l'élément « dans-b » dit un onglet (« page ») dans « b », qui est un panneau. Ce réglage est ignoré.",
        VUE + " : l'élément « dehors » dit un onglet (« page ») sans être dans des onglets. Ce réglage est ignoré.",
    ]
    assert cli("gen", d)[0] == 0
    lus = elements_de(d)
    assert {k: (x.get("in"), x.get("page")) for k, x in lus.items()} == {
        "perdu": (None, None), "dans-un-champ": (None, None), "a": ("b", None), "b": (None, None), "seul": (None, None), "t": (None, None), "ailleurs": ("t", None),
        "dans-b": ("b", None), "dehors": (None, None), "vide": (None, None), "dans-vide": ("vide", None)}
    assert lus["t"]["pages"] == [{"id": "un", "title": "Un"}, {"id": "deux"}] and lus["vide"]["pages"] == []
    # L'éditeur et la page, du modèle tel qu'il est écrit : la même chose.
    assert tenus(elements) == {k: x["in"] for k, x in lus.items() if "in" in x}


def test_huit_conteneurs_l_un_dans_l_autre(tmp_path):
    """Un conteneur peut en contenir un autre, huit au plus autour d'un élément. Au-delà, l'élément de trop revient dans la
    fenêtre avec ce qu'il contient, et l'outil le dit ; ce qu'il contient repart de lui, huit de plus. L'éditeur et la page
    comptent de même."""
    chaine = [{"id": f"p{k}", "kind": "panel", **({"in": f"p{k - 1}"} if k else {}), "x": 4, "y": 4} for k in range(8)]
    juste = chaine + [{"id": "fond", "kind": "label", "in": "p7", "x": 0, "y": 0, "text": "Au fond"}]
    d = conteneurs(tmp_path, modele(elements=juste))
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert elements_de(d)["fond"]["in"] == "p7" and tenus(juste) == {**{f"p{k}": f"p{k - 1}" for k in range(1, 8)}, "fond": "p7"}
    # Vingt panneaux l'un dans l'autre, écrits du fond vers la fenêtre : le neuvième et le dix-huitième reviennent.
    longue = [{"id": f"p{k}", "kind": "panel", **({"in": f"p{k - 1}"} if k else {}), "x": 4, "y": 4} for k in reversed(range(20))]
    trop = conteneurs(tmp_path / "trop", modele(elements=longue))
    code, erreurs, avertissements = verifie(trop)
    assert (code, erreurs) == (0, []) and avertissements == [
        VUE + f" : l'élément « p{k} » aurait plus de 8 conteneurs autour de lui, l'un dans l'autre. Il est posé dans la fenêtre principale, avec ce qu'il contient." for k in (9, 18)]
    assert cli("gen", trop)[0] == 0
    attendu = {f"p{k}": f"p{k - 1}" for k in range(1, 20) if k not in (9, 18)}
    assert {k: x["in"] for k, x in elements_de(trop).items() if "in" in x} == attendu and tenus(longue) == attendu


REFUS = [
    ("inconnue", "ailleurs", "La vue web « principale » : l'onglet montré par « vues » (« var » : « ailleurs ») : le VI principal « Main » n'a pas de variable « ailleurs » (ni de ce nom, ni de cet identifiant)."),
    ("un booléen", "appui", "La vue web « principale » : l'onglet montré par « vues » (« var » : « appui ») : « appui » (booléen) ne dit pas un onglet. Il faut un nombre, le rang de l'onglet à partir de 0, ou un texte, son nom."),
]


@pytest.mark.parametrize("quoi,variable,erreur", REFUS, ids=[r[0] for r in REFUS])
def test_une_variable_qui_ne_dit_pas_un_onglet(tmp_path, quoi, variable, erreur):
    """La variable qui dit l'onglet montré est un nombre ou un texte du VI principal, ou une variable globale du projet :
    une variable qu'on n'a pas, un booléen, sont refusés, et le projet ne se construit pas."""
    d = conteneurs(tmp_path, modele(variable))
    code, erreurs, _ = verifie(d)
    assert code == 1 and erreurs == [erreur]


ROLES = [
    ("écran", {}, "ecran", "control"),                 # une entrée : une commande
    ("étage", {}, "etage", "control"),                 # une entrée et sortie : une commande
    ("étape", {}, "etape", "indicator"),               # une sortie : un indicateur — seul le diagramme change l'onglet
    ("page", {}, "page", "indicator"),                 # une variable locale : un indicateur d'office
    ("page", {"vars": [{"var": "page", "role": "control"}]}, "page", "control"),
    ("rang", {"vars": [{"var": "rang", "role": "control"}]}, "rang", "control"),
]


@pytest.mark.parametrize("variable,autre,identifiant,role", ROLES, ids=[f"{r[0]} : {r[3]}" + (" (le rôle donné)" if r[1] else "") for r in ROLES])
def test_le_role_de_la_variable_de_l_onglet(tmp_path, variable, autre, identifiant, role):
    """Le rôle de la variable qui dit l'onglet montré est celui de la variable de l'écran montré : une entrée du VI principal
    est une commande, une sortie un indicateur ; une variable locale a le rôle que la vue lui donne (« vars », ou un
    élément qui la montre), un indicateur d'office. vue.json la nomme par son identifiant sur l'élément des onglets."""
    d = conteneurs(tmp_path, modele(variable, **autre))
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    assert elements_de(d)["vues"]["var"] == identifiant and roles(d)[identifiant] == role


def test_une_variable_globale_dit_l_onglet(tmp_path):
    """Une variable globale du projet peut dire l'onglet montré : la vue la lie alors, avec le rôle qu'elle lui donne — un
    indicateur d'office —, et l'outil sait que la vue la nomme (elle vit alors à travers la vue, pour tous les VI)."""
    d = globales(conteneurs(tmp_path, modele("volet")), [{"id": "g1", "name": "volet", "type": "i32", "default": 0}])
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert elements_de(d)["vues"]["var"] == "g1" and next(x for x in v["variables"] if x["id"] == "g1")["role"] == "indicator"
    commande = globales(conteneurs(tmp_path / "commande", modele("volet", vars=[{"var": "volet", "role": "control"}])), [{"id": "g1", "name": "volet", "type": "string", "default": ""}])
    assert verifie(commande)[:2] == (0, []) and cli("gen", commande)[0] == 0
    assert next(x for x in vue_json(commande)["variables"] if x["id"] == "g1")["role"] == "control"


def test_cent_onglets(tmp_path):
    """Des onglets en ont cent au plus : au-delà, le projet ne se construit pas."""
    d = conteneurs(tmp_path, modele(elements=[{"id": "t", "kind": "tabs", "x": 0, "y": 0, "pages": [{"id": f"o{k}"} for k in range(100)]}]))
    assert verifie(d) == (0, [], [])
    trop = conteneurs(tmp_path / "trop", modele(elements=[{"id": "t", "kind": "tabs", "x": 0, "y": 0, "pages": [{"id": f"o{k}"} for k in range(101)]}]))
    assert verifie(trop)[:2] == (1, [VUE + " : les onglets « t » ont plus de 100 onglets."])


def test_un_conteneur_est_sur_un_ecran_avec_ce_qu_il_contient(tmp_path):
    """Dans une vue à plusieurs écrans, un panneau est sur un écran comme tout élément, et ce qu'il contient y est avec
    lui : un élément posé dedans ne dit pas d'écran, et celui qu'il dirait ne compte pas."""
    elements = [
        {"id": "p", "kind": "panel", "screen": "mesures", "x": 0, "y": 0},
        {"id": "dedans", "kind": "field", "var": "saisie", "in": "p", "screen": "accueil", "x": 4, "y": 4},
        {"id": "partout", "kind": "panel", "x": 300, "y": 0},
        {"id": "aussi", "kind": "label", "in": "partout", "screen": "accueil", "x": 4, "y": 4, "text": "Partout"},
    ]
    d = conteneurs(tmp_path, {"format": 5, "window": {"w": 500, "h": 380}, "screens": ECRANS, "items": elements})
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert {k: x.get("screen") for k, x in elements_de(d).items()} == {"p": "mesures", "dedans": None, "partout": None, "aussi": None}


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoVueOnglets, le banc de mesure de DemoVueEcrans rangé dans un panneau et des onglets : « Réglages », un panneau,
    garde la consigne et la tolérance ; « Mesures » et « Relevés », deux onglets, se partagent le reste. Le projet se
    vérifie sans une remarque ; son programme sert la page qui dessine la vue, et vue.json porte le panneau, les onglets,
    ce que chacun contient et la variable « onglet », une entrée du VI que la fenêtre règle. Le diagramme ne mesure que
    sur l'onglet « Mesures » : sur l'autre la boucle tourne, le voyant « mesure en cours » est éteint et la tension ne
    bouge pas. « Relever » ajoute aux relevés, « Arrêter » finit la boucle, et la fenêtre se ferme."""
    d = str(tmp_path / "DemoVueOnglets")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoVueOnglets", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["vue.ihm.json"]
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["fit"], v["end"], v["stop"], v["drawn"], v["own"]) == ("Banc de mesure", 820, 500, "scale", "close", "v4", True, [])
    assert "screens" not in v and "screen" not in v
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("consigne", "control"), ("tolérance", "control"), ("relever", "control"), ("arrêter", "control"), ("onglet", "control"), ("tension", "indicator"),
        ("dans la tolérance", "indicator"), ("relevés", "indicator"), ("mesure en cours", "indicator"), ("nombre de relevés", "indicator"), ("évolution", "indicator"), ("tours", "indicator")]
    assert [(x["id"], x["kind"], x.get("in"), x.get("page"), x.get("var")) for x in v["items"]] == [
        ("titre", "label", None, None, None), ("reglages", "panel", None, None, None), ("consigne", "slider", "reglages", None, "v1"),
        ("tolerance", "field", "reglages", None, "v2"), ("note", "label", "reglages", None, None), ("classeur", "tabs", None, None, "v5"),
        ("tension", "field", "classeur", "mesures", "v6"), ("voyant", "led", "classeur", "mesures", "v7"), ("relever", "button", "classeur", "mesures", "v3"),
        ("courbe", "chart", "classeur", "mesures", "v11"), ("liste", "list", "classeur", "releves", "v8"), ("nombre", "field", "classeur", "releves", "v10"),
        ("encours", "led", None, None, "v9"), ("tours", "field", None, None, "v12"), ("arreter", "button", None, None, "v4")]
    classeur = next(x for x in v["items"] if x["id"] == "classeur")
    assert classeur["pages"] == [{"id": "mesures", "title": "Mesures"}, {"id": "releves", "title": "Relevés"}] and "side" not in classeur
    pres = lambda x, consigne: abs(x - consigne) <= 0.1501            # la tension : la consigne, à 0,15 V près
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})
    assert i.bonjour("p1", traced={"v11": 300}) == (200, OUI)
    # Personne n'a encore dit l'onglet : la boucle tourne, et rien n'est mesuré.
    i.attend(lambda p: p.valeurs.get("v12", 0) >= 3)
    assert i.valeurs["v5"] == "" and i.valeurs["v9"] is False and i.valeurs["v6"] == 0 and i.valeurs["v8"] == []
    # La fenêtre montre « Mesures », son premier onglet, et le dit : la tension suit la consigne, « Relever » ajoute aux relevés.
    assert i.regle("v5", "mesures")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v9"] is True and pres(p.valeurs["v6"], 5))
    assert i.regle("v1", 8)[1]["ok"] is True and i.regle("v2", 1)[1]["ok"] is True
    i.attend(lambda p: pres(p.valeurs["v6"], 8) and p.valeurs["v7"] is True)
    assert appuie(i, "v3")[1]["ok"] is True
    i.attend(lambda p: len(p.valeurs["v8"]) == 1 and p.valeurs["v10"] == 1)
    # « Relevés » : la mesure s'arrête, la boucle continue ; la tension reste ce qu'elle était.
    assert i.regle("v5", "releves")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v9"] is False)
    tension, tours = i.etat()["values"].get("v6", i.valeurs["v6"]), i.valeurs["v12"]
    i.attend(lambda p: p.valeurs["v12"] >= tours + 3)
    assert i.valeurs["v6"] == tension and pres(tension, 8) and i.valeurs["v8"] == [i.valeurs["v8"][0]] and i.valeurs["v10"] == 1
    assert appuie(i, "v4")[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[-2:] == ["mesure en cours = false", "nombre de relevés = 1"], i.sorties


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : son modèle, relu puis enregistré par l'outil, ne change pas d'un
    octet ; son VI non plus ; choisir à nouveau la vue web n'y touche pas. Son modèle est au format 5, celui des panneaux
    et des onglets ; son VI à celui de DemoVueEcrans, dont il ne diffère que par ses textes et le nom d'une variable :
    ranger une vue dans des conteneurs ne change rien à ce qu'un VI enregistre."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueOnglets")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueOnglets", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueOnglets")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueOnglets", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueOnglets", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    modele_, vi = json.loads(avant["ihm/principale/vue.ihm.json"]), json.loads(avant["Main.vi.json"])
    assert modele_["format"] == 5 and list(modele_) == ["format", "window", "items"] and "screen" not in modele_["window"]
    assert [list(e)[:5] for e in modele_["items"] if e["id"] in ("tension", "consigne", "classeur")] == [
        ["id", "kind", "in", "var", "x"], ["id", "kind", "var", "x", "y"], ["id", "kind", "in", "page", "var"]]
    autre = json.loads(lit(ROOT, "examples", "DemoVueEcrans", "Main.vi.json"))
    assert vi["format"] == autre["format"] == 42 and [x["id"] for x in vi["variables"]] == [x["id"] for x in autre["variables"]]
    assert [x["name"] for x in vi["variables"] if x["name"] not in [y["name"] for y in autre["variables"]]] == ["onglet"]
