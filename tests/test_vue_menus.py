"""Une barre de menus, dans le cœur : le décor d'une vue web qui porte des menus et leurs articles (« menu »). Le format 6
de vue.ihm.json, que ne prend qu'une vue qui en a une ; ce que l'outil lit de ses menus (« menus »), ce qu'il en écarte
et ce qu'il en refuse — les règles sont celles de l'éditeur et de la page (menusOf, web/js/sheet.js), et l'essai les
joue des deux côtés — ; le bord où elle est collée (« dock ») et la place que l'éditeur lui donne (dockedRect) ; la
variable qui reçoit le nom de l'article choisi (« var »), une commande de texte ; ce que vue.json en porte, pour la page
du programme.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La page dans un navigateur — les menus déroulés aux quatre
bords, le clavier, l'article qui arrive au diagramme — et l'onglet « Vue web » de l'éditeur sont dans
tests/test_ui_vue_menus.py. L'exemple DemoVueMenus est joué ici sans fenêtre, par ses variables.

    python3 -m pytest tests/test_vue_menus.py
"""
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_core import cli, wire
from test_evenements import FERMEE, cadre, change, fin, plus_un, sorties_de, structure, tourne
from test_face_avant import genere, projet
from test_globales_ihm import globales
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI as PRIS
from test_variables import var, wr
from test_vue_dessinee import MODELE as SANS_BARRE, FICHIERS
from test_vue_ecrans import ECRANS, navigue, roles
from test_vue_web import compteur, lit, verifie, vue, vue_json

# Les menus de la vue d'essai : « Fichier » a trois articles, dont un grisé, et un séparateur ; « Affichage » en a deux,
# dont un sans titre — son nom en tient lieu ; « Aide » n'en a aucun : c'est un article lui-même.
MENUS = [
    {"id": "fichier", "title": "Fichier", "items": [
        {"id": "ouvrir", "title": "Ouvrir…"}, {"id": "enregistrer", "title": "Enregistrer", "dimmed": True}, {"sep": True}, {"id": "quitter", "title": "Quitter"}]},
    {"id": "affichage", "title": "Affichage", "items": [{"id": "grand"}, {"id": "petit", "title": "Petit"}]},
    {"id": "aide", "title": "Aide"},
]
# La vue d'essai : la barre, en haut de la fenêtre ; ce que le diagramme a vu ; de quoi arrêter.
ELEMENTS = [
    {"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 500, "h": 30, "menus": MENUS},
    {"id": "vu", "kind": "text", "var": "vu", "x": 20, "y": 50, "w": 200},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 120, "text": "Arrêter"},
]
NOM = " (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »). Il est ignoré."
VUE = "ihm/principale/vue.ihm.json"
BARRE = VUE + " : la barre de menus « menus »"
LA_VUE = "La vue web « principale »"
CHOISI = LA_VUE + " : l'article choisi dans la barre de menus « menus » "
EXEMPLE = os.path.join(ROOT, "examples", "DemoVueMenus")


def modele(variable=None, elements=ELEMENTS, **autre):
    """Le modèle de la vue d'essai. variable : celle qui reçoit le nom de l'article choisi dans « menus »."""
    fenetre = {"title": "Menus", "w": 500, "h": 380, "stop": "arrêter", **autre.pop("window", {})}
    items = [{**e, **({"var": variable} if variable and e["id"] == "menus" else {})} for e in elements]
    return {"format": 6, "window": fenetre, "items": items, **autre}


