"""La page écrite à la main qui garde les éléments de l'outil, dans le cœur. « Reprendre la page à la main », dans l'onglet
« Vue web », écrit une fois pour toutes le HTML d'une vue dessinée : chaque élément y est une boîte qui dit ce qu'elle
montre (data-filaire), et la page charge le module des éléments de l'outil (filaire/js/vue.js), qui les habille. Le cœur
reconnaît une telle page à ce nom de module : le programme lui sert alors, sous « filaire/ », la feuille de style et les
modules qu'il sert à une vue dessinée, et vue.json lui dit de quoi dessiner les éléments — les types du projet, la
valeur initiale de chaque variable, la feuille de style et le script de l'utilisateur. Une page écrite à la main qui ne
nomme pas ce module ne reçoit que ce qui dessine les popups du programme.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La commande de l'onglet, la page qu'elle écrit et cette page
dans la fenêtre du programme sont dans tests/test_ui_vue_reprise.py ; le texte de la page, dans tests/editeur.test.mjs.

    python3 -m pytest tests/test_vue_reprise.py
"""
import json

from harness import Server
from test_core import cli
from test_face_avant import TYPES, boucle, genere, projet
from test_ihm import OUI, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_vue_apercu import a_l_adresse, apercu
from test_vue_dessinee import PAGE_DESSINEE
from test_vue_web import BOITES, PAGE, fichiers_de, ressource, verifie, vue, vue_json

# Ce que le programme sert de l'outil à une page qui garde ses éléments : ce qu'il sert à une vue dessinée, sans la page.
OUTIL = PAGE_DESSINEE[1:]
# Une page comme « Reprendre la page à la main » l'écrit : la zone et la feuille de la page du programme, une boîte par
# élément, filaire.js qui attend que la vue soit dessinée, et le module qui la dessine.
A_ELEMENTS = """<!DOCTYPE html>
<html lang="fr" translate="no">
<head>
<meta charset="utf-8">
<title></title>
<link rel="stylesheet" href="filaire/style.css">
<link rel="stylesheet" href="filaire/vue.css">
</head>
<body class="filaire-vue">
<div id="filaire-zone">
<div class="face-sheet" id="filaire-feuille">
  <div id="gain" class="face-item vue-item" style="left: 20px; top: 50px; width: 200px" data-filaire='{"kind":"slider","var":"gain","min":0,"max":10}'></div>
  <div id="seuil" class="face-item vue-item" style="left: 20px; top: 200px" data-filaire='{"kind":"field","var":"seuil"}'></div>
  <div id="tours" class="face-item vue-item" style="left: 260px; top: 120px" data-filaire='{"kind":"bar","var":"tours","max":100}'></div>
</div>
</div>
<script src="filaire.js" data-dessin></script>
<script type="module" src="filaire/js/vue.js"></script>
</body>
</html>
"""
PERSO = {"perso.css": "#gain { color: #18222e; }\n", "perso.js": "window.perso = true;\n"}
# Le modèle d'une vue reprise : sa page, et les variables locales que ses éléments montraient.
REPRISE = {"format": 2, "window": {"title": "Compteur repris", "w": 500, "h": 380, "fit": "scale", "stop": "arrêter"}, "page": "index.html",
           "vars": [{"var": "seuil", "role": "control"}, {"var": "memo"}]}
# La même vue, dessinée : les mêmes variables liées.
DESSIN = {"format": 2, "window": REPRISE["window"], "items": [
    {"id": "gain", "kind": "slider", "var": "gain", "x": 20, "y": 50, "w": 200, "min": 0, "max": 10},
    {"id": "seuil", "kind": "field", "var": "seuil", "role": "control", "x": 20, "y": 200},
    {"id": "memo", "kind": "field", "var": "mémo", "x": 260, "y": 200},
]}


def compteur(root, modele, fichiers, nom="Compteur"):
    """Le projet de la boucle de test_face_avant, avec des types, et une vue web."""
    return vue(projet(root, {"Main": boucle()}, types=TYPES, nom=nom), modele, fichiers)


def genere_pour(d):
    """Ce que le programme servirait : {adresse: (type, octets)}."""
    code, out = cli("gen", d)
    assert code == 0, out[-3000:]
    return fichiers_de(genere(d, "fl_ihm_page.cpp"))


