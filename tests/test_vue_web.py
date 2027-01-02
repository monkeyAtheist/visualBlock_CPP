"""La vue web d'un projet, dans le cœur : une page écrite à la main, que le programme sert à sa fenêtre à la place de la
face-avant de son VI principal. Ce que le projet en dit (« ihm » de project.json, le format 2) et ce que l'outil lit de son
dossier (ihm/<vue> : le modèle vue.ihm.json, la page, ses fichiers) ; ce que l'onglet « Erreurs » dit d'une vue qui ne va
pas ; les liaisons avec les variables du VI principal et la forme de leurs valeurs (vue.json) ; ce que l'outil génère ; le
programme lui-même, dont les essais jouent la page : il sert les fichiers de la vue, filaire.js et vue.json, et vit comme un
programme dont la face-avant est l'IHM ; « --sans-ihm » et « --face » ; l'outil (choisir l'IHM du projet, ouvrir le dossier
de la vue) ; l'exemple DemoVueWeb.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun, et le programme écrit son adresse. La page dans un navigateur,
filaire.js compris, et le menu de l'éditeur sont dans tests/test_ui_vue_web.py.

    python3 -m pytest tests/test_vue_web.py
"""
import glob
import json
import os
import re
import shutil
import time

import pytest

from harness import ROOT, Server, ecrit
from test_arrays import strict
from test_core import cli, program_output
from test_face_avant import ECHOS, TYPES, boucle, echo, genere, projet
from test_ihm import IHM, OUI, avec_ihm, construit, lance, octets_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_core import wire
from test_variables import rd, var, wr

EXEMPLE = os.path.join(ROOT, "examples", "DemoVueWeb")
PAGE = '<!doctype html>\n<html lang="fr">\n<head><meta charset="utf-8"><title>Essai</title><script src="filaire.js"></script></head>\n<body><p id="p">vue</p></body>\n</html>\n'
# Ce qui dessine les popups du programme, et que filaire.js charge : toute page d'une vue le reçoit de l'outil.
BOITES = ["filaire/js/dialogbox.js", "filaire/js/util.js"]
MODELE = {"format": 1, "window": {"title": "Compteur web", "w": 500, "h": 380, "stop": "arrêter"}, "page": "index.html",
          "vars": [{"var": "seuil", "role": "control"}, {"var": "memo"}]}


def choisit(d, vue="principale", kind="web", fmt=2):
    """Écrit dans project.json l'IHM que le projet choisit."""
    chemin = os.path.join(d, "project.json")
    with open(chemin, encoding="utf-8") as f:
        manifeste = json.load(f)
    manifeste["format"] = fmt
    manifeste["ihm"] = {"kind": kind, "view": vue}
    ecrit(chemin, manifeste)
    return d


def vue(d, modele=MODELE, fichiers=None, nom="principale", choisie=True):
    """Donne au projet une vue web : son dossier ihm/<nom>, son modèle (un dictionnaire, un texte, ou rien), ses fichiers
    ({chemin: texte ou octets} ; à défaut, une page qui charge filaire.js). Et la choisit dans project.json."""
    dossier = os.path.join(d, "ihm", nom)
    os.makedirs(dossier, exist_ok=True)
    if modele is not None:
        ecrit(os.path.join(dossier, "vue.ihm.json"), modele)
    for chemin, contenu in ({"index.html": PAGE} if fichiers is None else fichiers).items():
        cible = os.path.join(dossier, *chemin.split("/"))
        os.makedirs(os.path.dirname(cible), exist_ok=True)
        ecrit(cible, contenu)
    return choisit(d, nom) if choisie else d


def compteur(root, modele=MODELE, fichiers=None, nom="Compteur", **k):
    """Un projet dont le VI principal est la boucle de test_face_avant, et dont l'IHM est une vue web."""
    return vue(projet(root, {"Main": boucle()}, nom=nom), modele, fichiers, **k)


def verifie(d):
    """Vérifie le projet : son code, ses erreurs et ses avertissements."""
    code, out = cli("check", d)
    lignes = out.splitlines()
    return code, [x[len("erreur : "):] for x in lignes if x.startswith("erreur : ")], [x[len("avertissement : "):] for x in lignes if x.startswith("avertissement : ")]


def fichiers_de(page):
    """Ce que fl_ihm_page.cpp porte : {adresse: (type MIME, octets)}, dans l'ordre de sa table."""
    donnees = {m.group(1): bytes(int(x) for x in m.group(2).replace("\n", "").split(",") if x)
               for m in re.finditer(r"const unsigned char (kData\d+)\[\] = \{([0-9,\n]*)\n0\};", page)}
    servis = {}
    for adresse, mime, tableau, taille in re.findall(r'\{"([^"]+)", "([^"]+)", (kData\d+), (\d+)\},', page):
        assert len(donnees[tableau]) == int(taille), adresse
        servis[adresse] = (mime, donnees[tableau])
    return servis


def vue_json(d):
    """vue.json, tel que le programme généré le porte."""
    return json.loads(fichiers_de(genere(d, "fl_ihm_page.cpp"))["vue.json"][1].decode("utf-8"))


def ressource(chemin):
    with open(os.path.join(ROOT, *chemin.split("/")), "rb") as f:
        return f.read()


# --- ce que le projet choisit, ce que l'outil génère ------------------------------------------------------------------------

