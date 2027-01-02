"""La vue web dessinée, dans le cœur : le modèle d'une vue (ihm/<vue>/vue.ihm.json) qui a des éléments (« items ») au lieu
d'une page écrite à la main. Ce que l'outil en lit, en écarte et en refuse, et ce qu'en dit l'onglet « Erreurs » ; les
liaisons de ses éléments avec les variables du VI principal, et les formes qui conviennent à chaque type — les mêmes que
dans l'éditeur ; ce que l'outil génère (la page qui dessine la vue, ses modules, vue.json) et ce que le programme sert ;
ce que l'outil donne à l'éditeur de la vue (la lire, l'enregistrer, y ajouter une image, vérifier une vue qui n'est pas
encore enregistrée) ; l'exemple DemoVueDessinee.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La page dans un navigateur et l'onglet « IHM » de l'éditeur
sont dans tests/test_ui_vue_dessinee.py ; la page écrite à la main, dans tests/test_vue_web.py.

    python3 -m pytest tests/test_vue_dessinee.py
"""
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest

from harness import ROOT, Server
from harness import ecrit as pose   # « ecrit » nomme ici, dans plusieurs essais, ce que l'outil a écrit
from test_arrays import strict
from test_core import cli
from test_face_avant import TYPES, boucle, genere, projet
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_variables import var
from test_vue_web import BOITES, PAGE, POINT_PNG, compteur, fichiers_de, lit, ressource, verifie, vue, vue_json

EXEMPLE = os.path.join(ROOT, "examples", "DemoVueDessinee")
# La vue d'essai : la boucle de test_face_avant, ses entrées, ses sorties et ses deux variables locales, plus du décor.
MODELE = {"format": 2, "window": {"title": "Compteur dessiné", "w": 500, "h": 380, "fit": "scale", "stop": "arrêter"}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Compteur", "size": 18},
    {"id": "gain", "kind": "slider", "var": "gain", "x": 20, "y": 50, "w": 200, "min": 0, "max": 10},
    {"id": "produit", "kind": "field", "var": "produit", "x": 260, "y": 50, "digits": 2},
    {"id": "tours", "kind": "bar", "var": "tours", "x": 260, "y": 120, "max": 100},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 120, "text": "Arrêter"},
    {"id": "seuil", "kind": "field", "var": "seuil", "role": "control", "x": 20, "y": 200},
    {"id": "courbe", "kind": "chart", "var": "mémo", "x": 20, "y": 260, "w": 300, "h": 100, "more": ["tours", "produit"]},
    {"id": "cadre", "kind": "frame", "x": 10, "y": 40, "w": 480, "h": 330, "text": "Mesures"},
    {"id": "logo", "kind": "image", "x": 440, "y": 5, "src": "logo.png", "alt": "Logo"},
    {"id": "bloc", "kind": "html", "x": 340, "y": 260, "w": 140, "h": 60, "html": "<p>Bonjour</p>"},
]}
FICHIERS = {"logo.png": POINT_PNG, "perso.css": "#titre { color: #18222e; }\n", "perso.js": "window.perso = true;\n"}
# La page d'une vue dessinée : ce que le programme sert, et la ressource de l'outil dont c'est la copie.
PAGE_DESSINEE = [("index.html", "web/vue.html", "text/html; charset=utf-8"), ("filaire/style.css", "web/style.css", "text/css; charset=utf-8"),
                 ("filaire/vue.css", "web/vue.css", "text/css; charset=utf-8")] + [
    (f"filaire/js/{m}.js", f"web/js/{m}.js", "text/javascript; charset=utf-8") for m in
    ("vue", "viewsheet", "sheet", "gestures", "windows", "dialogbox", "elements", "table", "tree", "graph", "plot", "scale", "shapes", "types", "files", "decor", "filebrowser", "webframe",
     "rules", "util")]
FORMES = ["button", "switch", "check", "led", "field", "slider", "bar", "select", "text", "list", "group", "chart", "graph", "xy",
          "rocker", "toggle", "lit", "knob", "gauge", "tank", "thermo", "big", "table", "tree", "seven", "clock", "picture", "files", "web"]
NOMS = {"button": "un bouton", "switch": "un interrupteur", "check": "une case à cocher", "led": "un voyant", "field": "un champ", "slider": "une glissière", "bar": "une barre",
        "select": "une liste déroulante", "text": "un texte", "list": "une liste", "group": "un groupe", "chart": "un graphe déroulant", "graph": "un graphe", "xy": "un graphe XY",
        "rocker": "un interrupteur à bascule", "toggle": "un interrupteur à levier", "lit": "un bouton lumineux", "knob": "un bouton rotatif",
        "gauge": "un cadran", "tank": "un réservoir", "thermo": "un thermomètre", "big": "un grand afficheur",
        "table": "un tableur", "tree": "un arbre", "seven": "un afficheur 7 segments", "clock": "une horloge", "picture": "un afficheur d'image",
        "files": "un explorateur de fichiers", "web": "un cadre web"}
VUE = "L'IHM « principale »"


def nom_dessine(forme, role):
    """La forme sous laquelle un élément est dessiné, comme l'outil la nomme : celle de la palette de l'éditeur, où un champ
    qu'on ne règle pas est un afficheur, et où un texte se saisit ou s'affiche."""
    if forme == "text":
        return "un champ de texte" if role == "control" else "un afficheur de texte"
    return "un afficheur" if forme == "field" and role == "indicator" else NOMS[forme]


JSON_DU_MODELE = "ihm/principale/vue.ihm.json"


def dessine(root, items, fichiers=None, nom="Compteur", **modele):
    """Un projet dont le VI principal est la boucle de test_face_avant, et dont la vue web est dessinée : ses éléments, les
    fichiers de son dossier, et ce que son modèle dit d'autre (window, page, vars)."""
    return compteur(root, {"format": 2, **modele, "items": items}, fichiers or {}, nom=nom)


def brut(srv, methode, chemin, octets=None, jeton=True):
    """Une requête à l'outil dont le corps ou la réponse n'est pas du JSON : (code, type, octets)."""
    req = urllib.request.Request(srv.url + chemin, data=octets, method=methode)
    if jeton:
        req.add_header("X-Filaire-Token", srv.token)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers.get("Content-Type"), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), e.read()


# --- ce que l'outil lit, ce qu'il génère ------------------------------------------------------------------------------------

def test_une_vue_dessinee(tmp_path):
    """Un modèle qui a des éléments (« items ») et pas de page est une vue dessinée : le projet se vérifie, et l'outil génère
    un programme dont la page est celle qui dessine la vue — web/vue.html et ses modules, ceux de l'éditeur, à l'octet près,
    sous « filaire/ » —, puis les fichiers du dossier, filaire.js et vue.json. vue.json dit que la vue est dessinée, donne
    ses éléments (la variable de chacun par son identifiant, les courbes d'un graphe aussi), les types du projet, la
    feuille de style et le script de l'utilisateur, et la valeur initiale de chaque variable liée. Une variable locale
    qu'un élément montre est liée, avec le rôle qu'il lui donne ; celle qu'un graphe trace en plus l'est en indicateur."""
    d = compteur(tmp_path, MODELE, FICHIERS)
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0, out
    principal = genere(d, "main.cpp")
    assert "dont l'IHM « principale » est l'IHM du programme" in principal.splitlines()[0]
    assert "ihm.width = 500;" in principal and "ihm.height = 380;" in principal and 'ihm.stop = "arreter";' in principal and "kPanel" not in principal
    page = genere(d, "fl_ihm_page.cpp")
    assert "la page qui dessine l'IHM « principale » (ihm/principale)" in page.splitlines()[0]
    servis = fichiers_de(page)
    assert list(servis) == [f[0] for f in PAGE_DESSINEE] + ["logo.png", "perso.css", "perso.js", "filaire.js", "vue.json"]
    for adresse, source, mime in PAGE_DESSINEE:
        assert servis[adresse] == (mime, ressource(source)), adresse
    assert servis["logo.png"] == ("image/png", POINT_PNG) and servis["perso.js"] == ("text/javascript; charset=utf-8", b"window.perso = true;\n")
    assert servis["filaire.js"][1] == ressource("web/js/filaire.js")
    v = vue_json(d)
    assert {k: x for k, x in v.items() if k not in ("variables", "items")} == {
        "format": 1, "project": "Compteur", "vi": "Main", "view": "principale", "title": "Compteur dessiné", "w": 500, "h": 380, "start": "sized", "fit": "scale", "end": "stay",
        "stop": "arreter", "drawn": True, "types": [], "own": ["perso.css", "perso.js"]}
    assert [(x["id"], x["scope"], x["role"], x["type"], x["default"]) for x in v["variables"]] == [
        ("gain", "in", "control", "f64", 2), ("arreter", "in", "control", "bool", False), ("pas", "in", "control", "i32", 1), ("total", "inout", "control", "i32", 100),
        ("produit", "out", "indicator", "f64", 0), ("tours", "out", "indicator", "i32", 0), ("seuil", "local", "control", "i32", 1000000), ("memo", "local", "indicator", "i32", 0)]
    assert [x["id"] for x in v["items"]] == [x["id"] for x in MODELE["items"]]
    elements = {x["id"]: x for x in v["items"]}
    assert elements["courbe"] == {"id": "courbe", "kind": "chart", "var": "memo", "x": 20, "y": 260, "w": 300, "h": 100, "more": ["tours", "produit"]}      # « mémo », par son identifiant
    assert elements["arret"]["var"] == "arreter" and elements["seuil"] == {"id": "seuil", "kind": "field", "var": "seuil", "role": "control", "x": 20, "y": 200}
    assert elements["cadre"] == {"id": "cadre", "kind": "frame", "x": 10, "y": 40, "w": 480, "h": 330, "text": "Mesures"}
    assert elements["bloc"]["html"] == "<p>Bonjour</p>" and elements["logo"] == {"id": "logo", "kind": "image", "x": 440, "y": 5, "src": "logo.png", "alt": "Logo"}
    # Sans feuille de style ni script à lui, sans variable locale montrée : rien de plus n'est lié, rien de plus n'est servi.
    nu = dessine(tmp_path / "nu", [{"id": "g", "kind": "field", "var": "gain", "x": 0, "y": 0}], nom="Nu")
    assert verifie(nu) == (0, [], []) and cli("gen", nu)[0] == 0
    v = vue_json(nu)
    assert v["own"] == [] and v["fit"] == "fixed" and (v["w"], v["h"]) == (640, 480) and "stop" not in v
    assert [x["id"] for x in v["variables"]] == ["gain", "arreter", "pas", "total", "produit", "tours"]
    assert list(fichiers_de(genere(nu, "fl_ihm_page.cpp"))) == [f[0] for f in PAGE_DESSINEE] + ["filaire.js", "vue.json"]


