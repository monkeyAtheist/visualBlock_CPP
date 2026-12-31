"""Plusieurs écrans dans une même fenêtre, dans le cœur : le modèle d'une vue web (ihm/<vue>/vue.ihm.json) qui a des écrans
(« screens ») — la fenêtre du programme en montre un à la fois. Le format 3, que ne prend qu'une vue qui a des écrans, une
barre d'écrans ou un bouton d'écran ; ce que l'outil en lit, en écarte et en refuse ; la variable qui dit l'écran montré
(« window.screen ») et le rôle qu'elle a ; ce que vue.json en porte, pour la page du programme ; ce que l'outil donne à
l'éditeur ; l'exemple DemoVueEcrans.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La page dans un navigateur — un écran à la fois, la barre, les
boutons, le clavier — et l'onglet « Vue web » de l'éditeur sont dans tests/test_ui_vue_ecrans.py.

    python3 -m pytest tests/test_vue_ecrans.py
"""
import json
import os
import shutil

import pytest

from harness import ROOT, Server
from test_core import cli, node, wire
from test_face_avant import genere, projet
from test_globales_ihm import globales
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_structures import struct
from test_variables import rd, var, wr
from test_vue_dessinee import MODELE as SANS_ECRAN, FICHIERS, JSON_DU_MODELE, VUE
from test_vue_web import PAGE, compteur, lit, verifie, vue, vue_json

EXEMPLE = os.path.join(ROOT, "examples", "DemoVueEcrans")
# Les écrans de la vue d'essai : le troisième n'a pas de titre, son nom en tient lieu.
ECRANS = [{"id": "accueil", "title": "Accueil"}, {"id": "mesures", "title": "Mesures"}, {"id": "reglages"}]
ELEMENTS = [
    {"id": "barre", "kind": "nav", "x": 10, "y": 6, "w": 480, "h": 32},
    {"id": "avant", "kind": "goto", "x": 10, "y": 330, "to": "-1"},
    {"id": "apres", "kind": "goto", "x": 380, "y": 330, "to": "+1"},
    {"id": "vu", "kind": "text", "var": "vu", "x": 150, "y": 320, "w": 200},
    {"id": "bienvenue", "kind": "label", "screen": "accueil", "x": 20, "y": 60, "text": "Bienvenue", "size": 20},
    {"id": "voir", "kind": "goto", "screen": "accueil", "x": 20, "y": 120, "to": "mesures", "text": "Voir les mesures"},
    {"id": "saisie", "kind": "field", "screen": "accueil", "var": "saisie", "x": 20, "y": 180, "w": 120},
    {"id": "courbe", "kind": "chart", "screen": "mesures", "var": "tours", "x": 20, "y": 50, "w": 440, "h": 190},
    {"id": "recu", "kind": "field", "screen": "mesures", "var": "recu", "x": 20, "y": 256, "w": 120},
    {"id": "appui", "kind": "button", "screen": "reglages", "var": "appui", "x": 20, "y": 60, "text": "Tenir", "action": "switch-hold"},
    {"id": "allume", "kind": "led", "var": "allume", "x": 340, "y": 270},
    {"id": "arret", "kind": "button", "screen": "reglages", "var": "arreter", "x": 20, "y": 140, "text": "Arrêter"},
]
NOM_D_ECRAN = (" ne convient pas au nom d'un écran (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »). "
               "L'écran est ignoré.")