def test_un_projet_choisit_sa_vue(tmp_path):
    """« ihm » de project.json choisit la vue web : le projet se vérifie, et l'outil génère un programme dont la fenêtre
    est celle de la vue — sa taille, sa commande d'arrêt nommée par son nom — sans panel.json. fl_ihm_page.cpp porte les
    fichiers du dossier, puis filaire.js (celui de l'outil, à l'octet près) et vue.json : la fenêtre, et chaque variable
    liée dans l'ordre du VI — une entrée, une entrée et sortie : une commande ; une sortie : un indicateur ; une variable
    locale : ce que le modèle en dit, nommée par son nom ou par son identifiant."""
    d = compteur(tmp_path)
    code, out = cli("check", d)
    assert code == 0 and out.strip() == "Projet « Compteur » : 1 VI, aucune erreur.", out
    code, out = cli("gen", d)
    assert code == 0, out
    principal = genere(d, "main.cpp")
    assert "dont l'IHM « principale » est l'IHM du programme" in principal.splitlines()[0]
    assert "ihm.width = 500;" in principal and "ihm.height = 380;" in principal and 'ihm.stop = "arreter";' in principal
    assert "kPanel" not in principal and "panel.json" not in principal and "closeAtEnd = true" not in principal
    assert 'flrt::Control<double> gain("gain"' in principal and 'flrt::Indicator<double> produit("produit"' in principal
    face = genere(d, "face_Main.cpp")
    assert re.search(r'flrt::Control<[^>]+> \w+\("seuil"', face) and re.search(r'flrt::Indicator<[^>]+> \w+\("memo"', face)
    servis = fichiers_de(genere(d, "fl_ihm_page.cpp"))
    assert list(servis) == BOITES + ["index.html", "filaire.js", "vue.json"]
    assert servis["index.html"] == ("text/html; charset=utf-8", PAGE.encode("utf-8"))
    assert servis["filaire.js"] == ("text/javascript; charset=utf-8", ressource("web/js/filaire.js"))
    for adresse in BOITES:
        assert servis[adresse] == ("text/javascript; charset=utf-8", ressource("web" + adresse[len("filaire"):])), adresse
    assert servis["vue.json"][0] == "application/json; charset=utf-8"
    v = vue_json(d)
    assert {k: x for k, x in v.items() if k != "variables"} == {"format": 1, "project": "Compteur", "vi": "Main", "view": "principale", "title": "Compteur web", "w": 500, "h": 380,
                                                               "start": "sized", "fit": "fixed", "end": "stay", "stop": "arreter"}
    assert [(x["id"], x["name"], x["scope"], x["role"], x["type"], x["shape"]) for x in v["variables"]] == [
        ("gain", "gain", "in", "control", "f64", "n"), ("arreter", "arrêter", "in", "control", "bool", "b"), ("pas", "pas", "in", "control", "i32", "n"),
        ("total", "total", "inout", "control", "i32", "n"), ("produit", "produit", "out", "indicator", "f64", "n"), ("tours", "tours", "out", "indicator", "i32", "n"),
        ("seuil", "seuil", "local", "control", "i32", "n"), ("memo", "mémo", "local", "indicator", "i32", "n")]


def test_la_fenetre_de_la_vue(tmp_path):
    """La fenêtre se règle comme celle d'une face-avant, et se lit de même : ce qu'on n'y connaît pas est écarté, une taille
    tient entre ses bornes, un titre trop long est coupé entre deux caractères ; sans titre, c'est le nom du projet. Une
    variable locale non nommée n'est pas liée ; « favicon.ico », à la racine de la vue, est l'icône que vue.json nomme."""
    long = "é" * 150                                                # 300 octets : coupé à 200, soit cent « é »
    d = compteur(tmp_path, {"format": 1, "window": {"title": long, "w": 12, "h": 99999.4, "start": "fullscreen", "fit": "scale", "end": "close", "inconnu": 1}, "page": "index.html"},
                 {"index.html": PAGE, "favicon.ico": b"\x00\x00\x01\x00"})
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert (v["title"], v["w"], v["h"], v["start"], v["fit"], v["end"], v["icon"]) == ("é" * 100, 80, 10000, "fullscreen", "scale", "close", "favicon.ico")
    assert "stop" not in v and [x["id"] for x in v["variables"]] == ["gain", "arreter", "pas", "total", "produit", "tours"]
    principal = genere(d, "main.cpp")
    assert "ihm.width = 80;" in principal and "ihm.height = 10000;" in principal and "ihm.closeAtEnd = true;" in principal and "ihm.stop" not in principal
    assert "ihm.start = 2;" in principal                              # la fenêtre s'ouvre en plein écran
    # Sans fenêtre dans le modèle : 640 × 480, sous le nom du projet.
    d = compteur(tmp_path, {"page": "index.html"}, nom="Nue")
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    v = vue_json(d)
    assert (v["title"], v["w"], v["h"], v["start"], v["fit"], v["end"]) == ("Nue", 640, 480, "sized", "fixed", "stay") and "icon" not in v


def test_sans_la_cle_rien_ne_change(tmp_path):
    """Sans « ihm » dans project.json, un dossier ihm/ ne change rien à ce que l'outil génère : la face-avant du VI principal
    reste l'IHM du programme si elle le dit. Avec la clé, la vue l'emporte, et les réglages de la face-avant sont ignorés.
    Une IHM que cette version ne connaît pas est une erreur, à la vérification comme à la compilation ; un project.json d'un
    format plus récent, un avertissement. Une bibliothèque n'a pas d'IHM : sa vue ne sert pas, et l'outil le dit."""
    nue = avec_ihm(projet(tmp_path / "a", {"Main": boucle()}, nom="P"), IHM)
    avec = vue(avec_ihm(projet(tmp_path / "b", {"Main": boucle()}, nom="P"), IHM), choisie=False)
    assert cli("gen", nue)[0] == 0 and cli("gen", avec)[0] == 0
    fichiers = sorted(os.listdir(os.path.join(nue, "build", "gen")))
    assert fichiers == sorted(os.listdir(os.path.join(avec, "build", "gen"))) and "fl_ihm_page.cpp" in fichiers
    for f in fichiers:
        assert genere(nue, f) == genere(avec, f), f
    assert octets_de(genere(avec, "main.cpp")) and "ihm.width = 500;" in genere(avec, "main.cpp")       # la zone de la face-avant
    # La clé : la vue web l'emporte sur la face-avant.
    choisit(avec)
    assert verifie(avec) == (0, [], []) and cli("gen", avec)[0] == 0
    principal = genere(avec, "main.cpp")
    assert "kPanel" not in principal and "dont l'IHM « principale »" in principal and "Compteur d'essai" not in principal
    assert list(fichiers_de(genere(avec, "fl_ihm_page.cpp"))) == BOITES + ["index.html", "filaire.js", "vue.json"]
    # Une IHM inconnue.
    choisit(avec, kind="sdl")
    code, erreurs, _ = verifie(avec)
    assert code == 1 and erreurs == ["project.json : l'IHM « sdl » n'est pas connue de cette version de l'outil (« web », l'IHM du projet)."]
    code, out = cli("build", avec)
    assert code == 1 and "l'IHM « sdl » n'est pas connue" in out, out
    # Un format plus récent.
    choisit(avec, fmt=4)
    assert verifie(avec) == (0, [], ["project.json : format plus récent que cette version de l'outil. Ce qu'elle n'y connaît pas est ignoré."])
    # Une bibliothèque.
    choisit(avec)
    with open(os.path.join(avec, "project.json"), encoding="utf-8") as f:
        manifeste = json.load(f)
    manifeste["type"] = "dll"
    with open(os.path.join(avec, "project.json"), "w", encoding="utf-8") as f:
        json.dump(manifeste, f)
    assert "Le projet produit une bibliothèque, qui n'ouvre pas de fenêtre : son IHM « principale » ne sert pas." in verifie(avec)[2]