def test_une_vue_vide_une_vue_a_page(tmp_path):
    """Une vue dessinée peut être vide — c'est ainsi qu'elle naît : une fenêtre sans élément, et rien à redire. Un modèle qui
    nomme une page et garde des éléments est une page écrite à la main : c'est elle que le programme sert, ses éléments
    restent dans le modèle pour le jour où l'on reviendra au dessin, et rien n'en est dit ni lié."""
    vide = dessine(tmp_path / "a", [], nom="Vide")
    assert verifie(vide) == (0, [], []) and cli("gen", vide)[0] == 0
    v = vue_json(vide)
    assert v["drawn"] is True and v["items"] == [] and list(fichiers_de(genere(vide, "fl_ihm_page.cpp")))[0] == "index.html"
    main = dessine(tmp_path / "b", [{"id": "libre", "kind": "switch", "x": 0, "y": 0}, {"id": "s", "kind": "field", "var": "seuil", "role": "control", "x": 0, "y": 50}],
                   {"index.html": PAGE}, nom="Main", page="index.html")
    assert verifie(main) == (0, [], []) and cli("gen", main)[0] == 0
    v = vue_json(main)
    assert "drawn" not in v and "items" not in v and "seuil" not in [x["id"] for x in v["variables"]] and "default" not in v["variables"][0]
    servis = fichiers_de(genere(main, "fl_ihm_page.cpp"))
    assert list(servis) == BOITES + ["index.html", "filaire.js", "vue.json"] and servis["index.html"][1] == PAGE.encode("utf-8")


def test_le_modele_tel_que_l_outil_l_ecrit(tmp_path):
    """L'outil relit le modèle qu'on lui donne à enregistrer et l'écrit à sa façon : un élément par ligne, ses clés connues
    d'abord (nom, forme, variable, rôle, place, taille), ses réglages ensuite, tels quels — même ceux que cette version ne
    connaît pas. Un élément sans nom en reçoit un, libre ; une place tient entre ses bornes, une taille aussi, et une
    taille nulle ne se dit pas ; un décor n'a ni variable ni rôle ; un réglage « null » s'en va. Le format est 2 dès que le
    modèle a des éléments, 1 sinon."""
    d = dessine(tmp_path, [])
    items = [
        {"kind": "slider", "var": "gain", "x": 20.4, "y": 50, "w": 200, "min": 0, "max": 10, "inconnu": [1, {"a": None}], "rien": None},
        {"id": "e1", "kind": "field", "var": "produit", "y": 50, "x": 260, "digits": 2},
        {"text": "Arrêter", "role": "control", "var": "arreter", "y": 999999, "x": -5, "kind": "button", "id": "arret"},
        {"id": "barre", "kind": "bar", "var": "tours", "x": 260, "y": 120, "w": 5, "h": 0, "max": 100},
        {"id": "grand", "kind": "list", "var": "tours", "x": "12", "w": 99999, "h": 20000.2},
        {"kind": "frame", "x": 10, "y": 40, "w": 480, "h": 330, "text": "Mesures", "var": "gain", "role": "control"},
        {"kind": "label"},
    ]
    with Server(workspace=str(tmp_path)) as srv:
        code, lue = srv.get("/api/view?project=Compteur")
        assert code == 200 and lue["model"] == {"format": 2, "window": {"w": 640, "h": 480}, "items": []} and lue["files"] == [] and (lue["name"], lue["dir"]) == ("principale", "ihm/principale")
        code, res = srv.post("/api/view/save", {"project": "Compteur", "model": {"window": {"w": 500, "h": 300, "fit": "scale", "inconnu": 1}, "items": items}, "digest": lue["digest"]})
        assert code == 200 and res["ok"] is True, res
        texte = lit(d, "ihm", "principale", "vue.ihm.json")
        assert texte == """{
  "format": 2,
  "window": {"w": 500, "h": 300, "fit": "scale"},
  "items": [
    {"id": "e2", "kind": "slider", "var": "gain", "x": 20, "y": 50, "w": 200, "min": 0, "max": 10, "inconnu": [1, {"a": null}]},
    {"id": "e1", "kind": "field", "var": "produit", "x": 260, "y": 50, "digits": 2},
    {"id": "arret", "kind": "button", "var": "arreter", "role": "control", "x": 0, "y": 100000, "text": "Arrêter"},
    {"id": "barre", "kind": "bar", "var": "tours", "x": 260, "y": 120, "w": 10, "max": 100},
    {"id": "grand", "kind": "list", "var": "tours", "x": 0, "y": 0, "w": 10000, "h": 10000},
    {"id": "e3", "kind": "frame", "x": 10, "y": 40, "w": 480, "h": 330, "text": "Mesures"},
    {"id": "e4", "kind": "label", "x": 0, "y": 0}
  ]
}
"""
        # Relu, il est ce que l'outil a écrit, et son empreinte est celle que l'enregistrement a rendue.
        code, relue = srv.get("/api/view?project=Compteur")
        assert relue["digest"] == res["digest"] and relue["model"] == json.loads(texte)
        # Enregistré tel qu'il a été relu, il ne change pas d'un octet.
        assert srv.post("/api/view/save", {"project": "Compteur", "model": relue["model"], "digest": relue["digest"]})[1]["digest"] == res["digest"]
        assert lit(d, "ihm", "principale", "vue.ihm.json") == texte
        # Sans « items » : une page écrite à la main, au format 1, avec ses variables locales.
        code, res = srv.post("/api/view/save", {"project": "Compteur", "model": {"format": 2, "page": "index.html", "vars": [{"var": "seuil", "role": "control"}, {"var": "mémo"}]}, "digest": ""})
        assert code == 200 and lit(d, "ihm", "principale", "vue.ihm.json") == """{
  "format": 1,
  "window": {"w": 640, "h": 480},
  "page": "index.html",
  "vars": [
    {"var": "seuil", "role": "control"},
    {"var": "mémo"}
  ]
}
"""
        # Une page et des éléments : les deux restent.
        code, res = srv.post("/api/view/save", {"project": "Compteur", "model": {"page": "index.html", "items": [{"id": "a", "kind": "label", "x": 1, "y": 2}]}, "digest": ""})
        assert code == 200 and json.loads(lit(d, "ihm", "principale", "vue.ihm.json")) == {
            "format": 2, "window": {"w": 640, "h": 480}, "page": "index.html", "items": [{"id": "a", "kind": "label", "x": 1, "y": 2}]}


# --- ce que l'onglet « Erreurs » dit d'une vue dessinée ---------------------------------------------------------------------

