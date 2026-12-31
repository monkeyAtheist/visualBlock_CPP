"""Les éléments d'IHM que l'utilisateur garde (src/ownelements.cpp) : un fichier chacun, dans le dossier « .elements » du
workspace. Ce que l'outil y écrit, ce qu'il en écarte, ce qu'il refuse, et ce qu'il fait d'un fichier abîmé ou venu d'ailleurs.
Ce que l'éditeur en calcule sans la page (web/js/ownmodel.js) — garder un groupe, le poser, l'étirer, le reprendre — est
essayé par tests/elements_personnels.test.mjs et tests/hasard_elements_personnels.mjs, sous Node ; et ce qu'un programme reçoit
d'un élément posé.

    python3 -m pytest tests/test_elements_personnels.py
"""
import base64
import glob
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_core import cli
from test_evenements import STOP
from test_face_avant import genere, projet
from test_ihm import avec_ihm, panel_de
from test_variables import var
from test_vue_web import lit, verifie, vue, vue_json

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + bytes(40)).decode()
VOIE = {
    "format": "filaire-element", "name": "Voie de mesure", "what": "Un afficheur et son voyant", "w": 240, "h": 120,
    "values": [{"id": "debit", "name": "Débit", "type": "f64", "role": "indicator"}, {"id": "alarme", "name": "Alarme", "type": "bool", "role": "indicator"}],
    "items": [
        {"id": "afficheur1", "kind": "field", "var": "debit", "role": "indicator", "x": 10, "y": 10, "w": 150, "design": "soft"},
        {"id": "voyant1", "kind": "led", "var": "alarme", "role": "indicator", "x": 10, "y": 70},
    ],
}


@pytest.fixture(scope="module")
def srv():
    with Server() as s:
        yield s


@pytest.fixture(autouse=True)
def vide(srv):
    """Chaque essai part d'un workspace qui n'a aucun élément."""
    shutil.rmtree(dossier(srv), ignore_errors=True)


def dossier(srv):
    return os.path.join(srv.workspace, ".elements")


def fichier(srv, nom):
    return os.path.join(dossier(srv), nom + ".json")


def lus(srv):
    code, rep = srv.get("/api/own")
    assert code == 200, rep
    return rep


def noms(srv):
    return [e["name"] for e in lus(srv)["elements"]]


def garde(srv, element, ancien="", empreinte=""):
    return srv.post("/api/own/save", {"element": element, "was": ancien, "digest": empreinte})


def garde_bien(srv, element, ancien="", empreinte=""):
    code, rep = garde(srv, element, ancien, empreinte)
    assert code == 200, rep
    return rep


def test_garder_relire_renommer_retirer(srv):
    vide = lus(srv)
    assert (vide["elements"], vide["problems"], vide["dir"]) == ([], [], dossier(srv))
    assert not os.path.exists(dossier(srv))                              # rien n'est écrit tant qu'on ne garde rien
    fait = garde_bien(srv, VOIE)
    assert fait["element"] == {**VOIE, "view": 2}
    with open(fichier(srv, "Voie de mesure"), encoding="utf-8") as f:
        texte = f.read()
    assert json.loads(texte) == fait["element"]
    assert texte.count("\n") == 16 and '\n    {"id": "voyant1"' in texte     # une valeur, une pièce par ligne
    # La liste dit tout, et l'empreinte à rendre pour l'enregistrer.
    assert lus(srv)["elements"] == [{**fait["element"], "digest": fait["digest"]}]
    code, seul = srv.get("/api/own/element?name=Voie%20de%20mesure")
    assert (code, seul) == (200, fait)
    # Renommé, son fichier prend le nouveau nom.
    renomme = garde_bien(srv, {**VOIE, "name": "Voie"}, "Voie de mesure", fait["digest"])
    assert noms(srv) == ["Voie"] and os.listdir(dossier(srv)) == ["Voie.json"]
    # À la casse près, c'est le même nom : il se renomme encore, et un autre ne peut pas le prendre.
    garde_bien(srv, {**VOIE, "name": "voie"}, "Voie", renomme["digest"])
    assert os.listdir(dossier(srv)) == ["voie.json"]
    for nom in ("voie", "VOIE"):
        code, rep = garde(srv, {**VOIE, "name": nom})
        assert code == 400 and "vous avez déjà un élément « voie »" in rep["error"]
    garde_bien(srv, {**VOIE, "name": "Autre"})
    code, rep = garde(srv, {**VOIE, "name": "Voie"}, "Autre")
    assert code == 400 and "vous avez déjà un élément « voie »" in rep["error"]
    # Retiré, son fichier va dans la corbeille du workspace.
    assert srv.post("/api/own/delete", {"name": "voie"})[0] == 200
    assert noms(srv) == ["Autre"]
    assert len(glob.glob(os.path.join(srv.workspace, ".corbeille", "élément voie (*).json"))) == 1
    for name in ("voie", "../Autre", ""):
        code, rep = srv.post("/api/own/delete", {"name": name})
        assert code == 400 and "n'est plus dans vos éléments" in rep["error"]
        assert srv.get(f"/api/own/element?name={name}")[0] == 400