# --- ce que l'onglet « Erreurs » dit d'une vue ------------------------------------------------------------------------------

REFUS = [
    # (ce qui ne va pas, le modèle, les fichiers, la vue choisie, l'erreur)
    ("le nom de la vue", MODELE, None, "ma vue", "project.json : « ma vue » ne convient pas au nom d'une vue (des lettres sans accent, des chiffres, « - » et « _ », quarante au plus)."),
    ("le dossier absent", MODELE, None, "autre", "L'IHM « autre » : son dossier, ihm/autre, n'existe pas dans le projet."),
    ("le modèle absent", None, None, None, "L'IHM « principale » : son modèle, ihm/principale/vue.ihm.json, n'existe pas ou ne se lit pas."),
    ("un modèle qui n'est pas du JSON", '{"page": ', None, None, "ihm/principale/vue.ihm.json : "),
    ("un modèle qui n'est pas un objet", "[1, 2]", None, None, "ihm/principale/vue.ihm.json : un objet JSON est attendu."),
    ("un format plus récent", {**MODELE, "format": 18}, None, None, "ihm/principale/vue.ihm.json : format plus récent que cette version de l'outil."),
    ("ni éléments ni page", {"format": 1}, None, None,
     "L'IHM « principale » n'a ni éléments ni page : ouvrez-la dans l'éditeur (« IHM », sous le projet) pour la dessiner, ou ajoutez « \"page\": \"index.html\" » à "
     "ihm/principale/vue.ihm.json pour l'écrire à la main."),
    ("une page dans un sous-dossier", {**MODELE, "page": "pages/index.html"}, {"pages/index.html": PAGE}, None,
     "L'IHM « principale » : sa page, « pages/index.html », doit être à la racine de son dossier, ihm/principale — le programme la sert à « / », et ses liens partent de là."),
    ("une page absente", {**MODELE, "page": "accueil.html"}, None, None, "L'IHM « principale » : sa page, ihm/principale/accueil.html, n'existe pas."),
    ("une page dont le nom diffère par une majuscule", MODELE, {"Index.html": PAGE}, None,
     "L'IHM « principale » : sa page, ihm/principale/index.html, n'existe pas ; le dossier contient « Index.html », et les noms se comparent à la lettre près, majuscules comprises."),
    ("un nom de fichier que la page ne peut pas demander", MODELE, {"index.html": PAGE, "images/été 1.png": b"x"}, None,
     "ihm/principale/images/été 1.png : ce nom ne convient pas à un fichier de la vue, que la page demande tel quel. Renommez-le avec des lettres sans accent, des chiffres, « - », « _ » et « . »."),
    ("un rôle inconnu", {**MODELE, "vars": [{"var": "seuil", "role": "bouton"}]}, None, None,
     "ihm/principale/vue.ihm.json : le rôle « bouton » de « seuil » n'est pas connu (« control », une commande, ou « indicator », un indicateur)."),
    ("une variable que le VI n'a pas", {**MODELE, "vars": [{"var": "vitesse"}]}, None, None,
     "L'IHM « principale » lie « vitesse » : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."),
    ("le rôle d'une entrée", {**MODELE, "vars": [{"var": "gain", "role": "indicator"}]}, None, None,
     "L'IHM « principale » donne à « gain » le rôle d'un indicateur (« indicator »), mais c'est une entrée du VI principal « Main » : la page la règle, c'est une commande."),
    ("le rôle d'une sortie", {**MODELE, "vars": [{"var": "produit", "role": "control"}]}, None, None,
     "L'IHM « principale » donne à « produit » le rôle d'une commande (« control »), mais c'est une sortie du VI principal « Main » : le diagramme l'écrit, c'est un indicateur."),
    ("deux rôles pour une variable", {**MODELE, "vars": [{"var": "seuil", "role": "control"}, {"var": "seuil"}, {"var": "mémo"}, {"var": "memo", "role": "control"}]}, None, None,
     "L'IHM « principale » nomme deux fois « mémo », une fois en commande et une fois en indicateur."),
    ("une commande d'arrêt qui n'existe pas", {**MODELE, "window": {"stop": "stop"}}, None, None,
     "La commande d'arrêt de l'IHM « principale » (« stop » : « stop ») : le VI principal « Main » n'a pas de variable « stop » (ni de ce nom, ni de cet identifiant)."),
    ("une commande d'arrêt qui est un indicateur", {**MODELE, "window": {"stop": "tours"}}, None, None,
     "La commande d'arrêt de l'IHM « principale » (« stop » : « tours ») n'est pas une commande booléenne du VI principal « Main »."),
    ("une commande d'arrêt qui n'est pas un booléen", {**MODELE, "window": {"stop": "gain"}}, None, None,
     "La commande d'arrêt de l'IHM « principale » (« stop » : « gain ») n'est pas une commande booléenne du VI principal « Main »."),
]


@pytest.mark.parametrize("quoi,modele,fichiers,nom,erreur", REFUS, ids=[f[0] for f in REFUS])
def test_une_vue_qui_ne_va_pas(tmp_path, quoi, modele, fichiers, nom, erreur):
    """Ce qui empêche de se servir d'une vue est une erreur du projet, dite par la vérification (l'onglet « Erreurs ») avec
    le fichier et ce qu'il faut y changer ; la compilation est refusée, pour la même raison."""
    d = compteur(tmp_path, modele, fichiers)
    if nom:
        choisit(d, nom)
    code, erreurs, _ = verifie(d)
    assert code == 1 and len(erreurs) == 1 and (erreurs[0] == erreur or (erreur.endswith(" : ") and erreurs[0].startswith(erreur))), erreurs
    code, out = cli("build", d)
    assert code == 1 and erreur in out, out