def test_ce_qu_une_vue_dessinee_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement, et la vue se dessine sans : une ligne qui ne dit pas ce qu'elle est,
    une sorte d'élément inconnue, un nom qui ne convient pas — « filaire… » est réservé à ce que la page pose elle-même —,
    un nom porté deux fois ; un élément lié à aucune variable, dessiné quand même ; une forme qui ne convient pas à sa
    variable, remplacée par la forme d'office ; une image sans fichier ; une courbe de plus qui n'est pas un indicateur ;
    un index.html resté dans le dossier, qui n'est pas servi, et un dossier « filaire », dont le nom est pris."""
    nom = " ne convient pas au nom d'un élément (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »). L'élément est ignoré."
    d = dessine(tmp_path, [
        {"x": 1}, "texte", {"kind": "hologramme", "var": "gain"}, {"id": "é1", "kind": "field", "var": "gain"}, {"id": "filaire-zone", "kind": "label"}, {"id": "Filaire2", "kind": "label"},
        {"id": "a", "kind": "field", "var": "gain"}, {"id": "a", "kind": "field", "var": "pas"}, {"id": "9a", "kind": "label"}, {"id": "x" * 41, "kind": "label"},
        {"id": "libre", "kind": "switch"}, {"id": "forme", "kind": "slider", "var": "tours"}, {"id": "forme2", "kind": "led", "var": "gain"},
        {"id": "img", "kind": "image"}, {"id": "img2", "kind": "image", "src": "absent.png"},
        {"id": "g", "kind": "chart", "var": "produit", "more": ["gain", "seuil", "produit", "tours", "tours", ""]},
        {"id": "s", "kind": "field", "var": "seuil", "role": "control"},
    ], {"index.html": PAGE, "filaire/x.js": "1"})
    code, erreurs, avis = verifie(d)
    assert code == 0 and erreurs == []
    assert avis == [
        JSON_DU_MODELE + " : une ligne de « items » ne dit pas ce qu'elle est (« kind »). Elle est ignorée.",
        JSON_DU_MODELE + " : une ligne de « items » ne dit pas ce qu'elle est (« kind »). Elle est ignorée.",
        JSON_DU_MODELE + " : « hologramme » n'est pas une sorte d'élément que cette version de l'outil connaît. L'élément est ignoré.",
        JSON_DU_MODELE + " : « é1 »" + nom,
        JSON_DU_MODELE + " : « filaire-zone »" + nom,
        JSON_DU_MODELE + " : « Filaire2 »" + nom,
        JSON_DU_MODELE + " : deux éléments portent le nom « a ». Le second est ignoré.",
        JSON_DU_MODELE + " : « 9a »" + nom,
        JSON_DU_MODELE + " : « " + "x" * 41 + " »" + nom,
        "ihm/principale/filaire/x.js : ce nom est celui d'un fichier ou d'une adresse que le programme sert lui-même. Le fichier du dossier est ignoré.",
        "ihm/principale/index.html : la vue est dessinée, et le programme sert à cette adresse la page qui la dessine. Ce fichier-ci n'est pas servi.",
        VUE + " : l'image « img » ne nomme pas son fichier (« src »).",
        VUE + " : l'image « img2 » nomme « absent.png », qui n'est pas dans le dossier de la vue, ihm/principale.",
        VUE + " : l'élément « libre » (un interrupteur) n'est lié à aucune variable : il est dessiné, et ne fait rien.",
        VUE + " : l'élément « forme » (une glissière) ne convient pas à « tours » (entier (I32), un indicateur) : il est dessiné comme un afficheur. Choisissez sa forme dans l'éditeur de la vue.",
        VUE + " : l'élément « forme2 » (un voyant) ne convient pas à « gain » (flottant (DBL), une commande) : il est dessiné comme un champ. Choisissez sa forme dans l'éditeur de la vue.",
        VUE + " : l'élément « g » (un graphe déroulant) trace aussi « gain », qui n'est pas un indicateur : un graphe trace ce que le diagramme écrit. Cette courbe est ignorée.",
        VUE + " : l'élément « g » (un graphe déroulant) trace aussi « seuil », qui n'est pas un indicateur : un graphe trace ce que le diagramme écrit. Cette courbe est ignorée.",
    ]
    # Ce qui reste se génère : les éléments gardés, dans leur ordre ; la courbe de plus qui convient, une fois.
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert [x["id"] for x in v["items"]] == ["a", "libre", "forme", "forme2", "img", "img2", "g", "s"]
    elements = {x["id"]: x for x in v["items"]}
    assert "var" not in elements["libre"] and elements["g"]["more"] == ["tours"] and elements["forme"]["kind"] == "slider"
    servis = fichiers_de(genere(d, "fl_ihm_page.cpp"))
    assert servis["index.html"][1] == ressource("web/vue.html") and "filaire/x.js" not in servis


REFUS = [
    # (ce qui ne va pas, les éléments, ce que le modèle dit d'autre, l'erreur)
    ("un rôle inconnu", [{"id": "a", "kind": "field", "var": "seuil", "role": "bouton"}], {},
     JSON_DU_MODELE + " : le rôle « bouton » de l'élément « a » n'est pas connu (« control », une commande, ou « indicator », un indicateur)."),
    ("une variable que le VI n'a pas", [{"id": "a", "kind": "field", "var": "vitesse"}], {},
     VUE + " : l'élément « a » (un champ) montre « vitesse » : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."),
    ("le rôle d'une entrée", [{"id": "a", "kind": "field", "var": "gain", "role": "indicator"}], {},
     VUE + " : l'élément « a » (un champ) donne à « gain » le rôle d'un indicateur (« indicator »), mais c'est une entrée du VI principal « Main » : la page la règle, c'est une commande."),
    ("le rôle d'une sortie", [{"id": "a", "kind": "field", "var": "produit", "role": "control"}], {},
     VUE + " : l'élément « a » (un champ) donne à « produit » le rôle d'une commande (« control »), mais c'est une sortie du VI principal « Main » : le diagramme l'écrit, c'est un indicateur."),
    ("deux rôles pour une variable locale", [{"id": "a", "kind": "field", "var": "seuil", "role": "control"}, {"id": "b", "kind": "field", "var": "seuil"}], {},
     VUE + " montre « seuil » une fois en commande et une fois en indicateur (l'élément « b ») : une variable locale n'a qu'un rôle."),
    ("un rôle que « vars » contredit", [{"id": "a", "kind": "field", "var": "seuil", "role": "control"}], {"vars": [{"var": "seuil"}]},
     VUE + " montre « seuil » une fois en commande et une fois en indicateur (l'élément « a ») : une variable locale n'a qu'un rôle."),
    ("un bloc de HTML trop lourd", [{"id": "a", "kind": "html", "html": "x" * 65537}], {},
     JSON_DU_MODELE + " : le bloc de HTML « a » dépasse 64 Ko. Mettez son contenu dans un fichier de la vue."),
    ("une courbe de plus que le VI n'a pas", [{"id": "a", "kind": "chart", "var": "produit", "more": ["vitesse"]}], {},
     VUE + " : l'élément « a » (un graphe déroulant) trace aussi « vitesse » : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."),
    ("une commande d'arrêt que rien ne lie", [{"id": "a", "kind": "field", "var": "gain"}], {"window": {"stop": "seuil"}},
     "La commande d'arrêt de l'IHM « principale » (« stop » : « seuil ») n'est pas une commande booléenne du VI principal « Main »."),
    ("trop d'éléments", [{"kind": "label", "x": k} for k in range(2001)], {}, VUE + " a plus de 2000 éléments."),
]


@pytest.mark.parametrize("quoi,items,autre,erreur", REFUS, ids=[r[0] for r in REFUS])
def test_une_vue_dessinee_qui_ne_va_pas(tmp_path, quoi, items, autre, erreur):
    """Ce qui empêche de dessiner la vue est une erreur du projet, qui nomme l'élément et dit quoi y changer ; la compilation
    est refusée, pour la même raison."""
    d = dessine(tmp_path, items, **autre)
    code, erreurs, _ = verifie(d)
    assert code == 1 and erreurs == [erreur], erreurs
    code, out = cli("build", d)
    assert code == 1 and erreur in out, out[-2000:]