def test_une_page_qui_garde_les_elements_de_l_outil(tmp_path):
    """Une page écrite à la main qui charge filaire/js/vue.js est vérifiée sans reproche, et le programme lui sert, en plus de
    ses fichiers, la feuille de style et les modules de l'outil sous « filaire/ » — ceux d'une vue dessinée, à l'octet
    près, sans la page qui dessine : la page est la sienne. vue.json lui donne ce qu'il donne à une vue dessinée pour
    dessiner ses éléments : les types du projet, la valeur initiale de chaque variable liée, la feuille de style et le
    script de l'utilisateur — sans « drawn » ni éléments, puisque c'est la page qui les nomme. La même vue avec une page
    ordinaire n'a de tout cela que ce qui dessine les popups : ni les autres fichiers, ni ces lignes de vue.json."""
    reprise = compteur(tmp_path / "a", REPRISE, {"index.html": A_ELEMENTS, **PERSO})
    dessinee = compteur(tmp_path / "b", DESSIN, PERSO)
    simple = compteur(tmp_path / "c", REPRISE, {"index.html": PAGE, **PERSO})
    for d in (reprise, dessinee, simple):
        assert verifie(d) == (0, [], []), d
    servis = genere_pour(reprise)
    assert sorted(servis) == sorted(["index.html", "perso.css", "perso.js", "filaire.js", "vue.json"] + [adresse for adresse, _, _ in OUTIL])
    assert servis["index.html"] == ("text/html; charset=utf-8", A_ELEMENTS.encode("utf-8"))
    for adresse, source, mime in OUTIL:
        assert servis[adresse] == (mime, ressource(source)), adresse
    assert servis["filaire.js"][1] == ressource("web/js/filaire.js") and servis["perso.css"][1] == PERSO["perso.css"].encode("utf-8")
    # vue.json : ce qu'une vue dessinée donne pour dessiner, sans le dessin.
    sue = json.loads(servis["vue.json"][1])
    de_la_dessinee = json.loads(genere_pour(dessinee)["vue.json"][1])
    assert "drawn" not in sue and "items" not in sue and de_la_dessinee["drawn"] is True
    assert sue["types"] == de_la_dessinee["types"] and [t["name"] for t in sue["types"]] == [t["name"] for t in TYPES]
    assert sue["own"] == ["perso.css", "perso.js"]
    assert sue["variables"] == de_la_dessinee["variables"]
    assert {v["name"]: v.get("default") for v in sue["variables"]} == {"gain": 2, "arrêter": False, "pas": 1, "total": 100, "produit": 0, "tours": 0, "seuil": 1000000, "mémo": 0}
    assert {v["name"]: v["role"] for v in sue["variables"] if v["scope"] == "local"} == {"seuil": "control", "mémo": "indicator"}
    assert {k: v for k, v in sue.items() if k not in ("types", "own", "variables")} == {k: v for k, v in de_la_dessinee.items() if k not in ("types", "own", "variables", "drawn", "items")}
    # La page ordinaire : de l'outil, filaire.js et ce qui dessine les popups ; et vue.json comme avant.
    servis = genere_pour(simple)
    assert sorted(servis) == sorted(BOITES + ["filaire.js", "index.html", "perso.css", "perso.js", "vue.json"])
    ordinaire = json.loads(servis["vue.json"][1])
    assert "types" not in ordinaire and "own" not in ordinaire and all("default" not in v for v in ordinaire["variables"])
    assert [{k: x for k, x in v.items() if k != "default"} for v in sue["variables"]] == ordinaire["variables"]
    assert {k: v for k, v in sue.items() if k not in ("types", "own", "variables")} == {k: v for k, v in ordinaire.items() if k != "variables"}