def test_ce_qui_le_designe(srv):
    """Sa clé le suit quand il change de nom : c'est à elle qu'un élément posé retrouve son modèle. Un fichier écrit à la main peut
    ne pas en avoir ; celle qui n'est pas un nom est écartée."""
    fait = garde_bien(srv, {**VOIE, "key": "k7fq0z2m"})
    assert fait["element"] == {**VOIE, "view": 2, "key": "k7fq0z2m"} and lus(srv)["elements"][0]["key"] == "k7fq0z2m"
    assert garde_bien(srv, {**fait["element"], "name": "Voie"}, "Voie de mesure", fait["digest"])["element"]["key"] == "k7fq0z2m"
    for key in ("", "deux mots", 12, None):
        assert "key" not in garde_bien(srv, {**VOIE, "name": "Voie", "key": key}, "Voie")["element"]


def test_ce_qui_n_est_qu_a_son_projet_n_y_entre_pas(srv):
    """L'écran, les VI de rappel, une variable qui n'est pas l'une de ses valeurs ; une image que rien ne montre."""
    pieces = [
        {"id": "b", "kind": "button", "var": "v12", "role": "control", "x": 0, "y": 0, "screen": "reglages", "on": "Au clic", "onClick": "Au clic", "text": "Partir"},
        {"id": "g", "kind": "chart", "var": "debit", "role": "indicator", "more": ["alarme", "v3"], "x": 0, "y": 50},
        {"id": "h", "kind": "chart", "var": "debit", "role": "indicator", "more": ["v3"], "x": 0, "y": 50, "piece": "courbe1", "from": {"items": []}, "links": {}, "images": {}},
        {"id": "i", "kind": "image", "src": "img/logo.png", "x": 0, "y": 0, "w": 40, "h": 40},
    ]
    fait = garde_bien(srv, {**VOIE, "items": pieces, "images": {"img/logo.png": PNG, "autre.png": PNG}})["element"]
    assert fait["items"] == [
        {"id": "b", "kind": "button", "role": "control", "x": 0, "y": 0, "text": "Partir"},
        {"id": "g", "kind": "chart", "var": "debit", "role": "indicator", "x": 0, "y": 50, "more": ["alarme"]},
        {"id": "h", "kind": "chart", "var": "debit", "role": "indicator", "x": 0, "y": 50},
        {"id": "i", "kind": "image", "x": 0, "y": 0, "w": 40, "h": 40, "src": "img/logo.png"},
    ]
    assert fait["images"] == {"img/logo.png": PNG}
    # La liste n'en dit que le poids ; l'élément seul la rend entière.
    assert lus(srv)["elements"][0]["images"] == {"img/logo.png": 48}
    assert srv.get("/api/own/element?name=Voie%20de%20mesure")[1]["element"]["images"] == {"img/logo.png": PNG}


def test_le_format_de_vue_qu_il_demande(srv):
    """Celui que prendrait une vue faite de ces éléments : une version de l'outil qui ne les connaît pas tous le dit."""
    for kind, format_ in (("label", 2), ("gauge", 4), ("panel", 5), ("shape", 14), ("web", 15)):
        assert garde_bien(srv, {**VOIE, "name": kind, "items": [{"id": "e1", "kind": kind, "x": 0, "y": 0}]})["element"]["view"] == format_
    code, rep = garde(srv, {**VOIE, "view": 99})
    assert code == 400 and "version plus récente de Filaire" in rep["error"]