def test_ce_qu_un_element_ne_montre_pas(tmp_path):
    """Un élément ne montre pas une variable dont le type n'a pas d'élément sur une IHM (une file d'attente), et un graphe ne
    la trace pas. Une variable globale du projet, elle, se montre et se trace depuis que les globales vont sur une IHM
    (tests/test_globales_ihm.py), nommée par son nom ou par son identifiant."""
    noeuds, fils, variables, _ = boucle()
    variables += [var("file", "file", "queue<f64>", "local")]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables)}, nom="Liens")
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "variables": [{"id": "g1", "name": "limite", "type": "f64", "default": 1}]}, f)
    elements = [{"id": "a", "kind": "field", "var": "limite"}, {"id": "b", "kind": "field", "var": "g1"}, {"id": "c", "kind": "field", "var": "file"},
                {"id": "d", "kind": "chart", "var": "produit", "more": ["limite", "file"]}]
    vue(d, {"format": 2, "items": elements}, {})
    code, erreurs, avis = verifie(d)
    assert code == 1 and erreurs == [
        VUE + " : l'élément « c » (un champ) montre « file » (file d'attente de flottants (DBL)) : ce type ne se montre pas sur une IHM.",
    ], erreurs
    assert avis == [VUE + " : l'élément « d » (un graphe déroulant) trace aussi « file », qui n'est pas un indicateur : un graphe trace ce que le diagramme écrit. Cette courbe est ignorée."]
    # Sans la file : la globale est liée, une fois, en indicateur ; le graphe la trace avec sa variable.
    vue(d, {"format": 2, "items": [e for e in elements if e["id"] != "c"]}, {})
    code, erreurs, avis = verifie(d)
    assert (code, erreurs) == (0, []) and avis == [VUE + " : l'élément « d » (un graphe déroulant) trace aussi « file », qui n'est pas un indicateur : un graphe trace ce que le "
                                                   "diagramme écrit. Cette courbe est ignorée."], (code, erreurs, avis)
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert [(x["id"], x["scope"], x["role"]) for x in v["variables"] if x["scope"] == "global"] == [("g1", "global", "indicator")]
    assert {e["id"]: (e.get("var"), e.get("more")) for e in v["items"]} == {"a": ("g1", None), "b": ("g1", None), "d": ("produit", ["g1"])}


def test_renommer_une_variable_liee(tmp_path):
    """Un élément posé dans l'éditeur nomme sa variable par son identifiant : la renommer sur le diagramme ne casse rien, et la
    vue la donne à sa page sous son nouveau nom. Un modèle écrit à la main peut la nommer par son nom : renommée, elle
    manque, et l'erreur nomme l'élément."""
    def renomme(root, items):
        noeuds, fils, variables, _ = boucle()
        variables = [var("memo", "mémoire", "i32", "local", 0) if v["id"] == "memo" else v for v in variables]
        return vue(projet(root, {"Main": (noeuds, fils, variables)}, nom="Compteur"), {"format": 2, "items": items}, {})

    par_identifiant = [{"id": "m", "kind": "field", "var": "memo", "x": 20, "y": 20}]
    par_nom = [{"id": "m", "kind": "field", "var": "mémo", "x": 20, "y": 20}]
    assert verifie(dessine(tmp_path / "avant", par_nom + [{"id": "n", "kind": "bar", "var": "memo", "x": 20, "y": 80}])) == (0, [], [])      # l'un et l'autre la trouvent
    d = renomme(tmp_path / "identifiant", par_identifiant)
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    v = vue_json(d)
    assert [(x["id"], x["name"], x["role"]) for x in v["variables"] if x["scope"] == "local"] == [("memo", "mémoire", "indicator")]
    assert v["items"] == par_identifiant
    code, erreurs, _ = verifie(renomme(tmp_path / "nom", par_nom))
    assert code == 1 and erreurs == [
        VUE + " : l'élément « m » (un champ) montre « mémo » : le VI principal « Main » n'a pas de variable « mémo » (ni de ce nom, ni de cet identifiant)."], erreurs


# --- les formes -------------------------------------------------------------------------------------------------------------

# Les types d'un projet où un cluster se trace : un signal, des abscisses et des ordonnées, un point.
TRACES = TYPES + [
    {"id": "t4", "kind": "cluster", "name": "Signal", "fields": [{"id": "f1", "name": "Y", "type": "f64[]"}, {"id": "f2", "name": "dt", "type": "f64"}]},
    {"id": "t5", "kind": "cluster", "name": "Courbe", "fields": [{"id": "f1", "name": "X", "type": "f64[]"}, {"id": "f2", "name": "Y", "type": "i32[]"}]},
]
A_FORMES = ["bool", "u8", "i32", "i64", "f32", "f64", "string", "c64", "mat", "f64[]", "i32[][]", "bool[]", "string[]", "c64[]", "c64[][]", "dict<string,f64>", "Couleur", "Point",
            "Relevé", "Point[]", "Couleur[]", "Signal", "Signal[]", "Courbe", "Courbe[]", "image", "sound"]