def navigue():
    """Un VI qui tourne, pour les écrans. Chaque sortie recopie une entrée : « vu », le texte « écran » ; « étape », l'entier
    « demande » ; « allumé », le booléen « appui » ; « reçu », le flottant « saisie ». « tours » compte, et la boucle finit
    quand « arrêter » est vrai. « étage » est une entrée et sortie, que le diagramme écrit — il y met « demande » — tant que
    « forcer » est vrai ; « page » (un texte), « rang » (un entier) et « drapeau » (un booléen), trois variables locales."""
    force = struct("C", "case", 200, 440, 300, 110, frames=[([rd("rq", "demande", 20, 40), wr("wq", "etage", 160, 40)], [wire(8, ("rq", "out"), ("wq", "in"))]), ([], [])], shown=0)
    interieur = ([
        rd("re", "ecran", 40, 40), wr("wv", "vu", 300, 40),
        rd("rd", "demande", 40, 100), wr("we", "etape", 300, 100),
        rd("rp", "appui", 40, 160), wr("wl", "allume", 300, 160),
        rd("rs", "saisie", 40, 220), wr("wr", "recu", 300, 220),
        wr("wt", "tours", 300, 280),
        rd("ra", "arreter", 40, 340), node("c5", "const.i32", 40, 400, value=5), node("at", "time.wait", 200, 400),
        rd("rf", "forcer", 40, 480), force,
    ], [
        wire(1, ("re", "out"), ("wv", "in")), wire(2, ("rd", "out"), ("we", "in")), wire(3, ("rp", "out"), ("wl", "in")), wire(4, ("rs", "out"), ("wr", "in")),
        wire(5, ("L", "i"), ("wt", "in")), wire(6, ("ra", "out"), ("L", "stop")), wire(7, ("c5", "out"), ("at", "ms")), wire(9, ("rf", "out"), ("C", "sel")),
    ])
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 560, "h": 620, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("ecran", "écran", "string", "in", ""), var("vu", "vu", "string", "out", ""),
                 var("demande", "demande", "i32", "in", 0), var("etape", "étape", "i32", "out", 0),
                 var("appui", "appui", "bool", "in", False), var("allume", "allumé", "bool", "out", False),
                 var("saisie", "saisie", "f64", "in", 0), var("recu", "reçu", "f64", "out", 0),
                 var("tours", "tours", "i32", "out", 0), var("arreter", "arrêter", "bool", "in", False),
                 var("etage", "étage", "i32", "inout", 0), var("forcer", "forcer", "bool", "in", False),
                 var("page", "page", "string", "local", ""), var("rang", "rang", "i32", "local", 0), var("drapeau", "drapeau", "bool", "local", False)]
    return [L], [], variables


def modele(variable=None, ecrans=ECRANS, elements=ELEMENTS, **autre):
    """Le modèle de la vue d'essai : trois écrans ; sur tous, une barre d'écrans, « Précédent », « Suivant », ce que le
    diagramme a vu et un voyant ; sur chacun, ses éléments. variable : celle qui dit l'écran montré."""
    fenetre = {"title": "Écrans", "w": 500, "h": 380, "stop": "arrêter", **({"screen": variable} if variable else {}), **autre.pop("window", {})}
    return {"format": 3, "window": fenetre, **({"screens": ecrans} if ecrans is not None else {}), "items": elements, **autre}


def ecrans(root, vue_=None, fichiers=None, nom="Ecrans"):
    """Un projet dont le VI principal est « navigue », et dont la vue web a des écrans."""
    return vue(projet(root, {"Main": navigue()}, nom=nom), modele() if vue_ is None else vue_, fichiers or {})


def roles(d):
    """Les variables que la vue lie, et le rôle de chacune."""
    return {x["id"]: x["role"] for x in vue_json(d)["variables"]}


# --- ce que l'outil lit, ce qu'il génère ------------------------------------------------------------------------------------

def test_une_vue_a_ecrans(tmp_path):
    """Un modèle qui a des écrans (« screens ») se vérifie sans une remarque. vue.json les porte dans leur ordre — le premier
    est celui que la fenêtre montre au départ —, chacun avec son titre, ou son nom s'il n'en a pas ; chaque élément y dit
    son écran (« screen », après sa forme), et celui qui n'en dit pas est sur tous ; la variable qui dit l'écran montré y
    est nommée par son identifiant (« screen »), qu'on l'ait écrite par son nom ou par son identifiant. Rien d'autre ne
    change dans le programme : c'est sa page qui montre un écran à la fois, et le C++ du diagramme est celui de la même vue
    sans écrans."""
    d = ecrans(tmp_path, modele("écran"))
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0, out
    v = vue_json(d)
    assert v["screens"] == [{"id": "accueil", "title": "Accueil"}, {"id": "mesures", "title": "Mesures"}, {"id": "reglages", "title": "reglages"}]
    assert v["screen"] == "ecran" and v["drawn"] is True and v["stop"] == "arreter"
    assert [(x["id"], x["kind"], x.get("screen")) for x in v["items"]] == [
        ("barre", "nav", None), ("avant", "goto", None), ("apres", "goto", None), ("vu", "text", None), ("bienvenue", "label", "accueil"), ("voir", "goto", "accueil"),
        ("saisie", "field", "accueil"), ("courbe", "chart", "mesures"), ("recu", "field", "mesures"), ("appui", "button", "reglages"), ("allume", "led", None), ("arret", "button", "reglages")]
    elements = {x["id"]: x for x in v["items"]}
    assert elements["voir"] == {"id": "voir", "kind": "goto", "screen": "accueil", "x": 20, "y": 120, "to": "mesures", "text": "Voir les mesures"}
    assert list(elements["saisie"]) == ["id", "kind", "screen", "var", "x", "y", "w"] and elements["apres"] == {"id": "apres", "kind": "goto", "x": 380, "y": 330, "to": "+1"}
    assert elements["barre"] == {"id": "barre", "kind": "nav", "x": 10, "y": 6, "w": 480, "h": 32}
    # Une barre, un bouton d'écran ne lient aucune variable ; « écran », une entrée, est une commande comme les autres.
    assert roles(d) == {"ecran": "control", "vu": "indicator", "demande": "control", "etape": "indicator", "appui": "control", "allume": "indicator", "saisie": "control",
                        "recu": "indicator", "tours": "indicator", "arreter": "control", "etage": "control", "forcer": "control"}
    principal, face = genere(d, "main.cpp"), genere(d, "face_Main.cpp")
    par_identifiant = ecrans(tmp_path / "id", modele("ecran"))
    assert cli("gen", par_identifiant)[0] == 0 and vue_json(par_identifiant) == v
    # La même vue sans écrans, au format 2 : le même C++, et un vue.json qui ne parle pas d'écrans.
    sans = ecrans(tmp_path / "sans", {"format": 2, "window": modele()["window"], "items": [{k: x for k, x in e.items() if k != "screen"} for e in ELEMENTS if e["kind"] not in ("nav", "goto")]})
    assert verifie(sans) == (0, [], []) and cli("gen", sans)[0] == 0
    assert genere(sans, "main.cpp") == principal and genere(sans, "face_Main.cpp") == face
    w = vue_json(sans)
    assert "screens" not in w and "screen" not in w and all("screen" not in x for x in w["items"])