def test_ce_que_la_vue_ecarte(tmp_path):
    """Ce qui n'empêche rien se dit en avertissement : un fichier qui porte le nom d'une adresse du programme, ignoré ; un
    index.html que la page de la vue remplace ; une ligne de « vars » sans variable, une variable nommée deux fois ; une
    page qui ne charge pas filaire.js. Les fichiers cachés, les copies de secours, Thumbs.db et desktop.ini sont ignorés
    sans un mot, comme le modèle lui-même : rien de tout cela n'est servi."""
    modele = {**MODELE, "page": "accueil.html", "vars": [{"var": "seuil", "role": "control"}, {"role": "control"}, "seuil", {"var": "seuil", "role": "control"}]}
    fichiers = {"accueil.html": "<html><body>sans le script</body></html>", "index.html": PAGE, "filaire.js": "// le mien", "vue.json": "{}", "state": "x", "style.css": "p{}",
                ".git/config": "x", ".cache": "x", "accueil.html~": "x", "Thumbs.db": "x", "images/desktop.ini": "x", "images/point.svg": "<svg/>"}
    d = compteur(tmp_path, modele, fichiers)
    code, erreurs, avis = verifie(d)
    assert code == 0 and erreurs == []
    assert sorted(avis) == sorted([
        "ihm/principale/vue.ihm.json : une ligne de « vars » ne nomme pas de variable (« var »). Elle est ignorée.",
        "ihm/principale/vue.ihm.json : une ligne de « vars » ne nomme pas de variable (« var »). Elle est ignorée.",
        "ihm/principale/vue.ihm.json : « vars » nomme deux fois « seuil ». La seconde ligne est ignorée.",
        "ihm/principale/filaire.js : ce nom est celui d'un fichier ou d'une adresse que le programme sert lui-même. Le fichier du dossier est ignoré.",
        "ihm/principale/vue.json : ce nom est celui d'un fichier ou d'une adresse que le programme sert lui-même. Le fichier du dossier est ignoré.",
        "ihm/principale/state : ce nom est celui d'un fichier ou d'une adresse que le programme sert lui-même. Le fichier du dossier est ignoré.",
        "ihm/principale/index.html : le programme sert « accueil.html », la page de la vue, à cette adresse. Ce fichier-ci n'est pas servi.",
        "ihm/principale/accueil.html ne charge pas filaire.js (<script src=\"filaire.js\"></script>) : le programme attendrait en vain que sa page se présente, et s'arrêterait au bout d'une minute.",
    ])
    assert cli("gen", d)[0] == 0
    servis = fichiers_de(genere(d, "fl_ihm_page.cpp"))
    # La page de la vue est d'abord servie à « / », sous le nom index.html ; puis les fichiers, dans l'ordre de leur chemin.
    assert list(servis) == BOITES + ["index.html", "accueil.html", "images/point.svg", "style.css", "filaire.js", "vue.json"]
    assert servis["index.html"] == servis["accueil.html"] == ("text/html; charset=utf-8", b"<html><body>sans le script</body></html>")
    assert servis["images/point.svg"] == ("image/svg+xml", b"<svg/>") and servis["style.css"] == ("text/css; charset=utf-8", b"p{}")
    assert servis["filaire.js"][1] == ressource("web/js/filaire.js") and json.loads(servis["vue.json"][1])["view"] == "principale"


def test_une_vue_trop_lourde(tmp_path):
    """Le programme emporte les fichiers de sa vue : au-delà de huit mégaoctets, la compilation deviendrait trop longue, et
    l'outil le refuse en disant ce qu'ils pèsent."""
    d = compteur(tmp_path, MODELE, {"index.html": PAGE, "film.bin": b"\0" * (8 * 1024 * 1024)})
    code, erreurs, _ = verifie(d)
    assert code == 1 and erreurs == ["Les fichiers de l'IHM « principale » pèsent 8,0 Mo : le programme les emporte, et sa compilation devient trop longue au-delà de 8,0 Mo."]
    os.remove(os.path.join(d, "ihm", "principale", "film.bin"))
    assert verifie(d) == (0, [], [])


# --- les liaisons ---------------------------------------------------------------------------------------------------------

COULEUR = {"e": [["Rouge", 0], ["Vert", 5], ["Bleu", -2]]}
POINT = {"o": [["f1", "x", "n"], ["f2", "y", "n"]]}
FORMES = {"bool": "b", "i8": "n", "u8": "n", "i16": "n", "u16": "n", "i32": "n", "u32": "n", "i64": "g", "u64": "g", "f32": "n", "f64": "n", "string": "s", "c64": "c", "mat": "m",
          "f64[]": {"t": "n"}, "string[]": {"t": "s"}, "i32[][]": {"t": {"t": "n"}}, "bool[]": {"t": "b"}, "dict<string,f64>": {"d": "n"}, "dict<i32,string>": {"d": "s"},
          "Couleur": COULEUR, "Point": POINT,
          "Relevé": {"o": [["f1", "voie", "s"], ["f7", "où", POINT], ["f3", "couleur", COULEUR], ["f4", "points", {"t": "n"}], ["f5", "matrice", "m"], ["f6", "notes", {"d": "n"}]]},
          "Point[]": {"t": POINT}, "Couleur[]": {"t": COULEUR}}


def test_la_forme_des_valeurs(tmp_path):
    """vue.json dit de chaque variable liée son type et la forme de ses valeurs, par laquelle filaire.js les rend à la
    page : un booléen, un nombre, un entier de 64 bits, un texte, un complexe, une matrice, un tableau, un dictionnaire ;
    une énumération avec ses valeurs, un cluster avec ses champs (leur identifiant, leur nom, leur forme), une image, un son."""
    noeuds, fils, variables = echo()
    variables += [var("im", "photo", "image", "out"), var("so", "note", "sound", "out")]
    d = vue(projet(tmp_path, {"Main": (noeuds, fils, variables)}, types=TYPES), {"page": "index.html"})
    code, erreurs, _ = verifie(d)
    assert code == 0 and erreurs == []
    assert cli("gen", d)[0] == 0
    v = {x["id"]: x for x in vue_json(d)["variables"]}
    assert len(v) == 2 * len(ECHOS) + 2
    for nom, typ, _, _ in ECHOS:
        assert (v["a" + nom]["role"], v["a" + nom]["type"], v["a" + nom]["shape"]) == ("control", typ, FORMES[typ]), nom
        assert (v["s" + nom]["role"], v["s" + nom]["type"], v["s" + nom]["shape"]) == ("indicator", typ, FORMES[typ]), nom
    assert (v["im"]["type"], v["im"]["shape"], v["so"]["type"], v["so"]["shape"]) == ("image", "i", "sound", "a")