def formes_de_l_editeur():
    """Ce que l'éditeur offre pour chaque type et chaque rôle (web/js/elements.js, stylesFor), demandé à Node."""
    script = """
import { stylesFor } from './web/js/elements.js';
import { setNamedTypes } from './web/js/types.js';
const { types, list } = JSON.parse(process.argv[1]);
setNamedTypes(() => types);
const fields = (name) => (types.find((t) => t.kind === 'cluster' && t.name === name) || {}).fields || [];
const out = {};
for (const type of list) out[type] = { control: stylesFor(type, true, fields).map(([id]) => id), indicator: stylesFor(type, false, fields).map(([id]) => id) };
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps({"types": TRACES, "list": A_FORMES})], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_les_formes_qui_conviennent(tmp_path):
    """Pour chaque type et chaque rôle, les formes que le cœur admet sont celles que l'éditeur offre, la forme d'office en
    premier : un élément d'une autre forme est signalé, et dessiné sous la forme d'office. (Le cœur et l'éditeur ont chacun
    leur table — src/view.cpp, viewForms ; web/js/elements.js, stylesFor — et cet essai les tient ensemble.)"""
    if not shutil.which("node"):
        pytest.skip("node n'est pas installé")
    editeur = formes_de_l_editeur()
    assert editeur["f64"] == {"control": ["field", "slider", "knob"], "indicator": ["field", "bar", "gauge", "tank", "thermo", "big", "seven", "clock", "chart"]}
    assert editeur["bool"] == {"control": ["button", "switch", "check", "rocker", "toggle", "lit"], "indicator": ["led", "check"]} and editeur["Signal"]["indicator"] == ["group", "graph"]
    assert editeur["string"] == {"control": ["text", "tree", "files"], "indicator": ["text", "tree", "web"]} and editeur["Point[]"] == {"control": ["text", "table"], "indicator": ["list", "text", "table", "xy"]}
    variables, items = [], []
    for k, typ in enumerate(A_FORMES):
        defaut = [] if typ == "mat" else None
        variables += [var(f"c{k}", f"commande {k}", typ, "in", defaut), var(f"i{k}", f"indicateur {k}", typ, "out", defaut)]
        for forme in FORMES:
            items += [{"id": f"c{k}-{forme}", "kind": forme, "var": f"c{k}"}, {"id": f"i{k}-{forme}", "kind": forme, "var": f"i{k}"}]
    d = vue(projet(tmp_path, {"Main": ([], [], variables)}, types=TRACES), {"format": 2, "items": items}, {})
    code, erreurs, avis = verifie(d)
    assert code == 0 and erreurs == [], erreurs
    refuses = {}                                                    # l'élément -> la forme d'office qui le remplace
    for a in avis:
        if " ne convient pas à « " in a:
            nom = a.split("l'élément « ")[1].split(" »")[0]
            refuses[nom] = a.split(" : il est dessiné comme ")[1].split(". Choisissez")[0]
    for k, typ in enumerate(A_FORMES):
        for lettre, role in (("c", "control"), ("i", "indicator")):
            admises = [f for f in FORMES if f"{lettre}{k}-{f}" not in refuses]
            assert sorted(admises) == sorted(editeur[typ][role]), (typ, role, admises, editeur[typ][role])
            office = {refuses[f"{lettre}{k}-{f}"] for f in FORMES if f"{lettre}{k}-{f}" in refuses}
            assert office == {nom_dessine(editeur[typ][role][0], role)}, (typ, role, office)


# --- le programme -----------------------------------------------------------------------------------------------------------

def test_le_programme_sert_la_page_qui_dessine(tmp_path, lance):
    """Le programme compilé sert à sa fenêtre la page qui dessine la vue : à « / », web/vue.html ; sous « filaire/ », sa
    feuille de style et ses modules ; à leur chemin, les fichiers du dossier — l'image, la feuille de style et le script de
    l'utilisateur ; filaire.js et vue.json. Un index.html resté dans le dossier n'est pas servi, le modèle non plus. Puis
    il vit comme tout programme à IHM : il attend sa page, ses valeurs se lisent, une commande se règle — la variable
    locale qu'un élément montre en commande aussi —, et la fenêtre fermée met la commande d'arrêt à vrai."""
    d = compteur(tmp_path, MODELE, {**FICHIERS, "index.html": PAGE})
    construit(d)
    i = lance(programme(d), "--gain=3", env=VITE, bonjour=False)
    assert i.brut("GET", "/") == (200, "text/html; charset=utf-8", ressource("web/vue.html"))
    for adresse, source, mime in PAGE_DESSINEE:
        assert i.brut("GET", "/" + adresse) == (200, mime, ressource(source)), adresse
    assert i.brut("GET", "/logo.png") == (200, "image/png", POINT_PNG)
    assert i.brut("GET", "/perso.css") == (200, "text/css; charset=utf-8", FICHIERS["perso.css"].encode("utf-8"))
    assert i.brut("GET", "/perso.js") == (200, "text/javascript; charset=utf-8", FICHIERS["perso.js"].encode("utf-8"))
    assert i.brut("GET", "/filaire.js")[2] == ressource("web/js/filaire.js")
    code, mime, corps = i.brut("GET", "/vue.json")
    assert (code, mime) == (200, "application/json; charset=utf-8") and json.loads(corps) == vue_json(d)
    for absent in ("/vue.ihm.json", "/panel.json", "/js/vue.js", "/style.css", "/filaire/", "/filaire/js/designer.js", "/filaire/js/../../vue.ihm.json"):
        assert i.brut("GET", absent)[0] == 404, absent
    assert i.bonjour("p1", traced={"memo": 300}) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    assert i.valeurs["gain"] == 3 and i.valeurs["seuil"] == 1000000 and i.dernier["done"] is False
    assert i.dernier["trails"]["memo"]["p"] or i.etat(0)["trails"]["memo"]["p"]                 # la courbe : chaque écriture de « mémo »
    assert i.regle("gain", 0.5)[1]["ok"] is True and i.regle("seuil", 2000000)[1]["ok"] is True and i.etat(0)["values"]["seuil"] == 2000000
    assert i.regle("memo", 1)[1]["ok"] is False and i.regle("produit", 1)[1]["ok"] is False
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and len(i.sorties) == 3 and i.sorties[1].startswith("tours = "), i.sorties


def test_la_feuille_de_la_vue_suit_les_deux_themes():
    """La feuille de la vue (web/vue.css) habille l'onglet de l'éditeur, qui suit son thème, et la fenêtre du programme, qui
    a celui de sa vue : elle n'écrit aucune couleur et ne regarde pas le réglage du système ; chaque variable qu'elle prend
    a sa valeur dans les deux palettes de web/style.css, et celles que l'éditeur propose d'ajuster aussi. La page du
    programme ne pose d'elle-même aucun thème — sa balise n'en porte pas, et son script d'en-tête ne lit que celui que la
    vue demande (test_le_theme_de_la_fenetre) —, et ses modules n'importent que des modules que le programme sert : aucun
    ne tire avec lui le thème de l'éditeur."""
    def lue(nom):
        with open(os.path.join(ROOT, "web", nom), encoding="utf-8") as f:
            return re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)

    def palette(css, selecteur):
        debut = css.index("\n" + selecteur + " {")
        return set(re.findall(r"(--[\w-]+):", css[debut:css.index("\n}", debut)]))

    css, editeur = lue("vue.css"), lue("style.css")
    regles = re.findall(r"\{([^{}]*)\}", css)
    assert len(regles) > 50
    assert [m.group(0) for r in regles for m in re.finditer(r"#[0-9a-fA-F]{3,8}\b|(?:rgba?|hsla?)\([^)]*\)", r) if "var(--" not in m.group(0)] == []
    assert "prefers-color-scheme" not in css
    clair, sombre = palette(editeur, ":root"), palette(editeur, ':root[data-theme="dark"]')
    prises = set(re.findall(r"var\((--[\w-]+)", css))
    assert len(prises) > 10 and prises - clair == {"--tc"}      # la couleur d'un type : c'est sa classe (.t-…) qui la pose
    assert prises - sombre == {"--tc", "--mono", "--font"}      # une police n'a pas de thème
    page = lue("vue.html")
    assert "filaire/style.css" in page and "filaire/vue.css" in page and "theme.js" not in page and "localStorage" not in page
    assert re.findall(r"<html[^>]*>", page) == ['<html lang="fr" translate="no">'] and "getAttribute('data-theme-pref')" in page
    modules = {os.path.basename(source) for _, source, _ in PAGE_DESSINEE if source.endswith(".js")}
    for module in sorted(modules):
        importes = set(re.findall(r"from '\./([\w-]+\.js)'", lue("js/" + module)))
        assert importes <= modules, f"{module} importe {sorted(importes - modules)}, que le programme ne sert pas"
    # Les variables que le sous-onglet « Style » propose pour ajuster un thème (THEME, designer.js) existent : chacune a sa
    # valeur dans la palette claire, et, si c'est une couleur, dans la sombre.
    with open(os.path.join(ROOT, "web", "js", "designer.js"), encoding="utf-8") as f:
        source = f.read()
    liste = source[source.index("const THEME = ["):source.index("].map(([name, what])")]
    proposees = re.findall(r"\['(--[\w-]+)', '", liste)
    assert len(proposees) == 15 and len(set(proposees)) == 15 and set(proposees) <= clair
    assert set(proposees) - sombre == {"--font", "--mono"}


def test_le_theme_de_la_fenetre(tmp_path):
    """« theme », dans la fenêtre du modèle : « dark », la fenêtre du programme est sombre ; « system », elle suit le
    réglage de la machine où il tourne ; rien, ou autre chose, elle est claire — et rien de ce que le programme sert ne
    change alors d'un octet. Le thème est dit à la page deux fois : sur sa première balise (data-theme-pref), que son
    script d'en-tête lit avant le premier dessin, et dans vue.json, que filaire.js suit ensuite. Une page écrite à la main
    reste telle qu'elle est écrite : seul vue.json le lui dit. L'outil garde le thème du modèle qu'il lit et qu'il
    enregistre, et rien d'autre que ces deux mots."""
    balise = b'<html lang="fr" translate="no">'
    page = ressource("web/vue.html")
    assert page.count(balise) == 1 and page.count(b"<html") == 1
    elements = [{"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 20}]
    page_de = lambda d: fichiers_de(genere(d, "fl_ihm_page.cpp"))["index.html"][1]  # noqa: E731
    # Claire : rien n'est dit, et la page est celle de l'outil.
    for k, theme in enumerate((None, "light", "", "bleu", 3)):
        fenetre = {"w": 400, "h": 300, **({} if theme is None else {"theme": theme})}
        d = dessine(tmp_path / f"clair{k}", elements, window=fenetre)
        assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
        assert page_de(d) == page and "theme" not in vue_json(d), theme
    # Sombre, ou comme le système : la balise le dit, et vue.json.
    for theme in ("dark", "system"):
        d = dessine(tmp_path / theme, elements, window={"w": 400, "h": 300, "theme": theme})
        assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
        assert page_de(d) == page.replace(balise, balise[:-1] + f' data-theme-pref="{theme}">'.encode()) != page
        assert vue_json(d)["theme"] == theme
        # Le reste de ce que le programme sert est ce que l'outil a : la feuille de style, les modules, filaire.js.
        servis = fichiers_de(genere(d, "fl_ihm_page.cpp"))
        for adresse, source, mime in PAGE_DESSINEE[1:]:
            assert servis[adresse] == (mime, ressource(source)), adresse
        assert servis["filaire.js"][1] == ressource("web/js/filaire.js")
    # Une page écrite à la main : elle est servie telle quelle, et vue.json lui dit le thème.
    d = compteur(tmp_path / "main", {"format": 1, "page": "index.html", "window": {"w": 400, "h": 300, "theme": "dark"}}, {"index.html": PAGE})
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert fichiers_de(genere(d, "fl_ihm_page.cpp"))["index.html"][1] == PAGE.encode() and vue_json(d)["theme"] == "dark"
    # L'outil, pour l'éditeur : le thème du modèle lu, celui du modèle enregistré.
    ws = tmp_path / "ws"
    d = dessine(ws, elements, window={"w": 400, "h": 300, "theme": "system"})
    with Server(workspace=str(ws)) as srv:
        lue = srv.get("/api/view?project=Compteur")[1]
        assert lue["model"]["window"] == {"w": 400, "h": 300, "theme": "system"}
        empreinte = lue["digest"]
        for theme, garde in (("dark", "dark"), ("bleu", None), ("light", None), ("system", "system")):
            modele = {**lue["model"], "window": {"w": 400, "h": 300, "theme": theme}}
            code, res = srv.post("/api/view/save", {"project": "Compteur", "model": modele, "digest": empreinte})
            assert code == 200, res
            empreinte = res["digest"]
            ecrit = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))["window"]
            assert ecrit == {"w": 400, "h": 300, **({"theme": garde} if garde else {})}, theme
            assert srv.get("/api/view?project=Compteur")[1]["model"]["window"] == ecrit