def test_le_modele_tel_que_l_outil_l_ecrit(tmp_path):
    """L'outil écrit les écrans à sa façon : après la fenêtre, un par ligne, son nom puis son titre — sans blancs autour,
    absent s'il est vide. L'écran d'un élément s'écrit après sa forme, la variable de l'écran montré à la fin de la
    fenêtre. Le format est 3 dès que la vue a des écrans, une barre d'écrans ou un bouton d'écran — ce qu'une version
    d'avant écarterait en lisant — et reste 2 pour toute autre vue dessinée, 1 pour une page écrite à la main : une vue à
    un seul écran s'écrit comme avant, à l'octet près. Sans écrans, personne n'a d'écran à dire : la variable et l'écran
    des éléments s'en vont."""
    d = ecrans(tmp_path, {"format": 2, "items": []})
    items = [
        {"kind": "nav", "x": 10, "y": 6, "w": 480, "dir": "v", "var": "tours", "role": "control"},
        {"id": "suite", "to": "+1", "kind": "goto", "y": 300, "x": 380, "screen": "accueil"},
        {"id": "champ", "var": "saisie", "screen": "mesures", "kind": "field", "x": 20, "y": 60},
        {"id": "titre", "kind": "label", "text": "Partout", "x": 0, "y": 0, "screen": ""},
    ]
    with Server(workspace=str(tmp_path)) as srv:
        code, lue = srv.get("/api/view?project=Ecrans")
        assert code == 200 and lue["model"] == {"format": 2, "window": {"w": 640, "h": 480}, "items": []}
        envoye = {"window": {"w": 500, "h": 300, "screen": "écran", "stop": "arrêter", "title": "Écrans"},
                  "screens": [{"id": "accueil", "title": "  Accueil  ", "inconnu": 1}, {"title": "", "id": "mesures"}, {"id": "long", "title": "é" * 150}], "items": items}
        code, res = srv.post("/api/view/save", {"project": "Ecrans", "model": envoye, "digest": lue["digest"]})
        assert code == 200 and res["ok"] is True, res
        texte = lit(d, "ihm", "principale", "vue.ihm.json")
        assert texte == """{
  "format": 3,
  "window": {"title": "Écrans", "w": 500, "h": 300, "stop": "arrêter", "screen": "écran"},
  "screens": [
    {"id": "accueil", "title": "Accueil"},
    {"id": "mesures"},
    {"id": "long", "title": "%s"}
  ],
  "items": [
    {"id": "e1", "kind": "nav", "x": 10, "y": 6, "w": 480, "dir": "v"},
    {"id": "suite", "kind": "goto", "screen": "accueil", "x": 380, "y": 300, "to": "+1"},
    {"id": "champ", "kind": "field", "screen": "mesures", "var": "saisie", "x": 20, "y": 60},
    {"id": "titre", "kind": "label", "x": 0, "y": 0, "text": "Partout"}
  ]
}
""" % ("é" * 100)
        # Relu, il est ce que l'outil a écrit ; enregistré tel qu'il a été relu, il ne change pas d'un octet.
        code, relue = srv.get("/api/view?project=Ecrans")
        assert relue["digest"] == res["digest"] and relue["model"] == json.loads(texte)
        assert srv.post("/api/view/save", {"project": "Ecrans", "model": relue["model"], "digest": relue["digest"]})[1]["digest"] == res["digest"]
        assert lit(d, "ihm", "principale", "vue.ihm.json") == texte
        ecrit = lambda m: (srv.post("/api/view/save", {"project": "Ecrans", "model": m, "digest": ""})[0], json.loads(lit(d, "ihm", "principale", "vue.ihm.json")))  # noqa: E731
        # Sans écrans : la variable de l'écran montré et l'écran de chaque élément n'ont plus rien à dire. Une barre, un
        # bouton d'écran restent, et gardent la vue au format 3.
        assert ecrit({**envoye, "screens": []}) == (200, {
            "format": 3, "window": {"title": "Écrans", "w": 500, "h": 300, "stop": "arrêter"},
            "items": [{"id": "e1", "kind": "nav", "x": 10, "y": 6, "w": 480, "dir": "v"}, {"id": "suite", "kind": "goto", "x": 380, "y": 300, "to": "+1"},
                      {"id": "champ", "kind": "field", "var": "saisie", "x": 20, "y": 60}, {"id": "titre", "kind": "label", "x": 0, "y": 0, "text": "Partout"}]})
        # Sans écrans, sans barre et sans bouton d'écran : une vue dessinée comme avant, au format 2.
        assert ecrit({"format": 3, "window": {"w": 500, "h": 300, "screen": "écran"}, "items": items[2:]}) == (200, {
            "format": 2, "window": {"w": 500, "h": 300}, "items": [{"id": "champ", "kind": "field", "var": "saisie", "x": 20, "y": 60}, {"id": "titre", "kind": "label", "x": 0, "y": 0, "text": "Partout"}]})
        # Des écrans sans un élément, puis une page écrite à la main qui garde ses écrans : le format 3.
        assert ecrit({"screens": [{"id": "seul"}], "items": []}) == (200, {"format": 3, "window": {"w": 640, "h": 480}, "screens": [{"id": "seul"}], "items": []})
        assert ecrit({"page": "index.html", "window": {"screen": "rang"}, "screens": [{"id": "a"}, {"id": "b", "title": "B"}]}) == (200, {
            "format": 3, "window": {"w": 640, "h": 480, "screen": "rang"}, "page": "index.html", "screens": [{"id": "a"}, {"id": "b", "title": "B"}]})
    # La vue d'essai de tests/test_vue_dessinee.py, qui n'a qu'un écran : l'outil l'écrit au format 2, sans un mot des écrans.
    simple = compteur(tmp_path / "simple", SANS_ECRAN, FICHIERS)
    with Server(workspace=str(tmp_path / "simple")) as srv:
        lue = srv.get("/api/view?project=Compteur")[1]
        assert srv.post("/api/view/save", {"project": "Compteur", "model": lue["model"], "digest": lue["digest"]})[0] == 200
    relu = json.loads(lit(simple, "ihm", "principale", "vue.ihm.json"))
    assert relu == SANS_ECRAN and list(relu) == ["format", "window", "items"]