def test_le_code_genere_est_sans_remarque(tmp_path):
    """Ce que l'outil génère pour une vue — le point d'entrée, la variante du VI principal, les fichiers de la vue — se
    compile sans un avertissement, avec g++ et clang++, et résiste aux macros de <windows.h> : pour chaque type de
    variable, et pour l'exemple."""
    noeuds, fils, variables = echo()
    d = vue(projet(tmp_path, {"Main": (noeuds, fils, variables)}, types=TYPES, nom="Types"), {"page": "index.html"},
            {"index.html": PAGE, "donnees.bin": bytes(range(256)) * 4, "images/point.svg": "<svg/>"})
    assert cli("gen", d)[0] == 0
    strict(d, only=("main.cpp", "face_Main.cpp", "fl_ihm_page.cpp"))
    exemple = str(tmp_path / "DemoVueWeb")
    shutil.copytree(EXEMPLE, exemple)
    assert cli("gen", exemple)[0] == 0
    strict(exemple, only=("main.cpp", "face_Main.cpp", "fl_ihm_page.cpp"))


def test_ce_qui_ne_se_lie_pas(tmp_path):
    """Une variable dont le type n'a pas d'élément sur une IHM (une file d'attente) ne se lie pas à une vue. Une variable
    globale du projet, elle, s'y lie depuis que les globales vont sur une IHM (tests/test_globales_ihm.py) — que le VI
    principal s'en serve ou non, qu'on la nomme par son nom ou par son identifiant —, mais sous un seul rôle ; et elle
    n'est la commande d'arrêt que liée en commande. Une entrée d'un type sans élément reste hors de la vue, sans un mot :
    le diagramme s'en sert comme avant."""
    noeuds, fils, variables, _ = boucle()
    noeuds += [rd("rg", "g1", 640, 40), wr("wg", "m1", 800, 40), rd("rq", "ref", 640, 120)]
    fils += [wire(90, ("rg", "out"), ("wg", "in"))]
    variables += [var("m1", "copie", "f64", "local", 0), var("file", "file", "queue<f64>", "local"), var("ref", "référence", "queue<i32>", "in")]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables)}, nom="Liens")
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "variables": [{"id": "g1", "name": "limite", "type": "f64", "default": 1}, {"id": "g2", "name": "ailleurs", "type": "i32"}]}, f)
    vue(d, {"page": "index.html", "window": {"stop": "limite"}, "vars": [{"var": "copie"}, {"var": "file"}, {"var": "limite"}, {"var": "g1", "role": "control"}, {"var": "ailleurs"}]})
    code, erreurs, _ = verifie(d)
    assert code == 1 and erreurs == [
        "L'IHM « principale » lie « file » (file d'attente de flottants (DBL)) : ce type ne se montre pas sur une IHM.",
        "L'IHM « principale » nomme deux fois « limite », une fois en commande et une fois en indicateur.",
        "La commande d'arrêt de l'IHM « principale » (« stop » : « limite ») n'est pas une commande booléenne de la vue : une variable globale se lie en commande par un élément, "
        "ou par « vars ».",
    ], erreurs
    vue(d, {"page": "index.html", "vars": [{"var": "copie"}, {"var": "m1"}, {"var": "limite"}, {"var": "g1"}, {"var": "g2", "role": "control"}]})
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0                # la même variable, par son nom et par son identifiant
    liees = [(x["id"], x["scope"], x["role"]) for x in vue_json(d)["variables"]]
    assert liees[-3:] == [("m1", "local", "indicator"), ("g1", "global", "indicator"), ("g2", "global", "control")], liees
    assert "ref" not in [x[0] for x in liees] and "file" not in [x[0] for x in liees]


# --- le programme -----------------------------------------------------------------------------------------------------------

POINT_PNG = bytes([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 1, 0, 0, 0, 1, 8, 6, 0, 0, 0, 31, 21, 196, 137, 0, 0, 0, 13, 73, 68, 65, 84, 120, 156, 99,
                   248, 207, 192, 240, 31, 0, 5, 0, 1, 255, 137, 153, 61, 29, 0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130])


def test_le_programme_sert_sa_vue(tmp_path, lance):
    """Le programme compilé sert sa vue à sa fenêtre : la page à « / », ses fichiers à leur chemin (un sous-dossier, un
    fichier binaire, à l'octet près, avec le type de leur extension), filaire.js et vue.json ; le modèle n'est pas servi,
    panel.json non plus. Il attend que sa page se présente, puis vit comme un programme dont la face-avant est l'IHM : ses
    valeurs se lisent, une commande se règle — une variable locale liée en commande aussi —, un indicateur se refuse. La
    fenêtre fermée met la commande d'arrêt à vrai : le diagramme finit de lui-même, et le programme écrit ses sorties."""
    d = compteur(tmp_path, MODELE, {"index.html": PAGE, "css/style.css": "p { color: #18222e; }\n", "images/point.png": POINT_PNG, "donnees.bin": bytes(range(256))})
    construit(d)
    i = lance(programme(d), "--gain=3", env=VITE, bonjour=False)
    assert i.brut("GET", "/") == (200, "text/html; charset=utf-8", PAGE.encode("utf-8"))
    assert i.brut("GET", "/index.html") == (200, "text/html; charset=utf-8", PAGE.encode("utf-8"))
    assert i.brut("GET", "/css/style.css") == (200, "text/css; charset=utf-8", b"p { color: #18222e; }\n")
    assert i.brut("GET", "/images/point.png") == (200, "image/png", POINT_PNG)
    assert i.brut("GET", "/donnees.bin") == (200, "application/octet-stream", bytes(range(256)))
    assert i.brut("GET", "/filaire.js") == (200, "text/javascript; charset=utf-8", ressource("web/js/filaire.js"))
    code, mime, corps = i.brut("GET", "/vue.json")
    assert (code, mime) == (200, "application/json; charset=utf-8") and json.loads(corps) == vue_json(d)
    for absent in ("/vue.ihm.json", "/panel.json", "/js/ihm.js", "/style.css", "/images/", "/images/../index.html"):
        assert i.brut("GET", absent)[0] == 404, absent
    # Le diagramme attend sa page.
    time.sleep(0.3)
    assert i.etat(0, page="")["values"]["tours"] == 0
    assert i.bonjour("p1") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    # « mémo » est écrite dans le même tour que « tours » : lue entre les deux, elle a un tour de retard.
    assert i.valeurs["gain"] == 3 and i.valeurs["seuil"] == 1000000 and abs(i.valeurs["memo"] - i.valeurs["tours"]) <= 1 and i.dernier["done"] is False
    assert i.regle("gain", 0.5)[1]["ok"] is True
    i.attend(lambda p: p.valeurs["produit"] % 0.5 == 0 and p.valeurs["produit"] != 0 and p.valeurs["produit"] < p.valeurs["tours"])
    assert i.regle("seuil", 2000000)[1]["ok"] is True and i.etat(0)["values"]["seuil"] == 2000000
    refus = i.regle("memo", 1)[1]
    assert refus["ok"] is False and "indicateur" in refus["error"]
    assert i.regle("produit", 1)[1]["ok"] is False and i.regle("inconnue", 1)[1]["ok"] is False
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    assert len(i.sorties) == 3 and i.sorties[0].startswith("produit = ") and i.sorties[1].startswith("tours = ") and i.sorties[2].startswith("total = "), i.sorties