def test_le_code_genere_est_sans_remarque(tmp_path):
    """Ce que l'outil génère pour une vue dessinée — le point d'entrée, la variante du VI principal, la page et ses modules —
    se compile sans un avertissement, avec g++ et clang++, et résiste aux macros de <windows.h> : pour la vue d'essai et
    pour l'exemple."""
    d = compteur(tmp_path, MODELE, FICHIERS)
    assert cli("gen", d)[0] == 0
    strict(d, only=("main.cpp", "face_Main.cpp", "fl_ihm_page.cpp"))
    exemple = str(tmp_path / "DemoVueDessinee")
    shutil.copytree(EXEMPLE, exemple)
    assert cli("gen", exemple)[0] == 0
    strict(exemple, only=("main.cpp", "face_Main.cpp", "fl_ihm_page.cpp"))


# --- l'outil, pour l'éditeur de la vue ---------------------------------------------------------------------------------------

def test_l_outil_lit_et_enregistre_la_vue(tmp_path):
    """/api/view rend la vue du projet : son nom, son dossier, son modèle tel que l'outil le comprend, ses fichiers et
    l'empreinte du modèle sur le disque. /api/view/save l'enregistre, et refuse si le fichier a changé depuis — sauf sans
    empreinte, pour l'écraser ; un modèle qui n'est pas un objet, ou d'un format plus récent, n'est pas écrit. Un projet
    sans vue web n'a rien à lire ni à enregistrer, et rien n'est créé pour lui."""
    ws = tmp_path / "ws"
    d = compteur(ws, MODELE, FICHIERS)
    projet(ws, {"Main": boucle()}, nom="Sans")
    chemin = os.path.join(d, "ihm", "principale", "vue.ihm.json")
    with Server(workspace=str(ws)) as srv:
        code, lue = srv.get("/api/view?project=Compteur")
        assert code == 200 and sorted(lue) == ["digest", "dir", "files", "kit", "model", "name"] and lue["kit"] is False
        assert lue["files"] == [{"path": f, "size": len(FICHIERS[f])} for f in ("logo.png", "perso.css", "perso.js")]
        assert lue["model"]["window"] == MODELE["window"] and [x["id"] for x in lue["model"]["items"]] == [x["id"] for x in MODELE["items"]]
        assert lue["model"]["items"][6]["var"] == "mémo"                           # tel qu'il est écrit : l'outil ne remplace pas un nom par un identifiant
        # Enregistrer : l'empreinte rendue est celle du fichier écrit.
        modele = json.loads(json.dumps(lue["model"]))
        modele["items"][0]["text"] = "Compteur 2"
        code, res = srv.post("/api/view/save", {"project": "Compteur", "model": modele, "digest": lue["digest"]})
        assert code == 200 and json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))["items"][0]["text"] == "Compteur 2"
        assert srv.get("/api/view?project=Compteur")[1]["digest"] == res["digest"] != lue["digest"]
        # Le fichier a changé depuis : refusé, et rien n'est écrit ; sans empreinte, écrasé.
        with open(chemin, "a", encoding="utf-8") as f:
            f.write("\n")
        ailleurs = lit(d, "ihm", "principale", "vue.ihm.json")
        code, refus = srv.post("/api/view/save", {"project": "Compteur", "model": modele, "digest": res["digest"]})
        assert code == 409 and refus["error"] == "Le modèle de la vue, ihm/principale/vue.ihm.json, a changé sur le disque depuis son ouverture : un autre programme l'a modifié."
        assert lit(d, "ihm", "principale", "vue.ihm.json") == ailleurs
        assert srv.post("/api/view/save", {"project": "Compteur", "model": modele, "digest": ""})[0] == 200 and lit(d, "ihm", "principale", "vue.ihm.json") != ailleurs
        # Le fichier a disparu.
        os.remove(chemin)
        code, refus = srv.post("/api/view/save", {"project": "Compteur", "model": modele, "digest": res["digest"]})
        assert code == 409 and refus["error"] == "Le modèle de la vue n'est plus sur le disque : ihm/principale/vue.ihm.json." and not os.path.exists(chemin)
        assert srv.post("/api/view/save", {"project": "Compteur", "model": modele, "digest": ""})[0] == 200 and os.path.exists(chemin)
        # Ce qui ne s'écrit pas.
        ecrit = lit(d, "ihm", "principale", "vue.ihm.json")
        for mauvais in ([1, 2], "texte", None, {"format": 18, "items": []}):   # 17 : un réglage qui suit une valeur
            code, refus = srv.post("/api/view/save", {"project": "Compteur", "model": mauvais, "digest": ""})
            assert code == 400 and refus["error"] == "Le modèle de la vue ne se lit pas.", mauvais
        assert lit(d, "ihm", "principale", "vue.ihm.json") == ecrit
        # Un projet sans vue web, un projet absent.
        sans = "Le projet « Sans » n'a pas d'IHM à lui : choisissez « IHM du projet » dans « IHM du programme », au menu du projet."
        assert srv.get("/api/view?project=Sans") == (404, {"error": sans})
        assert srv.post("/api/view/save", {"project": "Sans", "model": modele, "digest": ""}) == (400, {"error": sans})
        assert srv.post("/api/view/page", {"project": "Sans"}) == (400, {"error": sans}) and not os.path.exists(os.path.join(str(ws), "Sans", "ihm"))
        assert srv.get("/api/view?project=Absent")[0] == 404 and srv.get("/api/view?project=../Compteur")[0] == 404
        assert srv.request("GET", "/api/view?project=Compteur", token=False)[0] == 403


def test_le_modele_et_son_empreinte_vont_ensemble(tmp_path):
    """Un autre programme enregistre la vue pendant que l'éditeur la relit : la réponse porte l'ancien modèle avec son
    empreinte, ou le nouveau avec la sienne. Jamais l'ancien avec l'empreinte du nouveau : l'éditeur le croirait à jour,
    garderait l'ancien, et l'écrirait par-dessus le nouveau à l'enregistrement suivant."""
    ws = tmp_path / "ws"
    d = compteur(ws, MODELE, FICHIERS)
    chemin = os.path.join(d, "ihm", "principale", "vue.ihm.json")
    versions = [{**MODELE, "window": {**MODELE["window"], "title": titre}} for titre in ("Avant", "Après")]
    with Server(workspace=str(ws)) as srv:
        def lue():
            res = srv.get("/api/view?project=Compteur")[1]
            return res["model"]["window"]["title"], res["digest"]
        attendu = []
        for version in versions:
            pose(chemin, version)
            attendu.append(lue())
        assert [titre for titre, _ in attendu] == ["Avant", "Après"] and attendu[0][1] != attendu[1][1]
        fini = threading.Event()
        def ailleurs():
            while not fini.is_set():
                for version in versions:
                    pose(chemin, version)
        autre = threading.Thread(target=ailleurs)
        autre.start()
        try:
            vus = [lue() for _ in range(150)]
        finally:
            fini.set()
            autre.join()
    assert set(vus) == set(attendu), set(vus) - set(attendu)


def test_la_page_de_depart_a_la_demande(tmp_path):
    """/api/view/page pose dans le dossier de la vue la page de départ d'une vue écrite à la main, index.html — celle de
    l'outil, pour qui choisit d'écrire sa page —, et dit s'il l'a créée : une page déjà là n'est pas touchée. Le modèle,
    lui, ne change pas : c'est l'éditeur qui y nomme la page."""
    d = dessine(tmp_path, [{"id": "g", "kind": "field", "var": "gain", "x": 0, "y": 0}])
    avant = lit(d, "ihm", "principale", "vue.ihm.json")
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.post("/api/view/page", {"project": "Compteur"}) == (200, {"ok": True, "created": True})
        assert lit(d, "ihm", "principale", "index.html").encode("utf-8") == ressource("resources/vue/index.html")
        with open(os.path.join(d, "ihm", "principale", "index.html"), "w", encoding="utf-8") as f:
            f.write(PAGE)
        assert srv.post("/api/view/page", {"project": "Compteur"}) == (200, {"ok": True, "created": False})
        assert lit(d, "ihm", "principale", "index.html") == PAGE and lit(d, "ihm", "principale", "vue.ihm.json") == avant
        # La vue reste dessinée tant que son modèle ne nomme pas la page ; nommée, c'est elle que le programme sert.
        assert verifie(d)[2] == ["ihm/principale/index.html : la vue est dessinée, et le programme sert à cette adresse la page qui la dessine. Ce fichier-ci n'est pas servi."]
        modele = srv.get("/api/view?project=Compteur")[1]["model"]
        assert srv.post("/api/view/save", {"project": "Compteur", "model": {**modele, "page": "index.html"}, "digest": ""})[0] == 200
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert list(fichiers_de(genere(d, "fl_ihm_page.cpp"))) == BOITES + ["index.html", "filaire.js", "vue.json"]