@pytest.mark.parametrize("change, dit", [
    ({"format": "filaire-snippets"}, "ce n'est pas un élément de Filaire"),
    ({"name": ""}, "le nom est vide"),
    ({"name": "a/b"}, "ne convient pas"),
    ({"name": "con"}, "réservé par Windows"),
    ({"what": "sur\ndeux"}, "une seule ligne"),
    ({"w": 3}, "largeur : de 10 à 10 000 pixels"),
    ({"h": "haut"}, "hauteur : de 10 à 10 000 pixels"),
    ({"values": [{"id": "Débit"}]}, "une valeur n'a pas de nom qui convienne : « Débit »"),
    ({"values": [{"id": "a"}, {"id": "a"}]}, "deux valeurs portent le nom « a »"),
    ({"items": [{"id": "a", "kind": "goto", "to": "+1"}]}, "un bouton d'écran n'a de sens que dans son IHM"),
    ({"items": [{"id": "a", "kind": "nav"}]}, "une barre d'écrans n'a de sens que dans son IHM"),
    ({"items": [{"id": "a", "kind": "popup"}]}, "une fenêtre n'a de sens que dans son IHM"),
    ({"items": [{"id": "a", "kind": "soucoupe"}]}, "« soucoupe » n'est pas une sorte d'élément que cette version de l'outil connaît"),
    ({"items": [{"id": "a", "kind": "led"}, {"id": "a", "kind": "led"}]}, "deux éléments portent le nom « a »"),
    ({"items": [{"id": "a", "kind": "led", "role": "chef"}]}, "le rôle « chef »"),
    ({"items": [{"id": "a", "kind": "label"}] * 501}, "plus de 500 éléments"),
    ({"items": [{"id": "i", "kind": "image", "src": "a.png"}], "images": {"a.png": "pas du base64"}}, "l'image « a.png » ne se lit pas"),
    ({"items": [{"id": "i", "kind": "image", "src": "a.exe"}], "images": {"a.exe": PNG}}, "l'image « a.exe » ne se lit pas"),
    ({"items": [{"id": "i", "kind": "image", "src": "../a.png"}], "images": {"../a.png": PNG}}, "l'image « ../a.png » ne se lit pas"),
    ({"items": [{"id": "i", "kind": "image", "src": "a.png"}], "images": {"a.png": "A" * (12 * 1024 * 1024)}}, "ses images dépassent 8 Mo"),
])
def test_ce_qui_est_refuse(srv, change, dit):
    code, rep = garde(srv, {**VOIE, **change})
    assert code == 400 and dit in rep["error"], rep
    assert not os.path.exists(dossier(srv))


def test_change_ailleurs_entre_temps(srv):
    """Le fichier a changé depuis qu'on l'a ouvert, ou n'est plus là : l'outil le dit, et n'écrase que si on le lui redemande."""
    fait = garde_bien(srv, VOIE)
    ailleurs = garde_bien(srv, {**VOIE, "what": "Refait ailleurs"}, "Voie de mesure")
    code, rep = garde(srv, {**VOIE, "w": 300}, "Voie de mesure", fait["digest"])
    assert code == 409 and "a changé sur le disque" in rep["error"]
    assert lus(srv)["elements"][0]["digest"] == ailleurs["digest"]
    garde_bien(srv, {**VOIE, "w": 300}, "Voie de mesure")
    assert lus(srv)["elements"][0]["w"] == 300
    os.remove(fichier(srv, "Voie de mesure"))
    code, rep = garde(srv, VOIE, "Voie de mesure", fait["digest"])
    assert code == 409 and "n'est plus sur le disque" in rep["error"]
    garde_bien(srv, VOIE, "Voie de mesure")
    assert noms(srv) == ["Voie de mesure"]


def test_un_fichier_venu_d_ailleurs(srv):
    """Copié tel quel dans le dossier : le nom du fichier est le sien. Abîmé, il est nommé, et n'est pas touché ; les autres
    restent là."""
    garde_bien(srv, VOIE)
    shutil.copy(fichier(srv, "Voie de mesure"), fichier(srv, "Voie d'eau"))
    abime = '{ "format": "filaire-element", "name": "Précieux", "items": [ '
    with open(fichier(srv, "Précieux"), "w", encoding="utf-8") as f:
        f.write(abime)
    with open(fichier(srv, "Étranger"), "w", encoding="utf-8") as f:
        f.write("[1, 2]")
    with open(os.path.join(dossier(srv), "notes.txt"), "w", encoding="utf-8") as f:
        f.write("rien à voir")
    rep = lus(srv)
    assert sorted(e["name"] for e in rep["elements"]) == ["Voie d'eau", "Voie de mesure"]
    assert len(rep["problems"]) == 2 and rep["problems"][0].startswith("« Précieux » : ") and rep["problems"][1] == "« Étranger » : ce n'est pas un élément de Filaire"
    code, rep = srv.get("/api/own/element?name=Pr%C3%A9cieux")
    assert code == 400 and rep["error"]
    code, rep = garde(srv, {**VOIE, "name": "Précieux"})
    assert code == 400 and "vous avez déjà un élément « Précieux »" in rep["error"]
    with open(fichier(srv, "Précieux"), encoding="utf-8") as f:
        assert f.read() == abime