def test_la_fin_du_diagramme(tmp_path, lance):
    """Le diagramme fini, la fenêtre reste sur ses dernières valeurs, ou se ferme si la vue le demande (« end » : « close »).
    Sans commande d'arrêt, fermer la fenêtre arrête le programme sur-le-champ : il n'écrit pas ses sorties."""
    reste = compteur(tmp_path / "a", {"page": "index.html", "vars": [{"var": "seuil", "role": "control"}]}, nom="Reste")
    ferme = compteur(tmp_path / "b", {"page": "index.html", "window": {"end": "close"}, "vars": [{"var": "seuil", "role": "control"}]}, nom="Ferme")
    construit(reste)
    construit(ferme)
    # « seuil » est une variable locale : sa commande existe une fois le diagramme parti.
    i = lance(programme(reste), env=VITE)
    i.attend(lambda p: "seuil" in p.valeurs)
    assert i.regle("seuil", 5)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.code == 0 and "closing" not in i.dernier and i.valeurs["tours"] >= 5 and i.tourne(0.5)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0 and i.sorties[1].startswith("tours = ")
    i = lance(programme(ferme), env=VITE)
    i.attend(lambda p: "seuil" in p.valeurs)
    assert i.regle("seuil", 5)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    # La fenêtre fermée en pleine boucle, sans commande d'arrêt.
    i = lance(programme(reste), env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == []


def test_sans_ihm_et_face_avant(tmp_path):
    """« --sans-ihm » : le même projet est un programme de console, sans fenêtre ni page. « --face Main » : le VI principal
    s'exécute seul depuis sa face-avant, comme celui de tout projet — la face-avant reste pour le labo."""
    d = compteur(tmp_path)
    construit(d, "--sans-ihm")
    assert not os.path.exists(os.path.join(d, "build", "gen", "fl_ihm_page.cpp")) and "ihm" not in genere(d, "main.cpp")
    code, out = cli("run", d, "--sans-ihm", "--", "--arreter=true", "--gain=4")
    assert code == 0 and program_output(out) == ["produit = 0", "tours = 1", "total = 101"], out
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    assert "vue web" not in genere(d, "main.cpp") and "fl_ihm_page.cpp" not in os.listdir(os.path.join(d, "build", "gen"))


def test_la_page_change_le_programme_suit(tmp_path, lance):
    """La vue entre dans le programme à la compilation : une page modifiée, un fichier ajouté, un autre retiré, et le
    programme recompilé sert la vue telle qu'elle est."""
    d = compteur(tmp_path, MODELE, {"index.html": PAGE, "ancien.css": "a{}"})
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.brut("GET", "/")[2] == PAGE.encode("utf-8") and i.brut("GET", "/ancien.css")[0] == 200 and i.brut("GET", "/nouveau.css")[0] == 404
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    autre = PAGE.replace("vue</p>", "vue changée</p>")
    vue(d, MODELE, {"index.html": autre, "nouveau.css": "b{}"})
    os.remove(os.path.join(d, "ihm", "principale", "ancien.css"))
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.brut("GET", "/")[2] == autre.encode("utf-8") and i.brut("GET", "/ancien.css")[0] == 404 and i.brut("GET", "/nouveau.css")[2] == b"b{}"
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0


# --- l'outil ----------------------------------------------------------------------------------------------------------------

def lit(d, *chemin):
    with open(os.path.join(d, *chemin), encoding="utf-8") as f:
        return f.read()


def etat_de(srv, nom):
    return next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == nom)