def test_les_images_de_la_vue(tmp_path):
    """/api/view/file range une image dans le dossier de la vue (POST, ses octets tels quels) et la rend à l'éditeur (GET),
    sous son type. Rien n'est écrasé : la même image, déjà là, garde son nom ; une autre sous ce nom en prend un libre. Ce
    n'est le chemin que d'une image, au nom que la page peut demander : pas un script, pas une page, pas le modèle, rien
    hors du dossier ni sous « filaire/ », rien de vide. Sans le jeton de l'éditeur, rien ne se lit ni ne s'écrit."""
    d = dessine(tmp_path, [])
    dossier = os.path.join(d, "ihm", "principale")
    with open(os.path.join(dossier, "perso.js"), "w", encoding="utf-8") as f:
        f.write("// rien\n")
    autre = POINT_PNG + b"\x00"
    with Server(workspace=str(tmp_path)) as srv:
        envoie = lambda nom, octets, **k: brut(srv, "POST", "/api/view/file?project=Compteur&name=" + nom, octets, **k)
        recoit = lambda nom, **k: brut(srv, "GET", "/api/view/file?project=Compteur&name=" + nom, **k)
        code, _, corps = envoie("logo.png", POINT_PNG)
        assert code == 200 and json.loads(corps) == {"ok": True, "name": "logo.png"}
        assert json.loads(envoie("logo.png", POINT_PNG)[2])["name"] == "logo.png"              # la même : rien de plus
        assert json.loads(envoie("logo.png", autre)[2])["name"] == "logo-2.png"                # une autre : un nom libre
        assert json.loads(envoie("logo.png", autre)[2])["name"] == "logo-2.png"
        assert json.loads(envoie("images/fond.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>")[2])["name"] == "images/fond.svg"
        assert sorted(os.listdir(dossier)) == ["images", "logo-2.png", "logo.png", "perso.js", "vue.ihm.json"] and os.listdir(os.path.join(dossier, "images")) == ["fond.svg"]
        with open(os.path.join(dossier, "logo.png"), "rb") as f:
            assert f.read() == POINT_PNG
        assert recoit("logo.png") == (200, "image/png", POINT_PNG) and recoit("logo-2.png")[2] == autre
        assert recoit("images/fond.svg")[:2] == (200, "image/svg+xml")
        assert [f["path"] for f in srv.get("/api/view?project=Compteur")[1]["files"]] == ["images/fond.svg", "logo-2.png", "logo.png", "perso.js"]
        # Ce qui se refuse, à l'écriture comme à la lecture.
        refus = "ne convient pas : une image (png, jpg, gif, svg, webp, bmp, ico), au nom fait de lettres sans accent, de chiffres, de « - », « _ » et « . »."
        for nom in ("perso.js", "page.html", "vue.ihm.json", "..%2Fx.png", "images%2F..%2F..%2Fx.png", "filaire%2Fx.png", "%C3%A9t%C3%A9.png", "mon%20logo.png", ".png", "", ".cache%2Fx.png",
                    "C:%5Cx.png", "%2Ftmp%2Fx.png"):
            code, _, corps = envoie(nom, POINT_PNG)
            assert code == 400 and json.loads(corps)["error"].endswith(refus), nom
            assert recoit(nom)[0] == 404, nom
        assert json.loads(envoie("vide.png", b"")[2])["error"] == "« vide.png » est vide." and recoit("absente.png")[0] == 404
        assert json.loads(recoit("perso.js")[2])["error"] == "La vue n'a pas d'image « perso.js »."
        assert not os.path.exists(os.path.join(d, "x.png")) and not os.path.exists(os.path.join(dossier, "filaire"))
        assert envoie("sans.png", POINT_PNG, jeton=False)[0] == 403 and recoit("logo.png", jeton=False)[0] == 403 and not os.path.exists(os.path.join(dossier, "sans.png"))
        assert brut(srv, "POST", "/api/view/file?project=Absent&name=logo.png", POINT_PNG)[0] == 400


def test_les_textes_de_la_vue(tmp_path):
    """/api/view/text rend à l'éditeur un texte du dossier de la vue — sa feuille de style, son script, sa page — avec son
    empreinte, et l'enregistre. Un fichier qui n'existe pas encore se lit vide, et l'enregistrer le crée. Comme un fichier
    de code, il garde ses fins de ligne et sa marque d'ordre ; un fichier changé, supprimé ou apparu sur le disque depuis
    sa lecture n'est pas écrasé, sauf à le demander (« force »). Ce n'est le chemin que d'un texte de la vue : pas une
    image, pas le modèle, rien hors du dossier ni sous « filaire/ ». Sans le jeton de l'éditeur, rien ne se lit ni ne
    s'écrit."""
    d = dessine(tmp_path, [], fichiers={"logo.png": POINT_PNG})
    projet(tmp_path, {"Main": boucle()}, nom="Sans")
    dossier = os.path.join(d, "ihm", "principale")
    chemin = lambda nom: os.path.join(dossier, *nom.split("/"))  # noqa: E731

    def octets(nom):
        with open(chemin(nom), "rb") as f:
            return f.read()

    with Server(workspace=str(tmp_path)) as srv:
        lit_ = lambda nom, **k: srv.request("GET", "/api/view/text?project=Compteur&name=" + nom, **k)  # noqa: E731
        ecrit = lambda nom, texte, empreinte, **k: srv.post("/api/view/text", {"project": "Compteur", "name": nom, "text": texte, "digest": empreinte, **k})  # noqa: E731
        # Pas encore écrit : vide, sans empreinte ; rien n'est créé en le lisant.
        assert lit_("perso.css") == (200, {"ok": True, "text": "", "digest": "", "present": False}) and not os.path.exists(chemin("perso.css"))
        code, res = ecrit("perso.css", "#titre { color: #c00000; }\n", "")
        assert code == 200 and octets("perso.css") == b"#titre { color: #c00000; }\n"
        code, lu = lit_("perso.css")
        assert (code, lu) == (200, {"ok": True, "text": "#titre { color: #c00000; }\n", "digest": res["digest"], "present": True})
        assert [f["path"] for f in srv.get("/api/view?project=Compteur")[1]["files"]] == ["logo.png", "perso.css"]
        # Enregistré à nouveau, avec l'empreinte reçue : la suivante.
        code, suite = ecrit("perso.css", "#titre { color: #0000c0; }\n", res["digest"])
        assert code == 200 and suite["digest"] != res["digest"] and octets("perso.css") == b"#titre { color: #0000c0; }\n"
        # Changé sur le disque depuis : refusé, puis écrasé à la demande.
        code, refus = ecrit("perso.css", "a {}\n", res["digest"])
        assert (code, refus["error"]) == (409, "ihm/principale/perso.css a changé sur le disque depuis son ouverture : un autre programme l'a modifié.")
        assert octets("perso.css") == b"#titre { color: #0000c0; }\n"
        assert ecrit("perso.css", "a {}\n", res["digest"], force=True)[0] == 200 and octets("perso.css") == b"a {}\n"
        # Supprimé depuis ; apparu depuis.
        os.remove(chemin("perso.css"))
        code, refus = ecrit("perso.css", "b {}\n", suite["digest"])
        assert (code, refus["error"]) == (409, "ihm/principale/perso.css n'est plus sur le disque : un autre programme l'a supprimé ou renommé.") and not os.path.exists(chemin("perso.css"))
        with open(chemin("perso.js"), "w", encoding="utf-8") as f:
            f.write("// écrit ailleurs\n")
        code, refus = ecrit("perso.js", "window.perso = 1;\n", "")
        assert (code, refus["error"]) == (409, "ihm/principale/perso.js a été créé sur le disque depuis son ouverture : un autre programme l'a écrit.")
        assert octets("perso.js") == "// écrit ailleurs\n".encode()
        # Ses fins de ligne et sa marque d'ordre sont gardées ; l'éditeur ne voit que des « \n ».
        with open(chemin("index.html"), "wb") as f:
            f.write(b"\xef\xbb\xbf<p>\r\n\xc3\xa9t\xc3\xa9\r\n</p>\r\n")
        code, page = lit_("index.html")
        assert code == 200 and page["text"] == "<p>\nété\n</p>\n"
        assert ecrit("index.html", "<p>\nhiver\n</p>\n", page["digest"])[0] == 200 and octets("index.html") == b"\xef\xbb\xbf<p>\r\nhiver\r\n</p>\r\n"
        # Dans un sous-dossier, créé au besoin.
        assert ecrit("donnees/table.json", "[1, 2]\n", "")[0] == 200 and octets("donnees/table.json") == b"[1, 2]\n"
        # Ce qui ne se lit ni ne s'écrit : pas un texte de la vue.
        for nom in ("logo.png", "vue.ihm.json", "..%2Fx.css", "donnees%2F..%2F..%2Fx.js", "filaire%2Fstyle.css", "filaire.js", "vue.json", "%C3%A9t%C3%A9.css", "mon%20style.css", ".css", "",
                    ".cache%2Fx.css", "C:%5Cx.css", "%2Ftmp%2Fx.css", "perso.exe", "perso"):
            code, refus = lit_(nom)
            assert code == 400 and "n'est pas un texte de la vue que l'éditeur ouvre" in refus["error"], nom
            code, refus = ecrit(urllib.parse.unquote(nom), "x", "", force=True)
            assert code == 400 and refus["error"].endswith("n'est pas un texte de la vue que l'éditeur enregistre : une feuille de style, un script, une page."), nom
        assert not os.path.exists(os.path.join(d, "x.css")) and not os.path.exists(os.path.join(dossier, "filaire")) and octets("logo.png") == POINT_PNG
        # Un fichier qui n'est pas un texte en UTF-8 ne s'ouvre pas : l'éditeur abîmerait ses accents.
        with open(chemin("latin.css"), "wb") as f:
            f.write(b"/* \xe9t\xe9 */\n")
        code, refus = lit_("latin.css")
        assert code == 400 and refus["error"].startswith("« latin.css » n'est pas un texte en UTF-8")
        os.remove(chemin("latin.css"))
        # Un projet sans vue web, un projet absent, pas de jeton.
        sans = "Le projet « Sans » n'a pas d'IHM à lui : choisissez « IHM du projet » dans « IHM du programme », au menu du projet."
        assert srv.get("/api/view/text?project=Sans&name=perso.css") == (400, {"error": sans})
        assert srv.post("/api/view/text", {"project": "Sans", "name": "perso.css", "text": "a", "digest": ""}) == (400, {"error": sans})
        assert not os.path.exists(os.path.join(str(tmp_path), "Sans", "ihm"))
        assert srv.get("/api/view/text?project=Absent&name=perso.css")[0] == 400
        assert lit_("perso.js", token=False)[0] == 403
        assert srv.request("POST", "/api/view/text", {"project": "Compteur", "name": "perso.js", "text": "x", "digest": "", "force": True}, token=False)[0] == 403
        assert octets("perso.js") == "// écrit ailleurs\n".encode()