# --- ce que l'onglet « Erreurs » dit des écrans ------------------------------------------------------------------------------

def test_ce_qu_une_vue_a_ecrans_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement, et la fenêtre s'en passe : une ligne de « screens » qui ne dit pas son
    nom, un nom qui ne convient pas — la règle est celle du nom d'un élément —, un nom porté deux fois ; un élément posé
    sur un écran que la vue n'a pas, montré sur tous pour qu'on le retrouve ; un bouton d'écran qui ne dit pas où il mène,
    ou qui mène à un écran que la vue n'a pas. Les noms des écrans et ceux des éléments ne se gênent pas : un écran et un
    élément peuvent porter le même. Dans une vue sans écrans, une barre d'écrans n'a rien à montrer et un bouton d'écran
    ne mène nulle part."""
    d = ecrans(tmp_path, modele("écran", ecrans=[
        {"title": "Sans nom"}, "texte", {"id": "accueil", "title": "Accueil"}, {"id": "é1"}, {"id": "filaire-ecran"}, {"id": "9e"}, {"id": "x" * 41},
        {"id": "accueil", "title": "Encore"}, {"id": "mesures"},
    ], elements=[
        {"id": "accueil", "kind": "label", "screen": "accueil", "x": 0, "y": 0, "text": "Un élément du nom de son écran"},
        {"id": "perdu", "kind": "field", "var": "saisie", "screen": "ailleurs", "x": 0, "y": 40},
        {"id": "nulle", "kind": "goto", "x": 0, "y": 100},
        {"id": "absent", "kind": "goto", "x": 0, "y": 140, "to": "reglages"},
        {"id": "loin", "kind": "goto", "x": 0, "y": 180, "to": "+2"},
        {"id": "bon", "kind": "goto", "x": 0, "y": 220, "to": "-1"},
        {"id": "barre", "kind": "nav", "x": 0, "y": 260},
    ]))
    code, erreurs, avis = verifie(d)
    assert code == 0 and erreurs == []
    assert avis == [
        JSON_DU_MODELE + " : une ligne de « screens » ne dit pas le nom de son écran (« id »). Elle est ignorée.",
        JSON_DU_MODELE + " : une ligne de « screens » ne dit pas le nom de son écran (« id »). Elle est ignorée.",
        JSON_DU_MODELE + " : « é1 »" + NOM_D_ECRAN,
        JSON_DU_MODELE + " : « filaire-ecran »" + NOM_D_ECRAN,
        JSON_DU_MODELE + " : « 9e »" + NOM_D_ECRAN,
        JSON_DU_MODELE + " : « " + "x" * 41 + " »" + NOM_D_ECRAN,
        JSON_DU_MODELE + " : deux écrans portent le nom « accueil ». Le second est ignoré.",
        JSON_DU_MODELE + " : l'élément « perdu » est sur l'écran « ailleurs », que la vue n'a pas. Il est montré sur tous les écrans.",
        VUE + " : le bouton d'écran « nulle » ne dit pas où il mène (« to ») : le nom d'un écran, « +1 » pour le suivant, « -1 » pour le précédent, « # » et le nom d'une "
        "fenêtre pour l'ouvrir, « !close » pour fermer celle où il est.",
        VUE + " : le bouton d'écran « absent » mène à « reglages », un écran que la vue n'a pas : il ne fait rien.",
        VUE + " : le bouton d'écran « loin » mène à « +2 », un écran que la vue n'a pas : il ne fait rien.",
    ]
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert v["screens"] == [{"id": "accueil", "title": "Accueil"}, {"id": "mesures", "title": "mesures"}] and v["screen"] == "ecran"
    assert [(x["id"], x.get("screen")) for x in v["items"]] == [("accueil", "accueil"), ("perdu", None), ("nulle", None), ("absent", None), ("loin", None), ("bon", None), ("barre", None)]
    # Sans écrans : la barre et les boutons le disent, et la variable de l'écran montré n'est pas cherchée — même absente du VI.
    sans = ecrans(tmp_path / "sans", modele("vitesse", ecrans=None, elements=[
        {"id": "barre", "kind": "nav", "x": 0, "y": 0}, {"id": "suite", "kind": "goto", "x": 0, "y": 40, "to": "+1"}, {"id": "champ", "kind": "field", "var": "saisie", "screen": "accueil", "x": 0, "y": 80}]))
    code, erreurs, avis = verifie(sans)
    assert code == 0 and erreurs == [] and avis == [
        JSON_DU_MODELE + " : l'élément « champ » est sur l'écran « accueil », que la vue n'a pas. Il est montré sur tous les écrans.",
        VUE + " : la barre d'écrans « barre » n'a rien à montrer : la vue n'a pas d'écrans. Ajoutez-en dans l'éditeur de la vue.",
        VUE + " : le bouton d'écran « suite » ne mène nulle part : la vue n'a pas d'écrans. Ajoutez-en dans l'éditeur de la vue.",
    ]
    assert cli("gen", sans)[0] == 0
    v = vue_json(sans)
    assert "screens" not in v and "screen" not in v and [(x["id"], x["kind"]) for x in v["items"]] == [("barre", "nav"), ("suite", "goto"), ("champ", "field")]


ECRAN_MONTRE = "L'écran montré par la vue web « principale » (« screen » : "
REFUS = [
    # (ce qui ne va pas, le modèle, l'erreur)
    ("une variable que le VI n'a pas", modele("vitesse"),
     ECRAN_MONTRE + "« vitesse ») : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."),
    ("un booléen", modele("appui"),
     ECRAN_MONTRE + "« appui ») : « appui » (booléen) ne dit pas un écran. Il faut un nombre, le rang de l'écran à partir de 0, ou un texte, son nom."),
    ("une variable locale qui n'est ni un nombre ni un texte", modele("drapeau"),
     ECRAN_MONTRE + "« drapeau ») : « drapeau » (booléen) ne dit pas un écran. Il faut un nombre, le rang de l'écran à partir de 0, ou un texte, son nom."),
    ("plus de cent écrans", modele(ecrans=[{"id": f"e{k}"} for k in range(101)]), VUE + " a plus de 100 écrans."),
]


@pytest.mark.parametrize("quoi,vue_,erreur", REFUS, ids=[r[0] for r in REFUS])
def test_une_vue_a_ecrans_qui_ne_va_pas(tmp_path, quoi, vue_, erreur):
    """Ce qui empêche la fenêtre de montrer ses écrans est une erreur du projet, qui dit quoi y changer : la variable de
    l'écran montré que le VI n'a pas, ou qui n'est ni un nombre ni un texte ; plus de cent écrans. La compilation est
    refusée, pour la même raison."""
    d = ecrans(tmp_path, vue_)
    code, erreurs, _ = verifie(d)
    assert code == 1 and erreurs == [erreur], erreurs
    code, out = cli("build", d)
    assert code == 1 and erreur in out, out[-2000:]


def test_cent_ecrans(tmp_path):
    """Cent écrans, la limite : la vue se vérifie, et vue.json les porte tous."""
    d = ecrans(tmp_path, modele(ecrans=[{"id": f"e{k}"} for k in range(100)], elements=[{"id": "barre", "kind": "nav", "x": 0, "y": 0}]))
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert [x["id"] for x in vue_json(d)["screens"]] == [f"e{k}" for k in range(100)]


# --- la variable qui dit l'écran montré -------------------------------------------------------------------------------------

ROLES = [
    # (la variable, ce que le modèle dit d'autre, son identifiant, son rôle)
    ("écran", {}, "ecran", "control"),                                              # une entrée, un texte : la fenêtre la règle
    ("demande", {}, "demande", "control"),                                          # une entrée, un entier
    ("saisie", {}, "saisie", "control"),                                            # un flottant est un nombre
    ("étage", {}, "etage", "control"),                                              # une entrée et sortie
    ("vu", {}, "vu", "indicator"),                                                  # une sortie : seul le diagramme change l'écran
    ("etape", {}, "etape", "indicator"),
    ("rang", {}, "rang", "indicator"),                                              # une variable locale : un indicateur, d'office
    ("rang", {"vars": [{"var": "rang", "role": "control"}]}, "rang", "control"),    # sauf si la vue lui a donné le rôle d'une commande
    ("page", {"vars": [{"var": "page"}]}, "page", "indicator"),
    ("page", {"elements": [{"id": "p", "kind": "text", "var": "page", "role": "control", "x": 0, "y": 0}]}, "page", "control"),      # par un élément aussi
]


@pytest.mark.parametrize("variable,autre,identifiant,role", ROLES, ids=[f"{r[0]} : {r[3]}" + (" (le rôle donné)" if r[1] else "") for r in ROLES])
def test_le_role_de_la_variable_de_l_ecran(tmp_path, variable, autre, identifiant, role):
    """La variable qui dit l'écran montré est un nombre — le rang de l'écran, à partir de 0 — ou un texte, son nom. Une
    entrée du VI principal, une entrée et sortie : une commande, que la fenêtre règle quand on y change d'écran. Une
    sortie : un indicateur — seul le diagramme change l'écran. Une variable locale a le rôle que la vue lui donne déjà, par
    « vars » ou par un élément ; sans cela c'est un indicateur. Elle est liée même si aucun élément ne la montre."""
    d = ecrans(tmp_path, modele(variable, **autre))
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert v["screen"] == identifiant and roles(d)[identifiant] == role