def test_l_outil_choisit_l_ihm(tmp_path):
    """/api/project/ihm choisit l'IHM du programme. « web » : project.json nomme la vue et passe au format 2 ; la première
    fois, le dossier de la vue est créé avec le modèle de départ de l'outil — une vue dessinée, encore vide —, et la réponse
    le dit ; ensuite, rien n'y est touché. « panel » : la clé s'en va, le manifeste revient au format 1, et la face-avant du VI principal se dit
    l'IHM du programme, avec sa zone d'office ; « none » : elle ne le dit plus, ses réglages restent. L'état du workspace
    dit l'IHM de chaque projet. Les fichiers de la vue restent sur le disque."""
    ws = tmp_path / "ws"
    d = projet(ws, {"Main": boucle()}, nom="Banc")
    with Server(workspace=str(ws)) as srv:
        assert (etat_de(srv, "Banc")["ihm"], "view" in etat_de(srv, "Banc")) == ("none", False)
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "web"}) == (200, {"ok": True, "rewritten": False, "created": "ihm/principale"})
        manifeste = json.loads(lit(d, "project.json"))
        assert manifeste == {"format": 2, "name": "Banc", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
        assert list(manifeste) == ["format", "name", "type", "main", "ihm"]
        assert os.listdir(os.path.join(d, "ihm", "principale")) == ["vue.ihm.json"]                  # une vue dessinée : pas de page à écrire
        assert lit(d, "ihm", "principale", "vue.ihm.json").encode("utf-8") == ressource("resources/vue/vue.ihm.json")
        assert json.loads(ressource("resources/vue/vue.ihm.json")) == {"format": 2, "window": {"w": 640, "h": 480, "fit": "scale"}, "items": []}
        assert (etat_de(srv, "Banc")["ihm"], etat_de(srv, "Banc")["view"]) == ("web", "principale")
        assert verifie(d) == (0, [], [])                                          # la vue de départ, vide : rien à redire
        # Une seconde fois : rien n'est recréé, rien n'est écrasé.
        modele = json.dumps({"format": 2, "items": [{"id": "titre", "kind": "label", "x": 20, "y": 20, "text": "Banc"}]})
        for f, texte in (("vue.ihm.json", modele), ("index.html", PAGE)):
            with open(os.path.join(d, "ihm", "principale", f), "w", encoding="utf-8") as cible:
                cible.write(texte)
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
        assert lit(d, "ihm", "principale", "vue.ihm.json") == modele and lit(d, "ihm", "principale", "index.html") == PAGE
        # La face-avant du VI principal.
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "panel"}) == (200, {"ok": True, "rewritten": True})
        assert json.loads(lit(d, "project.json")) == {"format": 1, "name": "Banc", "type": "exe", "main": "Main"}
        assert json.loads(lit(d, "Main.vi.json"))["panel"]["ihm"] == {"on": True, "zone": {"x": 0, "y": 0, "w": 640, "h": 480}}
        assert etat_de(srv, "Banc")["ihm"] == "panel" and "view" not in etat_de(srv, "Banc")
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "panel"}) == (200, {"ok": True, "rewritten": False})
        # Aucune.
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "none"}) == (200, {"ok": True, "rewritten": True})
        assert json.loads(lit(d, "Main.vi.json"))["panel"]["ihm"] == {"on": False, "zone": {"x": 0, "y": 0, "w": 640, "h": 480}}
        assert etat_de(srv, "Banc")["ihm"] == "none" and lit(d, "ihm", "principale", "index.html") == PAGE
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "none"}) == (200, {"ok": True, "rewritten": False})
        # De « web » à « none » : la face-avant, qui se disait l'IHM, ne le dit plus.
        avec_ihm(d, IHM)
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
        assert json.loads(lit(d, "Main.vi.json"))["panel"]["ihm"]["on"] is True and etat_de(srv, "Banc")["ihm"] == "web"
        assert srv.post("/api/project/ihm", {"project": "Banc", "kind": "none"}) == (200, {"ok": True, "rewritten": True})
        ihm = json.loads(lit(d, "Main.vi.json"))["panel"]["ihm"]
        assert ihm["on"] is False and ihm["title"] == "Compteur d'essai" and ihm["stop"] == "arreter" and "ihm" not in json.loads(lit(d, "project.json"))
        # Ce qui se refuse.
        code, res = srv.post("/api/project/ihm", {"project": "Banc", "kind": "sdl"})
        assert code == 400 and res["error"] == "IHM inconnue : « sdl » (none, panel ou web)."
        assert srv.post("/api/project/ihm", {"project": "Absent", "kind": "web"})[0] == 400
        assert srv.post("/api/project/ihm", {"project": "../Banc", "kind": "web"})[0] == 400