def test_ce_qui_fait_une_page_a_elements(tmp_path):
    """C'est une page de la vue qui le dit, en nommant le module : la page de la vue, ou une autre de son dossier — un fichier
    .html ou .htm, quelle que soit sa casse. Le même nom dans un script ou dans un autre texte ne compte pas. Une vue
    dessinée n'est pas concernée, même si une telle page est restée dans son dossier : le programme sert la page qui la
    dessine. /api/view le dit à l'éditeur (« kit »), qui montre alors ce qu'une page à éléments peut régler. L'aperçu
    juge sur la page telle qu'on est en train de l'écrire."""
    ws = tmp_path / "ws"
    cas = {
        "Reprise": (REPRISE, {"index.html": A_ELEMENTS}, True),
        "Ordinaire": (REPRISE, {"index.html": PAGE}, False),
        "Seconde": (REPRISE, {"index.html": PAGE, "reglages/autre.html": A_ELEMENTS}, True),
        "Casse": ({**REPRISE, "page": "ACCUEIL.HTM"}, {"ACCUEIL.HTM": A_ELEMENTS}, True),
        "Script": (REPRISE, {"index.html": PAGE, "outil.js": "import './filaire/js/vue.js';\n", "notes.txt": "filaire/js/vue.js\n", "donnees.json": '{"module": "filaire/js/vue.js"}'}, False),
        "Dessinee": (DESSIN, {"index.html": A_ELEMENTS}, False),
    }
    for nom, (modele, fichiers, _) in cas.items():
        compteur(ws, modele, fichiers, nom=nom)
    with Server(workspace=str(ws)) as srv:
        for nom, (_, _, garde) in cas.items():
            code, lue = srv.get(f"/api/view?project={nom}")
            assert code == 200 and lue["kit"] is garde, nom
        # L'aperçu : la page telle qu'elle est dans l'éditeur, enregistrée ou non.
        pas_encore = apercu(srv, "Ordinaire", texts={"index.html": A_ELEMENTS})
        assert "types" in pas_encore["vue"] and a_l_adresse(pas_encore["origin"] + "/filaire/js/vue.js")[2] == ressource("web/js/vue.js")
        plus = apercu(srv, "Reprise", texts={"index.html": PAGE})
        assert "types" not in plus["vue"] and a_l_adresse(plus["origin"] + "/filaire/js/vue.js")[0] == 404
    # Ce que le programme de chacun servirait.
    for nom, (modele, fichiers, garde) in cas.items():
        servis = genere_pour(str(ws / nom))
        assert ("filaire/js/vue.js" in servis) is (garde or nom == "Dessinee"), nom
        assert ("types" in json.loads(servis["vue.json"][1])) is (garde or nom == "Dessinee"), nom
    assert genere_pour(str(ws / "Dessinee"))["index.html"][1] == ressource("web/vue.html")
    assert genere_pour(str(ws / "Seconde"))["reglages/autre.html"][1] == A_ELEMENTS.encode("utf-8")
    code, erreurs, remarques = verifie(str(ws / "Dessinee"))
    assert (code, erreurs) == (0, []) and remarques == [
        "ihm/principale/index.html : la vue est dessinée, et le programme sert à cette adresse la page qui la dessine. Ce fichier-ci n'est pas servi."]


def test_le_programme_sert_la_page_a_elements(tmp_path, lance):
    """Le programme compilé sert sa page à « / », et sous « filaire/ » ce qu'il lui faut pour habiller ses boîtes ; la feuille
    de style et le script de l'utilisateur, filaire.js et vue.json à leur adresse. Rien d'autre de l'outil : ni la page
    qui dessine, ni les modules de l'éditeur, ni le modèle. Puis il vit comme tout programme à IHM : il attend sa page,
    ses valeurs se lisent, une commande se règle — une variable locale liée en commande aussi —, un indicateur se
    refuse, et la fenêtre fermée met la commande d'arrêt à vrai."""
    d = compteur(tmp_path, REPRISE, {"index.html": A_ELEMENTS, **PERSO})
    construit(d)
    i = lance(programme(d), "--gain=3", env=VITE, bonjour=False)
    page = (200, "text/html; charset=utf-8", A_ELEMENTS.encode("utf-8"))
    assert i.brut("GET", "/") == page and i.brut("GET", "/index.html") == page
    for adresse, source, mime in OUTIL:
        assert i.brut("GET", "/" + adresse) == (200, mime, ressource(source)), adresse
    assert i.brut("GET", "/perso.css") == (200, "text/css; charset=utf-8", PERSO["perso.css"].encode("utf-8"))
    assert i.brut("GET", "/perso.js") == (200, "text/javascript; charset=utf-8", PERSO["perso.js"].encode("utf-8"))
    assert i.brut("GET", "/filaire.js")[2] == ressource("web/js/filaire.js")
    code, mime, corps = i.brut("GET", "/vue.json")
    assert (code, mime) == (200, "application/json; charset=utf-8") and json.loads(corps) == vue_json(d) and "types" in json.loads(corps)
    for absent in ("/vue.ihm.json", "/panel.json", "/vue.html", "/filaire/index.html", "/filaire/", "/filaire/js/designer.js", "/filaire/js/viewpage.js", "/js/vue.js", "/style.css"):
        assert i.brut("GET", absent)[0] == 404, absent
    assert i.bonjour("p1") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    assert i.valeurs["gain"] == 3 and i.valeurs["seuil"] == 1000000 and i.dernier["done"] is False
    assert i.regle("gain", 0.5)[1]["ok"] is True and i.regle("seuil", 2000000)[1]["ok"] is True and i.etat(0)["values"]["seuil"] == 2000000
    assert i.regle("memo", 1)[1]["ok"] is False and i.regle("produit", 1)[1]["ok"] is False
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and len(i.sorties) == 3 and i.sorties[1].startswith("tours = "), i.sorties