def test_une_variable_globale_dit_l_ecran(tmp_path):
    """Une variable globale du projet peut dire l'écran montré : un indicateur d'office, une commande si la vue lui en donne
    le rôle, comme pour une variable locale. La vue la nomme : tant qu'elle le fait, la globale ne se retire pas du projet."""
    variables = [{"id": "g1", "name": "écran du banc", "type": "string"}, {"id": "g2", "name": "étape du banc", "type": "i32"}, {"id": "g3", "name": "libre", "type": "f64"}]
    d = globales(ecrans(tmp_path, modele("écran du banc")), variables)
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    v = vue_json(d)
    assert v["screen"] == "g1" and {x["id"]: (x["scope"], x["role"]) for x in v["variables"] if x["scope"] == "global"} == {"g1": ("global", "indicator")}
    commande = globales(ecrans(tmp_path / "commande", modele("g2", vars=[{"var": "g2", "role": "control"}])), variables)
    assert verifie(commande) == (0, [], []) and cli("gen", commande)[0] == 0
    v = vue_json(commande)
    assert v["screen"] == "g2" and {x["id"]: (x["scope"], x["role"]) for x in v["variables"] if x["scope"] == "global"} == {"g2": ("global", "control")}
    with Server(workspace=str(tmp_path)) as srv:
        res = srv.post("/api/check", {"project": "Ecrans", "overrides": {}})[1]
        assert {g: x.get("view") for g, x in res["globals"].items()} == {"g1": True, "g2": None, "g3": None}
        retire = lambda gid: srv.post("/api/project/globals", {"project": "Ecrans", "globals": [g for g in variables if g["id"] != gid]})  # noqa: E731
        assert retire("g1") == (400, {"error": "La variable globale « écran du banc » est encore liée par la vue web « principale » : retirez-en d'abord ses éléments."})
        assert retire("g3")[0] == 200