def barre(menus, **autre):
    """Les éléments d'une vue qui n'a qu'une barre, avec ces menus."""
    return [{"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 500, "h": 30, "menus": menus, **autre}]


def menus_(root, vue_=None, fichiers=None, nom="Menus"):
    """Un projet dont le VI principal est « navigue » (tests/test_vue_ecrans.py), et dont la vue web a une barre de menus."""
    return vue(projet(root, {"Main": navigue()}, nom=nom), modele() if vue_ is None else vue_, fichiers or {})


def elements_de(d):
    return {x["id"]: x for x in vue_json(d)["items"]}


def node(script, *arguments):
    """Joue un module de l'éditeur sous Node, et rend ce qu'il écrit (du JSON)."""
    r = subprocess.run(["node", "--input-type=module", "-e", script, *[json.dumps(a) for a in arguments]], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def compris(element):
    """Ce que l'éditeur et la page comprennent des menus d'une barre (menusOf, web/js/sheet.js) : chaque menu, ses
    articles et ses séparateurs dans l'ordre ; un menu sans article n'en dit pas."""
    script = ("import { menusOf } from './web/js/viewsheet.js';"
              "const sans = (m) => { const { items, ...reste } = m; return items.length ? { ...reste, items } : reste; };"
              "process.stdout.write(JSON.stringify(menusOf(JSON.parse(process.argv[1])).map(sans)));")
    return node(script, element)


# --- ce que l'outil lit, ce qu'il génère ------------------------------------------------------------------------------------

def test_une_vue_a_barre_de_menus(tmp_path):
    """Un modèle qui a une barre de menus se vérifie sans une remarque. vue.json porte la barre telle que le modèle la
    dit : sa place, ses menus et leurs articles dans l'ordre, et la variable qui reçoit l'article choisi par son
    identifiant, qu'on l'ait écrite par son nom ou par son identifiant. Cette variable, une entrée du VI, est une commande :
    c'est la fenêtre qui y écrit. Rien d'autre ne change dans le programme : c'est sa page qui déroule les menus, et le C++
    du diagramme est celui de la même vue sans barre."""
    d = menus_(tmp_path, modele("écran"))
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0, out
    v = vue_json(d)
    assert v["drawn"] is True and "screens" not in v
    assert [(x["id"], x["kind"]) for x in v["items"]] == [("menus", "menu"), ("vu", "text"), ("arret", "button")]
    assert elements_de(d)["menus"] == {"id": "menus", "kind": "menu", "var": "ecran", "x": 0, "y": 0, "w": 500, "h": 30, "menus": MENUS}
    assert roles(d)["ecran"] == "control" and roles(d)["vu"] == "indicator"
    principal, face = genere(d, "main.cpp"), genere(d, "face_Main.cpp")
    par_identifiant = menus_(tmp_path / "id", modele("ecran"))
    assert cli("gen", par_identifiant)[0] == 0 and vue_json(par_identifiant) == v
    # La même vue sans barre, au format 2 : le même C++.
    sans = menus_(tmp_path / "sans", {"format": 2, "window": modele()["window"], "items": ELEMENTS[1:]})
    assert verifie(sans) == (0, [], []) and cli("gen", sans)[0] == 0
    assert genere(sans, "main.cpp") == principal and genere(sans, "face_Main.cpp") == face
    # Sans variable, une barre n'en lie aucune, et son élément n'en nomme pas : ses articles ne se lisent alors que dans
    # la page (l'événement « filaire-menu »), ou mènent à un écran.
    libre = menus_(tmp_path / "libre")
    assert verifie(libre) == (0, [], []) and cli("gen", libre)[0] == 0 and "var" not in elements_de(libre)["menus"]
    # L'éditeur et la page comprennent les mêmes menus que l'outil.
    assert compris(elements_de(d)["menus"]) == MENUS == compris(ELEMENTS[0])


def test_le_modele_tel_que_l_outil_l_ecrit(tmp_path):
    """L'outil écrit le modèle à sa façon : la barre sur sa ligne, ses clés connues d'abord — son nom, sa sorte, sa
    variable, sa place —, puis ses réglages, tels qu'ils sont dits ; un menu, un article s'écrivent nom, titre, « dimmed »
    s'il est grisé, « to » s'il mène à un écran, puis ses articles — le titre sans blancs autour, absent s'il est vide, et
    rien de ce qu'on n'y connaît pas. Le format est 6 dès que la vue a une barre de menus — ce qu'une version d'avant
    écarterait en lisant — et reste celui d'avant pour toute autre vue."""
    d = menus_(tmp_path, {"format": 2, "items": []})
    items = [
        {"kind": "menu", "y": 0, "x": 0, "dock": "left", "var": "écran", "h": 300, "w": 160, "size": 14, "menus": [
            {"title": "  Fichier  ", "id": "fichier", "inconnu": 1, "items": [
                {"title": "Ouvrir…", "id": "ouvrir", "to": "mesures", "dimmed": False, "couleur": "rouge"}, {"sep": True, "id": "trait"}, {"id": "quitter", "title": "", "dimmed": True}]},
            {"id": "aide", "dimmed": True, "to": "+1", "items": []}]},
        {"id": "note", "kind": "label", "x": 200, "y": 20, "text": "Une note"},
    ]
    with Server(workspace=str(tmp_path)) as srv:
        code, lue = srv.get("/api/view?project=Menus")
        assert code == 200 and lue["model"] == {"format": 2, "window": {"w": 640, "h": 480}, "items": []}
        envoye = {"window": {"w": 500, "h": 300}, "screens": ECRANS[:2], "items": items}
        code, res = srv.post("/api/view/save", {"project": "Menus", "model": envoye, "digest": lue["digest"]})
        assert code == 200 and res["ok"] is True, res
        texte = lit(d, "ihm", "principale", "vue.ihm.json")
        assert texte == """{
  "format": 6,
  "window": {"w": 500, "h": 300},
  "screens": [
    {"id": "accueil", "title": "Accueil"},
    {"id": "mesures", "title": "Mesures"}
  ],
  "items": [
    {"id": "e1", "kind": "menu", "var": "écran", "x": 0, "y": 0, "w": 160, "h": 300, "dock": "left", "size": 14, "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…", "to": "mesures"}, {"sep": true}, {"id": "quitter", "dimmed": true}]}, {"id": "aide", "dimmed": true, "to": "+1"}]},
    {"id": "note", "kind": "label", "x": 200, "y": 20, "text": "Une note"}
  ]
}
"""
        # Relu, il est ce que l'outil a écrit ; enregistré tel qu'il a été relu, il ne change pas d'un octet.
        code, relue = srv.get("/api/view?project=Menus")
        assert relue["digest"] == res["digest"] and relue["model"] == json.loads(texte)
        assert srv.post("/api/view/save", {"project": "Menus", "model": relue["model"], "digest": relue["digest"]})[1]["digest"] == res["digest"]
        assert lit(d, "ihm", "principale", "vue.ihm.json") == texte
        ecrit = lambda m: (srv.post("/api/view/save", {"project": "Menus", "model": m, "digest": ""})[0], json.loads(lit(d, "ihm", "principale", "vue.ihm.json")))  # noqa: E731
        # Une barre seule, sans un menu : le format 6, et ses menus s'écrivent, vides.
        assert ecrit({"items": [{"id": "b", "kind": "menu", "x": 0, "y": 0}]}) == (200, {"format": 6, "window": {"w": 640, "h": 480}, "items": [
            {"id": "b", "kind": "menu", "x": 0, "y": 0, "menus": []}]})
        # Sans barre : une vue comme avant — au format 5 avec un panneau, au format 2 sans.
        assert ecrit({"items": [{"id": "p", "kind": "panel", "x": 0, "y": 0}, items[1]]})[1]["format"] == 5
        assert ecrit({"items": [items[1]]}) == (200, {"format": 2, "window": {"w": 640, "h": 480}, "items": [items[1]]})
    # La vue d'essai de tests/test_vue_dessinee.py, qui n'a pas de barre : l'outil l'écrit au format 2, comme avant.
    simple = compteur(tmp_path / "simple", SANS_BARRE, FICHIERS)
    with Server(workspace=str(tmp_path / "simple")) as srv:
        lue = srv.get("/api/view?project=Compteur")[1]
        assert srv.post("/api/view/save", {"project": "Compteur", "model": lue["model"], "digest": lue["digest"]})[0] == 200
    relu = json.loads(lit(simple, "ihm", "principale", "vue.ihm.json"))
    assert relu == SANS_BARRE and list(relu) == ["format", "window", "items"]


# --- ce que l'onglet « Erreurs » dit d'une barre de menus -------------------------------------------------------------------

def test_ce_qu_une_barre_de_menus_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement, et la fenêtre s'en passe. Un menu, un article qui ne dit pas son nom ;
    un nom qui ne convient pas — la règle est celle du nom d'un élément — ; un nom qui sert deux fois dans la barre, que ce
    soit à deux menus, à deux articles ou à un menu et à un article : la variable de la barre ne les distinguerait pas. Un
    menu écarté l'est avec ses articles. Un article qui a ses propres articles les perd : un menu n'a pas de sous-menu.
    Une barre sans aucun menu ne montre rien. De ce que l'outil garde, l'éditeur et la page comprennent la même chose."""
    menus = [
        {"title": "Sans nom", "items": [{"id": "perdu"}]},
        "texte",
        {"id": "fichier", "title": "Fichier", "items": [
            {"title": "Sans nom"}, 12, {"id": "é1"}, {"id": "filaire-article"}, {"id": "ouvrir", "title": "Ouvrir…"}, {"id": "ouvrir", "title": "Encore"},
            {"id": "fichier", "title": "Comme son menu"}, {"sep": True}, {"id": "recents", "title": "Récents", "items": [{"id": "dernier"}]}]},
        {"id": "é2", "items": [{"id": "sous-e2"}]},
        {"id": "ouvrir", "title": "Comme un article", "items": [{"id": "sous-ouvrir"}]},
        {"id": "fichier", "title": "Encore"},
        {"id": "aide"},
    ]
    elements = barre(menus) + [{"id": "vide", "kind": "menu", "x": 0, "y": 100}, {"id": "creuse", "kind": "menu", "x": 0, "y": 200, "menus": [{"title": "Rien"}]}]
    d = menus_(tmp_path, modele(elements=elements))
    code, erreurs, avertissements = verifie(d)
    assert (code, erreurs) == (0, [])
    assert avertissements == [
        BARRE + " : un menu ne dit pas son nom (« id »). Il est ignoré.",
        BARRE + " : un menu ne dit pas son nom (« id »). Il est ignoré.",
        BARRE + " : un article ne dit pas son nom (« id »). Il est ignoré.",
        BARRE + " : un article ne dit pas son nom (« id »). Il est ignoré.",
        BARRE + " : « é1 » ne convient pas au nom d'un article" + NOM,
        BARRE + " : « filaire-article » ne convient pas au nom d'un article" + NOM,
        BARRE + " : le nom « ouvrir » sert deux fois, et la variable de la barre ne les distinguerait pas. Le second est ignoré.",
        BARRE + " : le nom « fichier » sert deux fois, et la variable de la barre ne les distinguerait pas. Le second est ignoré.",
        BARRE + " : l'article « recents » a ses propres articles (« items »), et un menu n'a pas de sous-menu. Ils sont ignorés.",
        BARRE + " : « é2 » ne convient pas au nom d'un menu" + NOM,
        BARRE + " : le nom « ouvrir » sert deux fois, et la variable de la barre ne les distinguerait pas. Le second est ignoré.",
        BARRE + " : le nom « fichier » sert deux fois, et la variable de la barre ne les distinguerait pas. Le second est ignoré.",
        VUE + " : la barre de menus « vide » n'a aucun menu (« menus ») : elle ne montre rien.",
        VUE + " : la barre de menus « creuse » : un menu ne dit pas son nom (« id »). Il est ignoré.",
        VUE + " : la barre de menus « creuse » n'a aucun menu (« menus ») : elle ne montre rien.",
    ]
    assert cli("gen", d)[0] == 0
    lus = elements_de(d)
    garde = [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…"}, {"sep": True}, {"id": "recents", "title": "Récents"}]}, {"id": "aide"}]
    assert lus["menus"]["menus"] == garde and lus["vide"]["menus"] == [] and lus["creuse"]["menus"] == []
    assert compris(lus["menus"]) == garde and compris(lus["vide"]) == [] and compris(lus["creuse"]) == []
    # Un nom repris, un nom absent : l'éditeur et la page les écartent déjà du modèle tel qu'il est écrit.
    repris = barre([{"title": "Sans nom"}, {"id": "a", "items": [{"id": "b"}, {"id": "a"}, {"id": "b"}, {"sep": True}]}, {"id": "b"}, {"id": "c"}])[0]
    assert compris(repris) == [{"id": "a", "items": [{"id": "b"}, {"sep": True}]}, {"id": "c"}]
    d2 = menus_(tmp_path / "repris", modele(elements=[repris]))
    assert verifie(d2)[:2] == (0, []) and cli("gen", d2)[0] == 0 and elements_de(d2)["menus"]["menus"] == compris(repris)


def test_deux_cents_lignes(tmp_path):
    """Une barre a deux cents lignes au plus — ses menus, leurs articles et leurs séparateurs : au-delà, le projet ne se
    construit pas, et la barre le dit une fois."""
    lignes = lambda n: [{"id": "m", "items": [{"sep": True} if k % 10 == 9 else {"id": f"a{k}"} for k in range(n - 1)]}]  # noqa: E731
    d = menus_(tmp_path, modele(elements=barre(lignes(200))))
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert len(elements_de(d)["menus"]["menus"][0]["items"]) == 199
    trop = menus_(tmp_path / "trop", modele(elements=barre(lignes(203))))
    assert verifie(trop)[:2] == (1, [BARRE + " a plus de 200 menus, articles et séparateurs."])
    # Deux barres comptent chacune pour elle.
    deux = barre(lignes(200)) + [{**barre(lignes(150))[0], "id": "autres", "y": 100, "menus": [{"id": "n", "items": [{"id": f"b{k}"} for k in range(150)]}]}]
    assert verifie(menus_(tmp_path / "deux", modele(elements=deux))) == (0, [], [])


def test_un_article_qui_mene_a_un_ecran(tmp_path):
    """Dans une vue qui a des écrans, un article — ou un menu sans article — peut mener à l'un d'eux (« to ») : son nom,
    « +1 », le suivant, ou « -1 », le précédent, comme un bouton d'écran, dont il suit la règle dans la fenêtre : celui qui
    ne mène nulle part y est grisé. Un écran que la vue n'a pas : l'outil dit qu'il le sera toujours. Une vue sans
    écrans : l'article se choisit, et ne mène nulle part ; l'outil le dit aussi."""
    menus = [{"id": "aller", "title": "Aller", "items": [{"id": "debut", "to": "accueil"}, {"id": "suite", "to": "+1"}, {"id": "retour", "to": "-1"}, {"id": "loin", "to": "ailleurs"}]},
             {"id": "fin", "to": "reglages"}, {"id": "nulle-part", "to": "+2"}]
    d = menus_(tmp_path, modele("écran", elements=barre(menus), screens=ECRANS))
    code, erreurs, avertissements = verifie(d)
    assert (code, erreurs) == (0, []) and avertissements == [
        LA_VUE + " : l'article « loin » de la barre de menus « menus » mène à « ailleurs », un écran que la vue n'a pas : il est grisé, et ne se choisit pas.",
        LA_VUE + " : l'article « nulle-part » de la barre de menus « menus » mène à « +2 », un écran que la vue n'a pas : il est grisé, et ne se choisit pas.",
    ]
    assert cli("gen", d)[0] == 0 and elements_de(d)["menus"]["menus"] == menus
    # La barre est sur tous les écrans, comme la barre d'écrans : elle ne dit pas le sien.
    assert "screen" not in elements_de(d)["menus"]
    sans = menus_(tmp_path / "sans", modele(elements=barre(menus[:1])))
    code, erreurs, avertissements = verifie(sans)
    assert (code, erreurs) == (0, []) and avertissements == [
        LA_VUE + f" : l'article « {nom} » de la barre de menus « menus » mène à « {vers} » (« to »), et la vue n'a pas d'écrans : il n'y mène pas."
        for nom, vers in (("debut", "accueil"), ("suite", "+1"), ("retour", "-1"), ("loin", "ailleurs"))]


REFUS = [
    ("inconnue", "ailleurs", {}, "(« var » : « ailleurs ») : le VI principal « Main » n'a pas de variable « ailleurs » (ni de ce nom, ni de cet identifiant)."),
    ("un nombre", "demande", {}, "(« var » : « demande ») : « demande » (entier (I32)) ne reçoit pas le nom d'un article. Il faut un texte."),
    ("un booléen", "appui", {}, "(« var » : « appui ») : « appui » (booléen) ne reçoit pas le nom d'un article. Il faut un texte."),
    ("une sortie", "vu", {}, "(« var » : « vu ») : « vu » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. Il faut une commande."),
    ("une locale que rien ne lie", "page", {},
     "(« var » : « page ») : « page » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. Liez-la en commande (un élément qui la règle, ou « vars »)."),
    ("une locale liée en indicateur", "page", {"vars": [{"var": "page", "role": "indicator"}]},
     "(« var » : « page ») : « page » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. Liez-la en commande (un élément qui la règle, ou « vars »)."),
]


@pytest.mark.parametrize("quoi,variable,autre,erreur", REFUS, ids=[r[0] for r in REFUS])
def test_une_variable_qui_ne_recoit_pas_l_article(tmp_path, quoi, variable, autre, erreur):
    """La variable qui reçoit le nom de l'article choisi est un texte que la fenêtre règle : une commande du VI principal,
    ou une variable locale ou globale liée en commande. Une variable qu'on n'a pas, un nombre, un booléen, une sortie, une
    variable locale que rien ne lie en commande sont refusés, et le projet ne se construit pas."""
    d = menus_(tmp_path, modele(variable, **autre))
    code, erreurs, _ = verifie(d)
    assert code == 1 and erreurs == [CHOISI + erreur]


ROLES = [
    ("écran", {}, None, "ecran"),                                                # une entrée : une commande
    ("page", {"vars": [{"var": "page", "role": "control"}]}, None, "page"),      # une locale que « vars » lie en commande
    ("page", {}, {"id": "saisi", "kind": "text", "var": "page", "role": "control", "x": 20, "y": 200}, "page"),   # ou qu'un élément règle
]


@pytest.mark.parametrize("variable,autre,element,identifiant", ROLES, ids=["une entrée", "une locale liée par « vars »", "une locale qu'un élément règle"])
def test_la_variable_de_la_barre_est_une_commande(tmp_path, variable, autre, element, identifiant):
    """Une entrée du VI principal est une commande d'office ; une variable locale l'est quand la vue la lie ainsi — par
    « vars », ou par un élément qui la règle. vue.json la nomme par son identifiant sur l'élément de la barre."""
    d = menus_(tmp_path, modele(variable, elements=ELEMENTS + ([element] if element else []), **autre))
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    assert elements_de(d)["menus"]["var"] == identifiant and roles(d)[identifiant] == "control"


def test_une_variable_globale_recoit_l_article(tmp_path):
    """Une variable globale du projet, un texte, peut recevoir l'article choisi : la vue la lie alors en commande
    (« vars »), et tous les VI qui la lisent voient le choix. Liée en indicateur, ou pas liée, elle est refusée comme une
    variable locale."""
    texte = [{"id": "g1", "name": "choix", "type": "string", "default": ""}]
    d = globales(menus_(tmp_path, modele("choix", vars=[{"var": "choix", "role": "control"}])), texte)
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert elements_de(d)["menus"]["var"] == "g1" and next(x for x in v["variables"] if x["id"] == "g1")["role"] == "control"
    seule = globales(menus_(tmp_path / "seule", modele("choix")), texte)
    assert verifie(seule)[:2] == (1, [CHOISI + "(« var » : « choix ») : « choix » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. "
                                      "Liez-la en commande (un élément qui la règle, ou « vars »)."])
    nombre = globales(menus_(tmp_path / "nombre", modele("choix", vars=[{"var": "choix", "role": "control"}])), [{"id": "g1", "name": "choix", "type": "i32", "default": 0}])
    assert verifie(nombre)[:2] == (1, [CHOISI + "(« var » : « choix ») : « choix » (entier (I32)) ne reçoit pas le nom d'un article. Il faut un texte."])


def test_une_barre_dans_un_panneau_et_sur_un_ecran(tmp_path):
    """Une barre de menus est un élément comme un autre : elle se pose dans un panneau ou sur un onglet (« in », « page »),
    et une vue en a autant qu'on veut, chacune avec sa variable ou avec la même. Posée d'office sur tous les écrans, elle
    peut n'être que sur l'un d'eux (« screen »)."""
    elements = [
        {"id": "menus", "kind": "menu", "var": "écran", "x": 0, "y": 0, "w": 500, "h": 30, "menus": MENUS},
        {"id": "boite", "kind": "panel", "screen": "mesures", "x": 20, "y": 60, "w": 300, "h": 200, "text": "Boîte"},
        {"id": "dans-la-boite", "kind": "menu", "var": "écran", "in": "boite", "x": 0, "y": 0, "w": 298, "h": 30, "dock": "bottom", "menus": [{"id": "outils", "items": [{"id": "regle"}]}]},
        {"id": "ailleurs", "kind": "menu", "screen": "reglages", "x": 0, "y": 300, "w": 160, "h": 80, "dock": "right", "menus": [{"id": "seul"}]},
    ]
    d = menus_(tmp_path, modele(elements=elements, screens=ECRANS))
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    lus = elements_de(d)
    assert {k: (x.get("screen"), x.get("in"), x.get("var"), x.get("dock")) for k, x in lus.items()} == {
        "menus": (None, None, "ecran", None), "boite": ("mesures", None, None, None), "dans-la-boite": (None, "boite", "ecran", "bottom"), "ailleurs": ("reglages", None, None, "right")}


# --- la place d'une barre collée à son bord ---------------------------------------------------------------------------------

def test_la_place_d_une_barre_collee():
    """C'est l'éditeur qui colle une barre à son bord (dockedRect, web/js/sheet.js) : elle en prend toute la longueur, et
    garde son épaisseur — d'office 30 px couchée, ou la taille de ses lettres plus 16, et 160 px debout. « dock » dit le
    bord : en haut d'office, pour une valeur qu'on ne connaît pas aussi. Dans un panneau ou des onglets, le bord est celui
    de leur intérieur (innerBox) : sous le titre du panneau, à côté de la barre d'onglets, en deçà de la bordure."""
    script = """
import { dockedRect, isDocked, menuThickness, dockOf, innerBox } from './web/js/viewsheet.js';
const cas = JSON.parse(process.argv[1]);
process.stdout.write(JSON.stringify(cas.map(([item, room]) => (room
  ? [dockOf(item), menuThickness(item), Object.values(dockedRect(item, room)), isDocked(item, room)]
  : Object.values(innerBox(item))))));
"""
    piece = {"w": 500, "h": 380}
    b = lambda **k: {"id": "m", "kind": "menu", **k}  # noqa: E731
    assert node(script, [
        [b(), piece], [b(dock="bottom"), piece], [b(dock="left"), piece], [b(dock="right"), piece], [b(dock="ailleurs"), piece],
        [b(size=24), piece], [b(size=24, dock="left"), piece], [b(dock="bottom", h=44), piece], [b(dock="right", w=200), piece],
        [b(x=0, y=0, w=500, h=30), piece], [b(x=0, y=0, w=499, h=30), piece], [b(x=0, y=1, w=500, h=30), piece], [b(x=0, y=350, w=500, h=30, dock="bottom"), piece],
        [b(x=340, y=0, w=160, h=380, dock="right"), piece], [b(x=0, y=0, w=160, h=380, dock="right"), piece], [b(dock="bottom", h=400), {"w": 100, "h": 50}],
    ]) == [
        ["top", 30, [0, 0, 500, 30], False], ["bottom", 30, [0, 350, 500, 30], False], ["left", 160, [0, 0, 160, 380], False], ["right", 160, [340, 0, 160, 380], False],
        ["top", 30, [0, 0, 500, 30], False],
        ["top", 40, [0, 0, 500, 40], False], ["left", 160, [0, 0, 160, 380], False], ["bottom", 30, [0, 336, 500, 44], False], ["right", 160, [300, 0, 200, 380], False],
        ["top", 30, [0, 0, 500, 30], True], ["top", 30, [0, 0, 500, 30], False], ["top", 30, [0, 0, 500, 30], False], ["bottom", 30, [0, 350, 500, 30], True],
        ["right", 160, [340, 0, 160, 380], True], ["right", 160, [340, 0, 160, 380], False], ["bottom", 30, [0, 0, 100, 400], False],
    ]
    # L'intérieur d'un conteneur : { x, y, w, h }, compté du coin de sa boîte.
    p = lambda **k: [{"id": "p", "kind": "panel", "w": 300, "h": 200, **k}, None]  # noqa: E731
    t = lambda **k: [{"id": "t", "kind": "tabs", "w": 300, "h": 200, "pages": [{"id": "un"}], **k}, None]  # noqa: E731
    assert node(script, [
        p(), p(text="Titre"), p(text="Titre", size=24), p(text="Titre", borderWidth=4), p(borderWidth=0), [{"id": "p", "kind": "panel"}, None],
        t(), t(side="bottom"), t(side="left"), t(side="right"), t(side="none"), t(size=24), t(borderWidth=3, side="left"), [{"id": "t", "kind": "tabs"}, None],
    ]) == [
        [1, 1, 298, 198], [1, 29, 298, 170], [1, 39, 298, 160], [4, 32, 292, 164], [0, 0, 300, 200], [1, 1, 238, 158],
        [1, 31, 298, 168], [1, 1, 298, 168], [121, 1, 178, 198], [1, 1, 178, 198], [1, 1, 298, 198], [1, 41, 298, 158], [123, 3, 174, 194], [1, 31, 318, 168],
    ]


def test_plusieurs_barres_collees_au_meme_endroit():
    """Plusieurs barres collées au même endroit se rangent dans l'ordre où elles sont dessinées (eachBarRoom,
    web/js/sheet.js) : la première prend tout son bord, chacune des suivantes ce qui reste au-delà des barres collées
    d'avant elle — de celles qu'on voit en même temps qu'elle. Une barre qui n'est pas à sa place ne prend rien aux
    suivantes. Une pièce qui ne part pas du coin (« x », « y ») décale la barre d'autant."""
    script = """
import { dockedRect, isDocked, roomBeside, eachBarRoom } from './web/js/viewsheet.js';
const [barres, seules] = JSON.parse(process.argv[1]);
const vues = [];
eachBarRoom(barres, () => ({ w: 500, h: 380 }), (a, b) => !seules.includes(a.id) && !seules.includes(b.id), (barre, piece) => {
  vues.push([barre.id, Object.values(piece), Object.values(dockedRect(barre, piece)), isDocked(barre, piece)]);
  return isDocked(barre, piece);
});
process.stdout.write(JSON.stringify([vues, Object.values(roomBeside({ x: 10, y: 20, w: 300, h: 200 }, { dock: 'right', x: 250, y: 20, w: 60, h: 200 }))]));
"""
    b = lambda nom, bord, *place: {"id": nom, "kind": "menu", "dock": bord, **dict(zip("xywh", place))}  # noqa: E731
    barres = [b("haut", "top", 0, 0, 500, 30), b("gauche", "left", 0, 30, 160, 350), b("libre", "top", 200, 100, 200, 30), b("bas", "bottom", 160, 340, 340, 40),
              b("droite", "right", 400, 30, 100, 310), b("seule", "left", 0, 0, 160, 380), b("dernier", "top", 160, 30, 240, 30)]
    vues, a_cote = node(script, [barres, ["seule"]])
    assert vues == [
        ["haut", [0, 0, 500, 380], [0, 0, 500, 30], True],
        ["gauche", [0, 30, 500, 350], [0, 30, 160, 350], True],                 # sous la barre du haut
        ["libre", [160, 30, 340, 350], [160, 30, 340, 30], False],              # pas à sa place : elle ne prend rien aux suivantes
        ["bas", [160, 30, 340, 350], [160, 340, 340, 40], True],
        ["droite", [160, 30, 340, 310], [400, 30, 100, 310], True],             # entre la barre du haut et celle du bas
        ["seule", [0, 0, 500, 380], [0, 0, 160, 380], True],                    # jamais vue avec les autres : tout son bord
        ["dernier", [160, 30, 240, 310], [160, 30, 240, 30], True],             # ce qui reste, au milieu
    ]
    assert a_cote == [10, 20, 240, 200]                                         # à gauche d'une barre collée à droite


# --- la structure d'événements ----------------------------------------------------------------------------------------------

def test_chaque_choix_est_un_evenement(tmp_path, lance):
    """Une structure d'événements reçoit ce qu'on choisit dans la fenêtre : l'article d'une barre de menus, l'onglet qu'on
    montre. Ce sont des réglages comme les autres, chacun d'une variable locale que la vue lie en commande, donc des
    « valeur changée » : une par choix, et deux quand on choisit deux fois de suite le même article. Le diagramme, qui
    attend sans délai, n'a rien à relire, ni rien à vider."""
    choisi, montre = plus_un("choix reçus", 1), plus_un("onglets montrés", 2)
    E = structure([
        cadre([change("choix")], [*choisi[0], wr("wa", "article", 240, 120), wr("wv", "venu de", 240, 180)],
              [*choisi[1], wire(20, ("E", "value"), ("wa", "in")), wire(21, ("E", "source"), ("wv", "in"))]),
        cadre([change("onglet")], [*montre[0], wr("wo", "page", 240, 120), wr("wb", "quittée", 240, 180)],
              [*montre[1], wire(22, ("E", "value"), ("wo", "in")), wire(23, ("E", "before"), ("wb", "in"))]),
        cadre([change("arreter"), FERMEE], *fin(3)),
    ])
    variables = [var("choix", "choix", "string", "local", ""), var("onglet", "onglet", "string", "local", "mesures"), var("arreter", "arrêter", "bool", "in", False)]
    variables += [var(nom, nom, sorte, "out", 0 if sorte == "i32" else "") for nom, sorte in
                  (("choix reçus", "i32"), ("article", "string"), ("venu de", "string"), ("onglets montrés", "i32"), ("page", "string"), ("quittée", "string"))]
    onglets = {"id": "o", "kind": "tabs", "var": "onglet", "x": 20, "y": 160, "w": 300, "h": 180,
               "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "reglages", "title": "Réglages"}]}
    vue_ = modele("choix", elements=[ELEMENTS[0], ELEMENTS[2], onglets], vars=[{"var": "choix", "role": "control"}, {"var": "onglet", "role": "control"}])
    d = vue(projet(tmp_path, {"Main": ([tourne([E], [])], [], variables)}), vue_, {})
    assert verifie(d) == (0, [], [])
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("choix") == "" and p.valeurs.get("onglet") == "mesures")   # les locales sont là quand le diagramme part
    for nieme, article in enumerate(("ouvrir", "quitter", "quitter", "aide"), 1):
        assert i.regle("choix", article) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("choix reçus") == nieme and p.valeurs.get("article") == article)
    assert i.valeurs["venu de"] == "choix" and i.valeurs["choix"] == "aide"          # rien ne la vide
    for nieme, (page, avant) in enumerate((("reglages", "mesures"), ("mesures", "reglages")), 1):
        assert i.regle("onglet", page) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("onglets montrés") == nieme and p.valeurs.get("page") == page and p.valeurs.get("quittée") == avant)
    assert i.regle("arreter", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    sorties = sorties_de(i.sorties)
    assert (sorties["choix reçus"], sorties["article"], sorties["onglets montrés"], sorties["page"]) == ("4", "aide", "2", "mesures"), i.sorties


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoVueMenus, un compteur que pilotent deux barres de menus : celle du haut, et celle de gauche, debout, qui
    commence sous elle. Le projet se vérifie sans une remarque ; son programme sert la page qui dessine la vue, et
    vue.json porte les deux barres, leurs menus, leur bord et leur variable, « choix » — une variable locale du VI, que
    la vue lie en commande. Joué ici sans fenêtre : chaque nom d'article écrit dans « choix » est lu par le diagramme, qui
    agit — « plus », « moins », « zero » —, le montre, le compte, et vide la variable ; le même, écrit trois fois, compte
    trois fois. « quitter » finit la boucle, et la fenêtre se ferme."""
    d = str(tmp_path / "DemoVueMenus")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoVueMenus", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["vue.ihm.json"]
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["end"], v["stop"], v["drawn"], v["own"]) == ("Compteur à menus", 600, 360, "close", "v4", True, [])
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("choix", "control"), ("compteur", "indicator"), ("dernier choix", "indicator"), ("arrêter", "control"), ("choix reçus", "indicator")]
    assert [(x["id"], x["kind"], x.get("var")) for x in v["items"]] == [
        ("menus", "menu", "v1"), ("cote", "menu", "v1"), ("valeur", "big", "v2"), ("dernier", "text", "v3"), ("recus", "field", "v5"), ("note", "label", None), ("arreter", "button", "v4")]
    haut, cote = v["items"][0], v["items"][1]
    assert [haut[k] for k in "xywh"] == [0, 0, 600, 30] and "dock" not in haut and [m["id"] for m in haut["menus"]] == ["fichier", "compteur", "aide"]
    assert [cote[k] for k in "xywh"] == [0, 30, 160, 330] and cote["dock"] == "left" and [m["id"] for m in cote["menus"]] == ["plus", "moins", "autres"]
    assert haut["menus"][0]["items"] == [{"id": "enregistrer", "title": "Enregistrer…", "dimmed": True}, {"sep": True}, {"id": "quitter", "title": "Quitter"}]
    assert i.bonjour("p1") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v2") == 0 and p.valeurs.get("v1") == "")
    # « plus », trois fois : le diagramme le lit, compte, et vide « choix » à chaque fois.
    for attendu in (1, 2, 3):
        assert i.regle("v1", "plus")[1]["ok"] is True
        i.attend(lambda p: p.valeurs["v2"] == attendu and p.valeurs["v1"] == "")
    assert i.regle("v1", "moins")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v2"] == 2 and p.valeurs["v3"] == "moins")
    assert i.regle("v1", "zero")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v2"] == 0 and p.valeurs["v3"] == "zero")
    # Un article que le diagramme ne connaît pas : il le montre et le compte, sans agir.
    assert i.regle("v1", "aide")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v3"] == "aide" and p.valeurs["v5"] == 6 and p.valeurs["v1"] == "")
    assert i.valeurs["v2"] == 0
    assert i.regle("v1", "quitter")[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[-3:] == ["compteur = 0", "dernier choix = quitter", "choix reçus = 7"], i.sorties


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : son modèle, relu puis enregistré par l'outil, ne change pas d'un
    octet ; son VI non plus ; choisir à nouveau la vue web n'y touche pas. Son modèle est au format 6, celui des barres de
    menus, et lie « choix » en commande (« vars ») ; son VI n'en sait rien : une barre de menus ne change pas ce qu'un VI
    enregistre."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueMenus")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueMenus", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueMenus")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueMenus", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueMenus", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    modele_, vi = json.loads(avant["ihm/principale/vue.ihm.json"]), json.loads(avant["Main.vi.json"])
    assert modele_["format"] == 6 and list(modele_) == ["format", "window", "items", "vars"] and modele_["vars"] == [{"var": "v1", "role": "control"}]
    assert [list(e) for e in modele_["items"][:2]] == [["id", "kind", "var", "x", "y", "w", "h", "menus"], ["id", "kind", "var", "x", "y", "w", "h", "dock", "menus"]]
    assert vi["format"] == 42 and [(x["name"], x["type"], x["scope"]) for x in vi["variables"]] == [
        ("choix", "string", "local"), ("compteur", "i32", "out"), ("dernier choix", "string", "out"), ("arrêter", "bool", "in"), ("choix reçus", "i32", "out")]