def test_la_vue_que_le_projet_a_deja(tmp_path):
    """Choisir la vue web ne touche pas à ce que le projet contient : un dossier ihm/principale où l'on a déjà écrit une
    page reçoit un modèle qui la nomme — la vue reste écrite à la main —, et garde sa page ; un projet dont le dossier ihm/ contient une seule vue, sous un autre nom,
    la retrouve. Dupliqué, un projet emporte sa vue."""
    ws = tmp_path / "ws"
    a = projet(ws, {"Main": boucle()}, nom="A")
    os.makedirs(os.path.join(a, "ihm", "principale"))
    with open(os.path.join(a, "ihm", "principale", "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE)
    b = vue(projet(ws, {"Main": boucle()}, nom="B"), nom="atelier", choisie=False)
    with Server(workspace=str(ws)) as srv:
        assert srv.post("/api/project/ihm", {"project": "A", "kind": "web"}) == (200, {"ok": True, "rewritten": False, "created": "ihm/principale"})
        assert lit(a, "ihm", "principale", "index.html") == PAGE
        assert lit(a, "ihm", "principale", "vue.ihm.json") == '{\n  "format": 1,\n  "window": {"w": 640, "h": 480},\n  "page": "index.html"\n}\n'
        assert verifie(a) == (0, [], [])
        assert srv.post("/api/project/ihm", {"project": "B", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
        assert json.loads(lit(b, "project.json"))["ihm"] == {"kind": "web", "view": "atelier"} and os.listdir(os.path.join(b, "ihm")) == ["atelier"]
        assert etat_de(srv, "B")["view"] == "atelier"
        assert srv.post("/api/project/duplicate", {"project": "B", "newName": "C"})[0] == 200
        c = os.path.join(str(ws), "C")
        assert (etat_de(srv, "C")["ihm"], etat_de(srv, "C")["view"]) == ("web", "atelier") and lit(c, "ihm", "atelier", "index.html") == PAGE
        assert verifie(c) == (0, [], [])


def test_ouvrir_le_dossier_de_la_vue(tmp_path):
    """/api/reveal montre le dossier de la vue web dans l'explorateur de fichiers (« view »), comme il montre celui du projet ;
    un projet sans vue web n'en a pas, et rien n'est créé pour lui."""
    ws = tmp_path / "ws"
    d = compteur(ws, nom="Banc")
    projet(ws, {"Main": boucle()}, nom="Sans")
    note = tmp_path / "ouvert.txt"
    ouvreur = tmp_path / "ouvre.sh"
    ouvreur.write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> "{note}"\n')
    ouvreur.chmod(0o755)
    with Server(workspace=str(ws), opener=str(ouvreur)) as srv:
        dossier = os.path.join(d, "ihm", "principale")
        assert srv.post("/api/reveal", {"what": "view", "project": "Banc"}) == (200, {"ok": True, "path": dossier})
        limite = time.time() + 5
        while not note.exists() and time.time() < limite:
            time.sleep(0.05)
        assert note.read_text().splitlines() == [dossier]
        code, res = srv.post("/api/reveal", {"what": "view", "project": "Sans"})
        assert code == 404 and res["error"] == "Le projet « Sans » n'a pas d'IHM à lui." and not os.path.exists(os.path.join(str(ws), "Sans", "ihm"))
        assert srv.post("/api/reveal", {"what": "view", "project": "Absent"})[0] == 404


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoVueWeb, le banc de mesure dont l'IHM est une page écrite à la main. Le projet se vérifie sans une remarque ; son
    programme sert la page, sa feuille de style et son script. Une boîte demande le nom de l'opérateur ; la tension suit la
    consigne et le voyant la tolérance, réglées pendant la boucle ; « Relever » ajoute la tension aux relevés ; les trois
    variables locales que le modèle nomme se lisent ; « Arrêter » finit la boucle, le message de fin compte les relevés,
    puis la fenêtre se ferme. La fenêtre fermée en pleine boucle : la commande d'arrêt, et le programme finit de lui-même."""
    d = str(tmp_path / "DemoVueWeb")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json"))["ihm"] == {"kind": "web", "view": "principale"} and "ihm" not in json.loads(lit(d, "Main.vi.json")).get("panel", {})
    construit(d)
    exe = programme(d)
    pres = lambda x, consigne: abs(x - consigne) <= 0.1501            # la tension : la consigne, à 0,15 V près
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})   # un bouton armé, comme le dit la page
    i = lance(exe, env=VITE, bonjour=False)
    for f in ("index.html", "banc.css", "banc.js"):
        assert i.brut("GET", "/" + f)[2] == ressource("examples/DemoVueWeb/ihm/principale/" + f), f
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["end"], v["stop"]) == ("DemoVueWeb", 820, 500, "close", "v4")
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("consigne", "control"), ("tolérance", "control"), ("relever", "control"), ("arrêter", "control"), ("tension", "indicator"), ("dans la tolérance", "indicator"),
        ("relevés", "indicator"), ("opérateur", "indicator"), ("évolution", "indicator"), ("écart", "indicator"), ("tours", "indicator")]
    assert i.bonjour("p1", traced={"v9": 300}) == (200, OUI)
    b = i.boite()
    assert (b["kind"], b["title"], b["text"], b["value"], b["buttons"], b["cancel"]) == ("input", "Banc de mesure", "Nom de l'opérateur", "anonyme", ["Valider", "Annuler"], True)
    assert i.repond(b["id"], 0, "Zoé") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v11", 0) >= 3)
    assert i.valeurs["v8"] == "Zoé" and pres(i.valeurs["v5"], 5) and i.valeurs["v7"] == [] and abs(i.valeurs["v10"]) <= 0.1501
    assert i.dernier["trails"]["v9"]["p"] or i.etat(0)["trails"]["v9"]["p"]                     # la courbe : chaque écriture de « évolution »
    assert i.regle("v1", 8)[1]["ok"] is True and i.regle("v2", 1)[1]["ok"] is True
    i.attend(lambda p: pres(p.valeurs["v5"], 8) and p.valeurs["v6"] is True)
    for n in (1, 2):
        assert appuie(i, "v3")[1]["ok"] is True
        i.attend(lambda p: len(p.valeurs["v7"]) == n)
    assert appuie(i, "v4")[1]["ok"] is True
    b = i.attend(lambda p: p.dernier.get("dialog", {}).get("kind") == "message").dernier["dialog"]
    assert (b["title"], b["text"], b["buttons"]) == ("Banc de mesure", "Essai terminé : 2 relevé(s), opérateur « Zoé ».", ["OK"])
    assert i.repond(b["id"], 0) == (200, OUI)
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Zoé" and len(i.sorties) == 4, i.sorties
    # La fenêtre fermée en pleine boucle.
    i = lance(exe, env=VITE)
    assert i.repond(i.boite()["id"], 0, "Léa") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v11", 0) >= 3)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Léa" and i.sorties[3] == "relevés = []", i.sorties


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'outil l'écrirait : son VI, enregistré tel quel, ne change pas d'un octet ; son project.json,
    quand on choisit à nouveau la vue web, non plus ; son modèle et ses fichiers ne sont pas touchés."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueWeb")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json", "ihm/principale/index.html")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueWeb", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        assert srv.post("/api/project/ihm", {"project": "DemoVueWeb", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    assert json.loads(avant["Main.vi.json"])["format"] == 42


# --- le nom que lit l'utilisateur ------------------------------------------------------------------------------------------------

LUS = ("web/*.html", "web/js/*.js", "src/*.cpp", "src/*.h", "resources/*.cpp", "resources/*.h", "resources/*.json", "resources/vue/*", "examples/*/*.json", "README.md")
RESTENT = ("la vue web, que vous avez décrite", "la vue web et son éditeur visuel", "la vue web du système")   # le mode d'emploi : ce qu'il demandait, et Edge


def test_le_nom_que_lit_l_utilisateur():
    """L'IHM qu'un projet a à lui s'appelle « IHM » partout où l'utilisateur lit : l'éditeur, l'aide, ce que disent l'outil et le
    runtime, les exemples, le mode d'emploi. Le code la nomme encore « vue », ses commentaires aussi ; et l'ancien nom reste
    un mot de recherche, pour qui le tape encore."""
    restes = []
    for motif in LUS:
        chemins = sorted(glob.glob(os.path.join(ROOT, *motif.split("/"))))
        assert chemins, motif
        for chemin in chemins:
            if os.path.basename(chemin) == "embedded_assets.cpp": continue   # les mêmes textes, comprimés ou non
            code = chemin.endswith((".js", ".cpp", ".h"))
            texte = open(chemin, encoding="utf-8").read()
            if chemin.endswith(".html"): texte = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), texte, flags=re.S)
            for n, ligne in enumerate(texte.split("\n"), 1):
                if re.search(r"""\b(keywords|words)"?: ['"]""", ligne): continue
                if code: ligne = re.sub(r"(^|\s)(//|\*|/\*).*", "", ligne)
                for g in RESTENT: ligne = ligne.replace(g, "")
                if m := re.search(r"vues?\s+web", ligne, re.I): restes.append(f"{os.path.relpath(chemin, ROOT)}:{n} : {ligne[max(0, m.start() - 60):m.end() + 30].strip()}")
    assert restes == [], "\n".join(restes)