# --- ce que l'outil donne à l'éditeur, ce qu'une page écrite à la main reçoit --------------------------------------------------

def test_l_outil_verifie_les_ecrans_d_une_vue_non_enregistree(tmp_path):
    """/api/check vérifie le projet avec le modèle que l'éditeur lui donne : l'onglet « Erreurs » parle des écrans tels qu'on
    les dessine, avant qu'ils soient enregistrés. Un modèle d'un format que l'outil ne connaît pas encore est refusé, à la
    vérification comme à l'enregistrement."""
    d = ecrans(tmp_path, modele("écran"))
    avant = lit(d, "ihm", "principale", "vue.ihm.json")
    messages = lambda res: [(x["severity"], x["message"]) for x in res["diagnostics"]]  # noqa: E731
    with Server(workspace=str(tmp_path)) as srv:
        assert messages(srv.post("/api/check", {"project": "Ecrans", "overrides": {}})[1]) == []
        dessine = modele("drapeau", elements=ELEMENTS + [{"id": "ailleurs", "kind": "goto", "x": 0, "y": 0, "to": "absent"}])
        assert messages(srv.post("/api/check", {"project": "Ecrans", "overrides": {}, "view": dessine})[1]) == [
            ("error", ECRAN_MONTRE + "« drapeau ») : « drapeau » (booléen) ne dit pas un écran. Il faut un nombre, le rang de l'écran à partir de 0, ou un texte, son nom."),
            ("warning", VUE + " : le bouton d'écran « ailleurs » mène à « absent », un écran que la vue n'a pas : il ne fait rien.")]
        futur = {**modele("écran"), "format": 14}   # 13 : un explorateur de fichiers
        assert messages(srv.post("/api/check", {"project": "Ecrans", "overrides": {}, "view": futur})[1]) == [("error", JSON_DU_MODELE + " : format plus récent que cette version de l'outil.")]
        assert srv.post("/api/view/save", {"project": "Ecrans", "model": futur, "digest": ""}) == (400, {"error": "Le modèle de la vue ne se lit pas."})
        assert messages(srv.post("/api/check", {"project": "Ecrans", "overrides": {}})[1]) == []
    assert lit(d, "ihm", "principale", "vue.ihm.json") == avant