def test_ils_sont_au_workspace(srv, tmp_path):
    """Un autre workspace a les siens."""
    garde_bien(srv, VOIE)
    ici = srv.workspace
    code, rep = srv.post("/api/workspace/open", {"path": str(tmp_path / "autre"), "create": True})
    assert code == 200, rep
    try:
        assert lus(srv)["elements"] == [] and lus(srv)["dir"] == str(tmp_path / "autre" / ".elements")
    finally:
        assert srv.post("/api/workspace/open", {"path": ici})[0] == 200
    assert noms(srv) == ["Voie de mesure"]
    assert ".elements" not in [p["name"] for p in srv.get("/api/state")[1]["projects"]]


# --- ce que l'éditeur en fait --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("quoi", [["elements_personnels.test.mjs"], ["hasard_elements_personnels.mjs", "1", "2000"]], ids=["choisis", "au_hasard"])
def test_le_calcul_de_l_editeur(quoi):
    """Garder un groupe d'éléments, le poser en un bloc, lier ses valeurs, l'étirer, le reprendre quand son modèle a changé, le
    défaire : sur des cas choisis, puis sur deux mille autres tirés au hasard, dont on regarde ce qui doit toujours en être vrai.
    La graine est la même à chaque fois."""
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/" + quoi[0], *quoi[1:]], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("éléments personnels : "), r.stdout


def test_ce_qu_un_programme_recoit_d_un_element_pose(tmp_path):
    """Un élément posé est, pour le programme, un panneau et des éléments comme les autres : ce qui dit son modèle reste dans le
    projet, tel que l'éditeur l'y a mis. De même sur une face-avant."""
    modele = {"key": "k7fq0z2m", "name": "Voie", "w": 200, "h": 90, "values": [{"id": "nom", "name": "Nom", "type": "string", "role": "indicator"}],
              "items": [{"id": "logo", "kind": "image", "src": "logo.png", "x": 0, "y": 0, "w": 40, "h": 40}, {"id": "texte1", "kind": "text", "var": "nom", "role": "indicator", "x": 0, "y": 50}]}
    bloc = {"id": "voie1", "kind": "panel", "x": 10, "y": 20, "w": 200, "h": 90, "hollow": True, "borderWidth": 0}
    pieces = [{"id": "voie1_logo", "kind": "image", "in": "voie1", "x": 0, "y": 0, "w": 40, "h": 40, "src": "logo-2.png"}, {"id": "voie1_texte1", "kind": "text", "in": "voie1", "var": "nom", "x": 0, "y": 50}]
    dits = [{"from": modele, "links": {"nom": "nom"}, "images": {"logo.png": "logo-2.png"}}, {"piece": "logo"}, {"piece": "texte1"}]
    poses = [{**it, **dit} for it, dit in zip([bloc, *pieces], dits)]
    d = projet(str(tmp_path), {"Main": ([], [], [STOP, var("nom", "nom", "string", "in", "banc")])}, nom="P")
    vue(d, {"format": 5, "window": {"w": 500, "h": 300}, "items": [bloc]}, {"logo-2.png": base64.b64decode(PNG)})
    with Server(workspace=str(tmp_path)) as srv:
        code, rep = srv.post("/api/view/save", {"project": "P", "model": {"window": {"w": 500, "h": 300}, "items": poses}, "digest": ""})
        assert code == 200, rep
    garde_ = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
    assert garde_["items"] == poses and garde_["format"] == 5
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert vue_json(d)["items"] == [bloc, *pieces]
    d = avec_ihm(projet(str(tmp_path), {"Main": ([], [], [STOP, var("nom", "nom", "string", "in", "banc")], [{**poses[0], "name": "voie1"}, {"var": "nom", "in": "voie1", "x": 0, "y": 50, "piece": "texte1"}])}, nom="F"),
                 {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 300}})
    assert cli("gen", d)[0] == 0
    assert panel_de(genere(d, "main.cpp"))["items"] == [{**bloc, "name": "voie1"}, {"var": "nom", "in": "voie1", "x": 0, "y": 50}]