def test_la_verification_d_une_vue_non_enregistree(tmp_path):
    """/api/check vérifie le projet avec le modèle que l'éditeur lui donne (« view »), à la place de celui du disque : l'onglet
    « Erreurs » parle de la vue telle qu'on la dessine, avant qu'elle soit enregistrée. Sans lui, c'est le fichier."""
    d = dessine(tmp_path, [{"id": "g", "kind": "field", "var": "gain", "x": 0, "y": 0}])
    messages = lambda res: [(x["severity"], x["message"]) for x in res["diagnostics"]]
    with Server(workspace=str(tmp_path)) as srv:
        assert messages(srv.post("/api/check", {"project": "Compteur", "overrides": {}})[1]) == []
        modele = {"format": 2, "items": [{"id": "libre", "kind": "switch", "x": 0, "y": 0}, {"id": "v", "kind": "field", "var": "vitesse", "x": 0, "y": 50}]}
        assert messages(srv.post("/api/check", {"project": "Compteur", "overrides": {}, "view": modele})[1]) == [
            ("error", VUE + " : l'élément « v » (un champ) montre « vitesse » : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."),
            ("warning", VUE + " : l'élément « libre » (un interrupteur) n'est lié à aucune variable : il est dessiné, et ne fait rien.")]
        assert messages(srv.post("/api/check", {"project": "Compteur", "overrides": {}, "view": {"format": 18}})[1]) == [("error", JSON_DU_MODELE + " : format plus récent que cette version de l'outil.")]
        for rien in ([1], "texte", None):                                       # pas un modèle : c'est le fichier qui est vérifié
            assert messages(srv.post("/api/check", {"project": "Compteur", "overrides": {}, "view": rien})[1]) == []
        assert messages(srv.post("/api/check", {"project": "Compteur", "overrides": {}})[1]) == []          # le disque n'a pas changé
    assert json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))["items"][0]["id"] == "g"


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoVueDessinee, le banc de mesure dont l'IHM est dessinée dans l'éditeur. Le projet se vérifie sans une remarque ; son
    programme sert la page qui dessine la vue, la feuille de style et le script de l'exemple. Ses éléments montrent les
    entrées et les sorties du VI, et trois variables locales ; il vit comme DemoVueWeb : une boîte demande le nom de
    l'opérateur, la tension suit la consigne, « Relever » ajoute aux relevés, « Arrêter » finit la boucle, et la fenêtre
    se ferme."""
    d = str(tmp_path / "DemoVueDessinee")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoVueDessinee", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["perso.css", "perso.js", "vue.ihm.json"]
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    assert i.brut("GET", "/")[2] == ressource("web/vue.html")
    for f in ("perso.css", "perso.js"):
        assert i.brut("GET", "/" + f)[2] == ressource("examples/DemoVueDessinee/ihm/principale/" + f), f
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["fit"], v["end"], v["stop"], v["drawn"], v["own"]) == ("Banc de mesure", 820, 500, "scale", "close", "v4", True, ["perso.css", "perso.js"])
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("consigne", "control"), ("tolérance", "control"), ("relever", "control"), ("arrêter", "control"), ("tension", "indicator"), ("dans la tolérance", "indicator"),
        ("relevés", "indicator"), ("opérateur", "indicator"), ("évolution", "indicator"), ("écart", "indicator"), ("tours", "indicator")]
    assert [(x["id"], x["kind"], x.get("var")) for x in v["items"]] == [
        ("titre", "label", None), ("commandes", "frame", None), ("mesures", "frame", None), ("operateur", "text", "v8"), ("consigne", "slider", "v1"), ("tolerance", "field", "v2"),
        ("relever", "button", "v3"), ("arreter", "button", "v4"), ("tension", "field", "v5"), ("voyant", "led", "v6"), ("courbe", "chart", "v9"), ("releves", "list", "v7"),
        ("ecart", "field", "v10"), ("tours", "field", "v11")]
    pres = lambda x, consigne: abs(x - consigne) <= 0.1501            # la tension : la consigne, à 0,15 V près
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})
    assert i.bonjour("p1", traced={"v9": 300}) == (200, OUI)
    b = i.boite()
    assert (b["kind"], b["title"], b["text"], b["value"]) == ("input", "Banc de mesure", "Nom de l'opérateur", "anonyme")
    assert i.repond(b["id"], 0, "Zoé") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v11", 0) >= 3)
    assert i.valeurs["v8"] == "Zoé" and pres(i.valeurs["v5"], 5) and i.valeurs["v7"] == []
    assert i.regle("v1", 8)[1]["ok"] is True and i.regle("v2", 1)[1]["ok"] is True
    i.attend(lambda p: pres(p.valeurs["v5"], 8) and p.valeurs["v6"] is True)
    assert appuie(i, "v3")[1]["ok"] is True
    i.attend(lambda p: len(p.valeurs["v7"]) == 1)
    assert appuie(i, "v4")[1]["ok"] is True
    b = i.attend(lambda p: p.dernier.get("dialog", {}).get("kind") == "message").dernier["dialog"]
    assert b["text"] == "Essai terminé : 1 relevé(s), opérateur « Zoé »." and i.repond(b["id"], 0) == (200, OUI)
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Zoé", i.sorties


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : son modèle, relu puis enregistré par l'outil, ne change pas d'un
    octet ; son VI non plus ; choisir à nouveau la vue web n'y touche pas. Le VI est celui de DemoVueWeb, à sa description
    et à son commentaire près : les deux exemples montrent le même banc, l'un dessiné, l'autre écrit à la main."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueDessinee")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json", "ihm/principale/perso.css", "ihm/principale/perso.js")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueDessinee", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueDessinee")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueDessinee", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueDessinee", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    ici, la_bas = json.loads(avant["Main.vi.json"]), json.loads(ressource("examples/DemoVueWeb/Main.vi.json"))
    assert ici["variables"] == la_bas["variables"] and ici["panel"] == la_bas["panel"] and ici["format"] == la_bas["format"] == 42
    sans = lambda vi: [n for n in vi["diagram"]["nodes"] if n["id"] != "n0"]
    assert sans(ici) == sans(la_bas) and ici["diagram"]["wires"] == la_bas["diagram"]["wires"] and ici["description"] != la_bas["description"]