def test_les_ecrans_d_une_page_ecrite_a_la_main(tmp_path):
    """Une page écrite à la main qui garde les éléments de l'outil — elle charge filaire/js/vue.js — reçoit les écrans dans
    vue.json : ses boîtes disent elles-mêmes leur écran (data-ecran), et le modèle ne lui donne pas d'éléments. Une page qui
    ne s'en sert pas n'a rien à en faire, et vue.json ne lui en dit rien. Dans les deux cas la variable de l'écran montré
    est liée — ici une variable locale, qu'aucun élément ne montre."""
    reprise = ('<!DOCTYPE html>\n<html lang="fr">\n<head><meta charset="utf-8"><script src="filaire.js"></script>'
               '<script type="module" src="filaire/js/vue.js"></script></head>\n<body></body>\n</html>\n')
    d = ecrans(tmp_path, modele("rang", page="index.html"), {"index.html": reprise})
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    v = vue_json(d)
    assert v["screens"] == [{"id": "accueil", "title": "Accueil"}, {"id": "mesures", "title": "Mesures"}, {"id": "reglages", "title": "reglages"}]
    assert v["screen"] == "rang" and "items" not in v and "drawn" not in v and roles(d)["rang"] == "indicator"
    seule = ecrans(tmp_path / "seule", modele("rang", page="index.html"), {"index.html": PAGE})
    assert verifie(seule) == (0, [], []) and cli("gen", seule)[0] == 0
    v = vue_json(seule)
    assert "screens" not in v and "items" not in v and v["screen"] == "rang" and roles(seule)["rang"] == "indicator"
    # Sans la variable : la même page, et une variable locale de moins à lier.
    sans = ecrans(tmp_path / "sans", modele(page="index.html"), {"index.html": PAGE})
    assert cli("gen", sans)[0] == 0 and "rang" not in roles(sans) and "screen" not in vue_json(sans)


# --- le programme -----------------------------------------------------------------------------------------------------------

def test_le_programme_sert_ses_ecrans(tmp_path, lance):
    """Le programme sert vue.json avec ses écrans, et la variable de l'écran montré est une commande comme une autre : ce que
    la fenêtre y règle — ici le nom d'un écran, comme la page le fait quand on change d'écran —, le diagramme le lit."""
    d = ecrans(tmp_path, modele("écran"))
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert v["screen"] == "ecran" and [x["id"] for x in v["screens"]] == ["accueil", "mesures", "reglages"]
    assert i.bonjour("p1") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    assert i.valeurs["vu"] == "" and i.valeurs["ecran"] == ""
    assert i.regle("ecran", "mesures")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["vu"] == "mesures")
    assert i.regle("arreter", True)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoVueEcrans, un banc de mesure dont la fenêtre a trois écrans : « Réglages », « Mesures », « Relevés ». Le projet se
    vérifie sans une remarque ; son programme sert la page qui dessine la vue, et vue.json porte ses écrans, sa barre, ses
    boutons d'écran et la variable « écran », une entrée du VI que la fenêtre règle. Le diagramme ne mesure que sur l'écran
    « Mesures » : ailleurs la boucle tourne, le voyant « mesure en cours » est éteint et la tension ne bouge pas. « Relever »
    ajoute aux relevés, « Arrêter » finit la boucle, et la fenêtre se ferme."""
    d = str(tmp_path / "DemoVueEcrans")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoVueEcrans", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["vue.ihm.json"]
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["fit"], v["end"], v["stop"], v["screen"], v["drawn"], v["own"]) == ("Banc de mesure", 820, 500, "scale", "close", "v4", "v5", True, [])
    assert v["screens"] == [{"id": "reglages", "title": "Réglages"}, {"id": "mesures", "title": "Mesures"}, {"id": "releves", "title": "Relevés"}]
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("consigne", "control"), ("tolérance", "control"), ("relever", "control"), ("arrêter", "control"), ("écran", "control"), ("tension", "indicator"),
        ("dans la tolérance", "indicator"), ("relevés", "indicator"), ("mesure en cours", "indicator"), ("nombre de relevés", "indicator"), ("évolution", "indicator"), ("tours", "indicator")]
    assert [(x["id"], x["kind"], x.get("screen"), x.get("var") or x.get("to")) for x in v["items"]] == [
        ("titre", "label", None, None), ("barre", "nav", None, None), ("cadre1", "frame", "reglages", None), ("consigne", "slider", "reglages", "v1"),
        ("tolerance", "field", "reglages", "v2"), ("note", "label", "reglages", None), ("commencer", "goto", "reglages", "mesures"), ("tension", "field", "mesures", "v6"),
        ("voyant", "led", "mesures", "v7"), ("relever", "button", "mesures", "v3"), ("courbe", "chart", "mesures", "v11"), ("releves", "list", "releves", "v8"),
        ("nombre", "field", "releves", "v10"), ("reprendre", "goto", "releves", "mesures"), ("avant", "goto", None, "-1"), ("apres", "goto", None, "+1"),
        ("encours", "led", None, "v9"), ("tours", "field", None, "v12"), ("arreter", "button", None, "v4")]
    pres = lambda x, consigne: abs(x - consigne) <= 0.1501            # la tension : la consigne, à 0,15 V près
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})
    assert i.bonjour("p1", traced={"v11": 300}) == (200, OUI)
    # Personne n'a encore dit l'écran : la boucle tourne, et rien n'est mesuré.
    i.attend(lambda p: p.valeurs.get("v12", 0) >= 3)
    assert i.valeurs["v5"] == "" and i.valeurs["v9"] is False and i.valeurs["v6"] == 0 and i.valeurs["v8"] == []
    # La fenêtre montre « Réglages », son premier écran, et le dit : toujours rien.
    assert i.regle("v5", "reglages")[1]["ok"] is True
    tours = i.etat()["values"].get("v12", i.valeurs["v12"])
    i.attend(lambda p: p.valeurs["v12"] >= tours + 3)
    assert i.valeurs["v9"] is False and i.valeurs["v6"] == 0
    # « Mesures » : la tension suit la consigne, « Relever » ajoute aux relevés.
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
    octet ; son VI non plus ; choisir à nouveau la vue web n'y touche pas. Son modèle est au format 3, son VI à celui de
    DemoVueDessinee : les écrans ne changent rien à ce qu'un VI enregistre."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueEcrans")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueEcrans", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueEcrans")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueEcrans", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueEcrans", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    modele_, vi = json.loads(avant["ihm/principale/vue.ihm.json"]), json.loads(avant["Main.vi.json"])
    assert modele_["format"] == 3 and list(modele_) == ["format", "window", "screens", "items"] and modele_["window"]["screen"] == "v5"
    assert vi["format"] == json.loads(lit(ROOT, "examples", "DemoVueDessinee", "Main.vi.json"))["format"] == 42
