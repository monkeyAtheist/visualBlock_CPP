"""L'IHM d'un programme, dans le cœur (0.61) : ce qu'un VI en enregistre (« ihm » de « panel », le format 43) ; ce que
l'outil génère pour un projet dont le VI principal a une IHM (son point d'entrée, la page compilée dans le programme,
panel.json) ; le programme lui-même, dont les essais jouent la page : il attend sa fenêtre, vit comme un VI exécuté depuis
sa face-avant, et finit quand elle se ferme ; la commande d'arrêt, la fin du diagramme, l'erreur que rien n'attrape ; les
boîtes de dialogue (dans la fenêtre, dans la console, sur la face-avant d'un VI exécuté par l'outil) et les demandes de la
console ; « --sans-ihm » ; l'outil (build, run, /api/face/answer) ; l'exemple DemoIHM.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun, et le programme écrit son adresse. La fenêtre elle-même est dans
tests/test_fenetre.py, le serveur au plus près dans tests/test_ihm_transport.py, la page dans tests/test_ui_ihm.py.

    python3 -m pytest tests/test_ihm.py
"""
import json
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import ROOT, Server, ecrit
from test_core import cli, node, program_output, wire
from test_arrays import strict
from test_face_avant import attend_etat, boucle, genere, projet
from test_ihm_transport import VITE, Ihm
from test_variables import const, rd, var, wr

EXEMPLE = os.path.join(ROOT, "examples", "DemoIHM")
PAGE = ["index.html", "style.css", "js/ihm.js", "js/sheet.js", "js/dialogbox.js", "js/gestures.js", "js/windows.js", "js/elements.js", "js/table.js", "js/tree.js", "js/graph.js", "js/plot.js", "js/scale.js", "js/shapes.js", "js/types.js", "js/files.js",
        "js/decor.js", "js/filebrowser.js", "js/webframe.js", "js/rules.js", "js/util.js"]
ZONE = {"x": 20, "y": 10, "w": 500, "h": 380}
IHM = {"on": True, "title": "Compteur d'essai", "zone": ZONE, "stop": "arreter"}
OUI = {"ok": True}


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur : le programme écrit l'adresse de sa page, et l'essai la joue."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


def avec_ihm(d, ihm, vi="Main"):
    """Donne à un VI déjà écrit les réglages de l'IHM du programme."""
    chemin = os.path.join(d, vi + ".vi.json")
    with open(chemin, encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("panel", {})["ihm"] = ihm
    ecrit(chemin, data)
    return d


def compteur(root, ihm=IHM, nom="Compteur", **vis):
    """Un projet dont le VI principal est la boucle de test_face_avant : produit = gain × tours, total grandit de « pas »,
    jusqu'à « arrêter » ou « seuil » tours ; cinq millisecondes par tour."""
    d = projet(root, {"Main": boucle(), **vis}, nom=nom)
    return avec_ihm(d, ihm) if ihm is not None else d


def construit(d, *options):
    code, out = cli("build", d, *options)
    assert code == 0, out[-3000:]
    return out


def programme(d, nom=None):
    return os.path.join(d, "build", "bin", nom or os.path.basename(d))


@pytest.fixture
def lance():
    """Lance un programme à IHM ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(exe, *args, **k):
        lances.append(Ihm(exe, *args, **k))
        return lances[-1]

    yield lanceur
    for i in lances:
        i.tue()


def dialogues():
    """Un message, une question, une saisie, dans cet ordre (de gauche à droite) ; ce qu'on y répond sort du VI."""
    noeuds = [const("c1", "string", "Prêt ?", 40, 40), const("c2", "string", "Banc", 40, 100), node("m", "dialog.message", 220, 40),
              const("c3", "string", "Continuer ?", 420, 40), node("q", "dialog.question", 600, 40), wr("wo", "oui", 800, 44),
              const("c4", "string", "Votre nom", 920, 240), const("c5", "string", "personne", 920, 300), node("s", "dialog.input", 1100, 240),
              wr("wn", "nom", 1300, 244), wr("wv", "valide", 1300, 304)]
    fils = [wire(1, ("c1", "out"), ("m", "text")), wire(2, ("c2", "out"), ("m", "title")), wire(3, ("c3", "out"), ("q", "text")), wire(4, ("q", "out"), ("wo", "in")),
            wire(5, ("c4", "out"), ("s", "text")), wire(6, ("c5", "out"), ("s", "value")), wire(7, ("s", "out"), ("wn", "in")), wire(8, ("s", "ok"), ("wv", "in"))]
    variables = [var("oui", "oui", "bool", "out", False), var("nom", "nom", "string", "out", ""), var("valide", "validé", "bool", "out", False)]
    return noeuds, fils, variables


MESSAGE = {"id": 1, "kind": "message", "title": "Banc", "text": "Prêt ?", "buttons": ["OK"], "value": "", "check": "", "cancel": False}
QUESTION = {"id": 2, "kind": "question", "title": "", "text": "Continuer ?", "buttons": ["Oui", "Non"], "value": "", "check": "", "cancel": False}
SAISIE = {"id": 3, "kind": "input", "title": "", "text": "Votre nom", "buttons": ["Valider", "Annuler"], "value": "personne", "check": "", "cancel": True}


# --- ce qu'un VI enregistre de l'IHM ----------------------------------------------------------------------------------------

def test_format_43_et_modele(tmp_path):
    """Les réglages de l'IHM sont sous « ihm », dans « panel » : le VI passe alors au format 43, et seulement alors. Ce
    qu'on n'y connaît pas est écarté à la lecture : une zone se mesure en pixels entiers, entre ses bornes ; un titre trop
    long est coupé entre deux caractères ; la commande d'arrêt doit être une variable du VI ; la fin est « close » ou rien."""
    noeuds, fils, variables, elements = boucle()
    long = "é" * 150                                             # 300 octets : coupé à 200, soit cent « é »
    d = projet(tmp_path, {"Main": (noeuds, fils, variables, elements), "Sans": (noeuds, fils, variables, elements), "Seule": (noeuds, fils, variables),
                          "Vrac": (noeuds, fils, variables), "Eteinte": (noeuds, fils, variables), "Faux": (noeuds, fils, variables)})
    avec_ihm(d, {**IHM, "end": "close", "inconnu": 1}, "Main")
    avec_ihm(d, {"on": True}, "Seule")
    avec_ihm(d, {"on": "oui", "title": long, "zone": {"x": -5, "y": 1e9, "w": 12.6, "h": "grand"}, "end": "stay", "stop": "fantome"}, "Vrac")
    avec_ihm(d, {"on": False, "title": "", "zone": {"x": 0.4, "y": 3.5, "w": 99999, "h": 80}, "stop": "arreter"}, "Eteinte")
    avec_ihm(d, "oui", "Faux")
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans", "Seule", "Vrac", "Eteinte", "Faux"):
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            code, saved = srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})
            assert code == 200, saved
        lu = {vi: srv.get(f"/api/vi?project=P&vi={vi}")[1] for vi in ("Main", "Sans", "Seule", "Vrac", "Eteinte", "Faux")}
    assert lu["Main"]["panel"] == {"items": elements, "ihm": {"on": True, "title": "Compteur d'essai", "zone": ZONE, "end": "close", "stop": "arreter"}}
    assert lu["Sans"]["panel"] == {"items": elements} and "panel" not in lu["Faux"]
    assert lu["Seule"]["panel"] == {"ihm": {"on": True, "zone": {"x": 0, "y": 0, "w": 640, "h": 480}}}
    assert lu["Vrac"]["panel"] == {"ihm": {"on": False, "title": "é" * 100, "zone": {"x": 0, "y": 100000, "w": 80, "h": 480}}}
    assert lu["Eteinte"]["panel"] == {"ihm": {"on": False, "zone": {"x": 0, "y": 4, "w": 10000, "h": 80}, "stop": "arreter"}}
    formats = {}
    for vi in lu:
        with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
            formats[vi] = json.load(f)["format"]
    assert formats["Main"] == formats["Seule"] == formats["Vrac"] == formats["Eteinte"] == 43 and formats["Sans"] == 42 and formats["Faux"] < 42, formats
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        texte = f.read()
    assert ('    {"var": "memo", "x": 340, "y": 300}\n  ],\n    "ihm": {"on": true, "title": "Compteur d\'essai", "zone": {"x": 20, "y": 10, "w": 500, "h": 380}, "end": "close", '
            '"stop": "arreter"}},\n  "diagram": {') in texte
    with open(os.path.join(d, "Seule.vi.json"), encoding="utf-8") as f:
        assert '  "panel": {"ihm": {"on": true, "zone": {"x": 0, "y": 0, "w": 640, "h": 480}}},\n  "diagram": {' in f.read()
    code, out = cli("check", d)
    assert code == 0 and "6 VI, aucune erreur" in out, out


def test_format_44_fenetre_au_demarrage(tmp_path):
    """0.62. La fenêtre au démarrage (« start » : « maximized », agrandie ; « fullscreen », en plein écran) et son contenu
    (« fit » : « scale », à l'échelle de la fenêtre) s'ajoutent à « ihm » : le VI passe alors au format 44, et seulement
    alors. Toute autre valeur est écartée à la lecture, et le VI reste au format 43."""
    noeuds, fils, variables, elements = boucle()
    d = projet(tmp_path, {nom: (noeuds, fils, variables, elements) for nom in ("Main", "Plein", "Echelle", "Vrac", "Normale")})
    avec_ihm(d, {**IHM, "start": "maximized", "fit": "scale"}, "Main")
    avec_ihm(d, {**IHM, "start": "fullscreen"}, "Plein")
    avec_ihm(d, {**IHM, "fit": "scale"}, "Echelle")
    avec_ihm(d, {**IHM, "start": "kiosk", "fit": "zoom"}, "Vrac")
    avec_ihm(d, {**IHM, "start": "sized", "fit": "fixed"}, "Normale")
    noms = ("Main", "Plein", "Echelle", "Vrac", "Normale")
    with Server(workspace=str(tmp_path)) as srv:
        for vi in noms:
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            code, saved = srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})
            assert code == 200, saved
        lu = {vi: srv.get(f"/api/vi?project=P&vi={vi}")[1]["panel"]["ihm"] for vi in noms}
        # D'autres genres de valeurs : écartées elles aussi.
        code, res = srv.get("/api/vi?project=P&vi=Vrac")
        res["panel"]["ihm"].update({"start": 2, "fit": True})
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Vrac", "data": res})[0] == 200
        assert srv.get("/api/vi?project=P&vi=Vrac")[1]["panel"]["ihm"] == IHM
    assert lu["Main"] == {**IHM, "start": "maximized", "fit": "scale"} and lu["Plein"] == {**IHM, "start": "fullscreen"} and lu["Echelle"] == {**IHM, "fit": "scale"}
    assert lu["Vrac"] == IHM and lu["Normale"] == IHM
    formats = {}
    for vi in noms:
        with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
            formats[vi] = json.load(f)["format"]
    assert formats == {"Main": 44, "Plein": 44, "Echelle": 44, "Vrac": 43, "Normale": 43}, formats
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert ('"ihm": {"on": true, "title": "Compteur d\'essai", "zone": {"x": 20, "y": 10, "w": 500, "h": 380}, "stop": "arreter", "start": "maximized", "fit": "scale"}},\n'
                '  "diagram": {') in f.read()
    code, out = cli("check", d)
    assert code == 0 and "5 VI, aucune erreur" in out, out


# --- ce que l'outil génère --------------------------------------------------------------------------------------------------

def test_fichiers_generes(tmp_path):
    """Le VI principal a une IHM : le point d'entrée du projet (main.cpp) ouvre la fenêtre avant d'exécuter le diagramme, et
    finit avec elle ; la page est compilée dans le programme (fl_ihm_page.cpp : les fichiers de l'éditeur qui dessinent une
    face-avant), avec ce que l'éditeur sait de ce VI (panel.json). La variante du VI est celle du mode labo. Sans IHM, avec
    une IHM éteinte, avec « --sans-ihm » : le programme de toujours, le même à l'octet près. L'IHM d'un sous-VI ne compte
    pas."""
    d = compteur(tmp_path)
    code, out = cli("gen", d)
    assert code == 0, out
    fichiers = set(os.listdir(os.path.join(d, "build", "gen")))
    assert {"main.cpp", "face_Main.h", "face_Main.cpp", "fl_ihm_page.cpp", "fl_panel.h", "panel_transport.h", "panel_events.h", "panel_transport.cpp", "ihm_transport.h",
            "ihm_transport.cpp", "link_transport.h", "link_transport.cpp", "fl_link.h", "fl_runtime.h", "CMakeLists.txt"} <= fichiers
    assert not {"vi_Main.cpp", "vi_Main.h", "face_Main_main.cpp", "fl_dialog.h", "fl_events.h"} & fichiers, fichiers
    principal = genere(d, "main.cpp")
    assert principal.startswith("// Généré par Filaire ") and "point d'entrée du projet « Compteur » : exécute le VI principal « Main », dont la face-avant est l'IHM du programme." in principal
    for ligne in ('#include "face_Main.h"\n', '#pragma comment(linker, "/SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup")\n',
                  "    flrt::Args args(argc, argv);\n", '    flrt::Control<double> gain("gain", "gain", args.get_f64("gain", 2.0));\n',
                  '    flrt::Indicator<int32_t> tours("tours", "tours", 0);\n', "    const fl::panel::Asset* page = flrt::ihm_page(pageCount);\n",
                  '    assets.push_back({"panel.json", "application/json; charset=utf-8", kPanel, sizeof kPanel - 1});\n', '    ihm.app = "Compteur";\n',
                  "    ihm.width = 500;\n", "    ihm.height = 380;\n", '    ihm.stop = "arreter";   // la commande que la fermeture de la fenêtre met à vrai\n',
                  "    if (!flrt::panel_window(ihm)) return 3;   // la fenêtre ne s'est pas ouverte : c'est dit, et le programme finit\n",
                  "        flp::vi_Main(gain, total, pas, arreter, produit, tours);\n", "        const std::string error = flrt::uncaught_text();\n",
                  "        return flrt::panel_close(flrt::uncaught_error(), error);\n", '    flrt::show("tours", tours.get());\n',
                  "    return flrt::panel_close(0);   // la fenêtre reste sur les résultats, ou se ferme : le programme finit avec elle\n"):
        assert ligne in principal, ligne
    assert "panel_open" not in principal and "panel_start" not in principal and "closeAtEnd" not in principal and "ihm.start" not in principal
    # La page : ses fichiers, dans l'ordre, tels qu'ils sont dans l'éditeur.
    page = genere(d, "fl_ihm_page.cpp")
    assert re.findall(r"^// (\S+)$", page, re.M) == PAGE
    for fichier, source in (("index.html", "web/ihm.html"), ("js/dialogbox.js", "web/js/dialogbox.js"), ("style.css", "web/style.css")):
        with open(os.path.join(ROOT, source), "rb") as f:
            octets = f.read()
        m = re.search(r"^// " + re.escape(fichier) + r"\nconst unsigned char kData\d+\[\] = \{([0-9,\n]*)\n0\};", page, re.M)
        assert m and bytes(int(x) for x in m.group(1).replace("\n", "").split(",") if x) == octets, fichier
        assert re.search(r'\{"' + re.escape(fichier) + r'", "[a-z/]+; charset=utf-8", kData\d+, ' + str(len(octets)) + r"\},", page), fichier
    cmake = genere(d, "CMakeLists.txt")
    assert "set_target_properties(Compteur PROPERTIES WIN32_EXECUTABLE ON)" in cmake and "fl_ihm_page.cpp" in cmake and "ihm_transport.cpp" in cmake and "Threads::Threads" in cmake
    # La fenêtre se ferme à la fin, et pas de commande d'arrêt : c'est dit, et rien d'autre ne change.
    avec_ihm(d, {"on": True, "zone": ZONE, "end": "close", "stop": "produit"})          # un indicateur n'arrête rien
    assert cli("gen", d)[0] == 0
    autre = genere(d, "main.cpp")
    assert "    ihm.closeAtEnd = true;   // la fenêtre se ferme quand le diagramme a fini\n" in autre and "ihm.stop" not in autre
    assert autre.replace("    ihm.closeAtEnd = true;   // la fenêtre se ferme quand le diagramme a fini\n", '    ihm.stop = "arreter";   // la commande que la fermeture de la fenêtre met à vrai\n') \
        .replace(octets_de(autre), "") == principal.replace(octets_de(principal), "")
    avec_ihm(d, {"on": True, "zone": ZONE, "stop": "seuil"})                            # une locale posée en commande, mais pas un booléen
    assert cli("gen", d)[0] == 0 and "ihm.stop" not in genere(d, "main.cpp")
    # La fenêtre au démarrage (0.62) : agrandie ou en plein écran, c'est dit, et rien d'autre ne change ; son contenu à
    # l'échelle est l'affaire de la page (panel.json), pas du lancement.
    agrandie = "    ihm.start = 1;   // la fenêtre s'ouvre agrandie\n"
    plein = "    ihm.start = 2;   // la fenêtre s'ouvre en plein écran, sans barre de titre ni croix\n"
    for start, ligne in (("maximized", agrandie), ("fullscreen", plein)):
        avec_ihm(d, {**IHM, "start": start, "fit": "scale"})
        assert cli("gen", d)[0] == 0
        autre = genere(d, "main.cpp")
        assert autre.count("ihm.start") == 1 and ligne in autre and "    ihm.width = 500;\n" in autre
        assert autre.replace(ligne, "").replace(octets_de(autre), "") == principal.replace(octets_de(principal), "")
        assert (panel_de(autre)["start"], panel_de(autre)["fit"]) == (start, "scale")
    avec_ihm(d, {**IHM, "fit": "scale"})
    assert cli("gen", d)[0] == 0 and "ihm.start" not in genere(d, "main.cpp")

    # Sans IHM : le programme de toujours. Trois façons de le dire, un seul résultat.
    def genere_dans(nom, ihm, *options):
        p = compteur(tmp_path / nom, ihm=ihm)
        code, out = cli("gen", p, *options)
        assert code == 0, out
        gen = os.path.join(p, "build", "gen")
        return {f: open(os.path.join(gen, f), "rb").read() for f in sorted(os.listdir(gen))}

    sans = genere_dans("a", None)
    assert "vi_Main.cpp" in sans and not {"face_Main.cpp", "fl_ihm_page.cpp", "fl_panel.h", "panel_transport.cpp", "ihm_transport.cpp"} & set(sans)
    assert b"WIN32_EXECUTABLE" not in sans["CMakeLists.txt"] and b"panel_window" not in sans["main.cpp"]
    assert genere_dans("b", {**IHM, "on": False}) == sans
    assert genere_dans("c", IHM, "--sans-ihm") == sans
    # L'IHM d'un VI qui n'est pas le VI principal ne compte pas ; exécuté seul depuis sa face-avant, le VI principal reste un
    # VI de labo, IHM ou pas.
    p = compteur(tmp_path / "e", ihm=None, Autre=boucle())
    avec_ihm(p, IHM, "Autre")
    assert cli("gen", p)[0] == 0 and "panel_window" not in genere(p, "main.cpp") and "fl_ihm_page.cpp" not in os.listdir(os.path.join(p, "build", "gen"))
    p = compteur(tmp_path / "f")
    assert cli("gen", p, "--face", "Main")[0] == 0
    labo = genere(p, "face_Main_main.cpp")
    assert "flrt::panel_open(argc, argv);" in labo and "panel_window" not in labo and "fl_ihm_page.cpp" not in os.listdir(os.path.join(p, "build", "gen"))


def octets_de(principal):
    """Le tableau des octets de panel.json dans main.cpp."""
    m = re.search(r"const unsigned char kPanel\[\] = \{[0-9,\n]*\n0\};", principal)
    assert m
    return m.group(0)


def panel_de(principal):
    """panel.json, tel que main.cpp le porte."""
    m = re.search(r"const unsigned char kPanel\[\] = \{([0-9,\n]*)\n0\};", principal)
    assert m
    return json.loads(bytes(int(x) for x in m.group(1).replace("\n", "").split(",") if x).decode("utf-8"))


def test_des_variables_au_nom_de_celles_de_main(tmp_path, lance):
    """Une entrée, une sortie du VI principal peut s'appeler « page », « ihm », « error »… : des noms que main() prend aussi
    pour elle, et le programme ne se compilait pas (« page »), ou avec un avertissement (« error », « code »). La variable
    garde son nom ; c'est celui de main() qui prend un numéro. Le code se compile sans avertissement, que le VI soit l'IHM
    du programme, s'exécute seul depuis sa face-avant ou à la console, et les valeurs vont aux bonnes variables."""
    entrees = [var("a", "page", "string", "in", "un"), var("b", "ihm", "i32", "in", 1), var("c", "assets", "bool", "in", False)]
    sorties = [var("d", "page2", "string", "out", ""), var("e", "pageCount", "i32", "out", 0), var("f", "error", "bool", "out", False),
               var("g", "code", "i32", "out", 0), var("h", "kPanel", "i32", "out", 0)]
    noeuds = [rd("ra", "a", 40, 40), wr("wd", "d", 240, 40), rd("rb", "b", 40, 100), wr("we", "e", 240, 100), rd("rc", "c", 40, 160), wr("wf", "f", 240, 160),
              wr("wg", "g", 240, 220), wr("wh", "h", 240, 280)]
    fils = [wire(1, ("ra", "out"), ("wd", "in")), wire(2, ("rb", "out"), ("we", "in")), wire(3, ("rc", "out"), ("wf", "in")),
            wire(4, ("rb", "out"), ("wg", "in")), wire(5, ("rb", "out"), ("wh", "in"))]
    d = avec_ihm(projet(tmp_path, {"Main": (noeuds, fils, entrees + sorties)}, nom="Noms"), {"on": True, "zone": ZONE, "end": "close"})
    construit(d)
    principal = genere(d, "main.cpp")
    for ligne in ("const unsigned char kPanel2[] = {\n", "    const fl::panel::Asset* page3 = flrt::ihm_page(pageCount2);\n",
                  "    std::vector<fl::panel::Asset> assets2(page3, page3 + pageCount2);\n", '    ihm2.app = "Noms";\n',
                  "        flp::vi_Main(page, ihm, assets, page2, pageCount, error, code, kPanel);\n", "        const std::string error2 = flrt::uncaught_text();\n"):
        assert ligne in principal, (ligne, principal)
    strict(d, only=("main.cpp", "face_Main.cpp"))
    i = lance(programme(d), "--page=deux", "--ihm=7", env=VITE)
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.valeurs["d"] == "deux" and i.valeurs["e"] == 7 and i.valeurs["g"] == 7
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == ["page2 = deux", "pageCount = 7", "error = false", "code = 7", "kPanel = 7"], i.sorties
    for options, fichier in ((("--face", "Main"), "face_Main_main.cpp"), (("--sans-ihm",), "main.cpp")):
        code, out = cli("gen", d, *options)
        assert code == 0, out
        strict(d, only=(fichier,))
        assert ("const int code2 = flrt::uncaught_error();" in genere(d, fichier)) is (fichier != "main.cpp")


def test_panel_json(tmp_path):
    """panel.json dit à la page ce que l'éditeur sait du VI : ses variables avec leur type résolu (une sortie « auto » y a
    le sien), les éléments posés ou réglés — un décor avec son ID, donné d'office à qui n'en a pas —, les types du projet ;
    et la fenêtre : son titre (celui du projet, à défaut), sa zone, ce qu'elle fait à la fin."""
    types = [{"id": "t1", "kind": "cluster", "name": "Point", "fields": [{"id": "f1", "name": "x", "type": "f64"}, {"id": "f2", "name": "y", "type": "f64", "default": 1.5}]}]
    noeuds = [rd("r", "p", 40, 40), wr("w", "q", 300, 40), rd("ra", "a", 40, 140), node("inc", "num.inc", 200, 140), wr("wb", "b", 360, 144)]
    fils = [wire(1, ("r", "out"), ("w", "in")), wire(2, ("ra", "out"), ("inc", "x")), wire(3, ("inc", "out"), ("wb", "in"))]
    variables = [var("p", "point", "Point", "in"), var("q", "copie", "auto", "out"), var("a", "a", "i32", "in", 4), var("b", "b", "auto", "out")]
    elements = [{"var": "a", "x": 40, "y": 30, "style": "slider", "min": 0, "max": 10}, {"id": "d1", "kind": "text", "x": 10, "y": 200, "text": "Note"}]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables, elements)}, types=types, nom="Fiche")
    avec_ihm(d, {"on": True, "zone": {"x": 0, "y": 0, "w": 400, "h": 300}, "end": "close"})
    assert cli("gen", d)[0] == 0
    panel = panel_de(genere(d, "main.cpp"))
    assert set(panel) == {"format", "project", "vi", "title", "zone", "end", "start", "fit", "variables", "items", "types"}
    assert (panel["format"], panel["project"], panel["vi"], panel["title"], panel["zone"], panel["end"]) == (1, "Fiche", "Main", "Fiche", {"x": 0, "y": 0, "w": 400, "h": 300}, "close")
    assert (panel["start"], panel["fit"]) == ("sized", "fixed")           # la fenêtre à la taille de la zone, son contenu à sa taille
    assert [(v["id"], v["name"], v["type"], v["scope"]) for v in panel["variables"]] == [("p", "point", "Point", "in"), ("q", "copie", "Point", "out"), ("a", "a", "i32", "in"),
                                                                                         ("b", "b", "i32", "out")]
    assert panel["variables"][2]["default"] == 4 and panel["items"] == [elements[0], {**elements[1], "name": "Texte1"}]
    assert [(t["name"], [f["name"] for f in t["fields"]]) for t in panel["types"]] == [("Point", ["x", "y"])]
    avec_ihm(d, {"on": True, "title": "Fiche « n° 2 »", "zone": {"x": 0, "y": 0, "w": 400, "h": 300}})
    assert cli("gen", d)[0] == 0
    panel = panel_de(genere(d, "main.cpp"))
    assert panel["title"] == "Fiche « n° 2 »" and panel["end"] == "stay"
    # La fenêtre au démarrage et son contenu (0.62).
    for start, fit in (("maximized", ""), ("fullscreen", "scale"), ("", "scale")):
        avec_ihm(d, {"on": True, "zone": {"x": 0, "y": 0, "w": 400, "h": 300}, **({"start": start} if start else {}), **({"fit": fit} if fit else {})})
        assert cli("gen", d)[0] == 0
        panel = panel_de(genere(d, "main.cpp"))
        assert (panel["start"], panel["fit"]) == (start or "sized", fit or "fixed")


def test_ce_qui_ne_se_prete_pas_a_une_ihm(tmp_path):
    """Le VI principal doit pouvoir s'exécuter depuis sa face-avant : un VI en erreur n'a pas de programme, IHM ou pas."""
    noeuds, fils, variables, _ = boucle()
    faux = ([node("add", "num.add", 40, 40), wr("wz", "z", 300, 40)], [wire(1, ("add", "out"), ("wz", "in"))], [var("z", "z", "string", "out", "")])
    d = avec_ihm(projet(tmp_path, {"Main": faux}, nom="Faux"), IHM)
    code, out = cli("build", d)
    assert code != 0 and "contient des erreurs" in out, out


# --- le programme et sa fenêtre ----------------------------------------------------------------------------------------------

def test_programme_a_ihm(tmp_path, lance):
    """Le programme sert sa page et panel.json ; le diagramme attend que la page se présente ; il vit alors comme un VI
    exécuté depuis sa face-avant : ses indicateurs se lisent, ses commandes se règlent, une locale posée aussi, la page
    trace ce qu'elle veut. La fenêtre se ferme : la commande d'arrêt passe à vrai, le diagramme finit de lui-même, et le
    programme rend ses sorties comme tout programme. Ses entrées restent des options de la ligne de commande."""
    d = compteur(tmp_path)
    out = construit(d)
    exe = programme(d)
    assert "Exécutable : " + exe in out and "fl_ihm_page.cpp" in out and "ihm_transport.cpp" in out and "face_Main.cpp" in out and "vi_Main.cpp" not in out
    assert "Déjà compilé" in construit(d)
    i = lance(exe, "--gain=3", "--pas=2", bonjour=False, env=VITE)
    # La page, sans jeton : ce ne sont que des fichiers. Le reste le demande.
    with open(os.path.join(ROOT, "web", "ihm.html"), "rb") as f:
        assert i.brut("GET", "/") == (200, "text/html; charset=utf-8", f.read())
    for fichier in PAGE[1:]:
        with open(os.path.join(ROOT, "web", fichier), "rb") as f:
            code, sorte, octets = i.brut("GET", "/" + fichier)
            assert (code, octets) == (200, f.read()) and sorte == ("text/css" if fichier.endswith(".css") else "text/javascript") + "; charset=utf-8", fichier
    code, sorte, octets = i.brut("GET", "/panel.json")
    panel = json.loads(octets.decode("utf-8"))
    assert code == 200 and sorte == "application/json; charset=utf-8" and panel == panel_de(genere(d, "main.cpp"))
    assert panel["title"] == "Compteur d'essai" and panel["zone"] == ZONE and [v["id"] for v in panel["variables"]][:2] == ["gain", "arreter"]
    assert i.brut("GET", "/js/face.js")[0] == 404 and i.brut("GET", "/state?since=0")[0] == 403 and i.brut("POST", "/set", "{}")[0] == 403
    # Le diagramme attend la page.
    time.sleep(0.4)
    assert i.p.poll() is None and i.sorties == []
    assert i.bonjour("p1", traced={"tours": 16}) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    assert i.valeurs["gain"] == 3 and i.valeurs["pas"] == 2 and i.valeurs["seuil"] == 1000000 and i.dernier["done"] is False
    assert i.regle("gain", 10)[1]["ok"] is True and i.regle("seuil", 500000)[1]["ok"] is True
    assert i.regle("tours", 1)[1]["ok"] is False and i.regle("gain", "x")[1] == {"ok": False, "error": "un nombre est attendu"}
    i.attend(lambda p: p.valeurs.get("gain") == 10 and p.valeurs.get("produit", 0) >= 100 and p.valeurs["produit"] % 10 == 0 and p.valeurs.get("seuil") == 500000)
    trace = i.etat(0)["trails"]["tours"]
    assert trace["p"][1::2] == list(range(trace["at"] + 1, trace["at"] + 1 + len(trace["p"]) // 2)) and len(trace["p"]) <= 32
    # La fenêtre se ferme : la commande d'arrêt, puis la fin.
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    tours = int(i.sorties[1].split(" = ")[1])
    assert i.sorties == [i.sorties[0], f"tours = {tours}", f"total = {100 + 2 * tours}"] and i.sorties[0].startswith("produit = ") and tours >= 3
    assert i.erreurs == [i.erreurs[0]] and i.erreurs[0].startswith("IHM : http://127.0.0.1:")
    # L'aide et les options : comme tout programme.
    r = subprocess.run([exe, "--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.startswith("Usage : Compteur [--gain=<nombre>] [--total=<entier>] [--pas=<entier>] [--arreter=<true|false>]")
    r = subprocess.run([exe, "--gain=x"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 2 and "gain" in r.stderr and "IHM :" not in r.stderr


def test_fermer_la_fenetre_arrete_le_programme(tmp_path, lance):
    """Sans commande d'arrêt, fermer la fenêtre arrête le programme sur-le-champ : il ne rend pas ses sorties. Une page qui
    se recharge n'est pas une fenêtre fermée. Si la page ne vient jamais, le programme le dit et finit (code 3)."""
    d = compteur(tmp_path, ihm={"on": True, "zone": ZONE})
    construit(d)
    exe = programme(d)
    i = lance(exe, env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    # La page se recharge : au revoir, puis bonjour avant la fin du délai.
    assert i.au_revoir() == (200, OUI)
    time.sleep(0.1)
    assert i.bonjour("p2") == (200, OUI)
    assert i.tourne(0.6)
    avant = i.attend(lambda p: p.valeurs.get("tours", 0) >= 3).valeurs["tours"]
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == [] and avant >= 3
    # Personne ne vient.
    i = lance(exe, bonjour=False, env={"FILAIRE_IHM_FIRST_MS": "300"})
    assert i.sortie() == 3 and i.sorties == []
    assert any("sa page ne s'est pas présentée" in ligne for ligne in i.erreurs), i.erreurs


def test_fin_du_diagramme(tmp_path, lance):
    """Le diagramme finit : la fenêtre reste sur les résultats, et le programme finit quand on la ferme ; réglée pour se
    fermer à la fin, la page l'apprend (« closing ») et le programme finit avec elle, ou cinq secondes plus tard."""
    d = compteur(tmp_path)
    construit(d)
    i = lance(programme(d), "--arreter=true", env=VITE)
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.valeurs["tours"] == 1 and "closing" not in i.dernier and "error" not in i.dernier
    assert i.tourne(0.8)                                      # la fenêtre reste : le programme aussi
    assert i.regle("gain", 5)[1]["ok"] is True                # la page ne le propose plus, mais rien ne casse
    assert i.etat(0)["done"] is True
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == ["produit = 0", "tours = 1", "total = 101"]
    # « La fenêtre se ferme ».
    d = compteur(tmp_path / "ferme", ihm={**IHM, "end": "close"})
    construit(d)
    i = lance(programme(d), "--arreter=true", env=VITE)
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True
    assert i.au_revoir() == (200, OUI)
    debut = time.time()
    assert i.sortie() == 0 and time.time() - debut < 3
    # La page ne se ferme pas d'elle-même (un onglet ordinaire) : le programme finit quand même.
    i = lance(programme(d), "--arreter=true", env=VITE)
    i.attend(lambda p: p.fini)
    debut = time.time()
    assert i.sortie(delai=12) == 0 and 3 < time.time() - debut < 9


def erreur(code=7, message="la sonde ne répond pas"):
    """Un VI qui écrit sa sortie, attend un peu, puis lève une erreur que rien n'attrape."""
    noeuds = [const("c", "i32", code, 40, 40), const("m", "string", message, 40, 110), node("e", "err.raise", 260, 40), node("at", "time.wait", 40, 200), const("ms", "i32", 150, 0, 260),
              wr("wn", "n", 200, 320), const("un", "i32", 1, 40, 320)]
    fils = [wire(1, ("c", "out"), ("e", "code")), wire(2, ("m", "out"), ("e", "message")), wire(3, ("ms", "out"), ("at", "ms")), wire(4, ("un", "out"), ("wn", "in"))]
    return noeuds, fils, [var("n", "n", "i32", "out", 0)]


def test_erreur_que_rien_n_attrape(tmp_path, lance):
    """Une erreur que rien n'attrape arrête le diagramme : la page la reçoit (« error »), la fenêtre reste ouverte même si
    elle devait se fermer à la fin, et le programme finit avec elle, code 1, l'erreur écrite comme dans tout programme."""
    d = avec_ihm(projet(tmp_path, {"Main": erreur()}, nom="Sonde"), {"on": True, "zone": ZONE, "end": "close"})
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.fini)
    assert i.code == 1 and "closing" not in i.dernier
    assert re.fullmatch(r"Erreur 7 : la sonde ne répond pas \(.*Main.*\)", i.dernier["error"]), i.dernier["error"]
    assert i.tourne(0.8)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 1
    assert i.erreurs[1:] == [i.dernier["error"]] and i.sorties == []


# --- les boîtes de dialogue --------------------------------------------------------------------------------------------------

def test_boites_de_dialogue(tmp_path, lance):
    """« Message », « Question », « Saisir une valeur ». Dans un programme à IHM, la boîte s'ouvre dans la fenêtre, et le
    diagramme attend la réponse. Dans un programme sans IHM, elles passent par la console. Le programme n'emporte la page
    que s'il a une IHM, mais le serveur des boîtes, toujours : c'est le même."""
    d = avec_ihm(projet(tmp_path, {"Main": dialogues()}, nom="Boites"), {"on": True, "zone": ZONE})
    out = construit(d)
    assert "fl_ihm_page.cpp" in out and "panel_transport.cpp" in out
    assert '#include "fl_dialog.h"' in genere(d, "face_Main.cpp") and "fl_dialog.h" in os.listdir(os.path.join(d, "build", "gen"))
    i = lance(programme(d), env=VITE)
    assert i.boite() == MESSAGE
    time.sleep(0.3)
    assert i.etat(0)["dialog"] == MESSAGE and i.valeurs["nom"] == ""            # le diagramme attend
    assert i.repond(1, 0) == (200, OUI)
    assert i.boite() == QUESTION
    assert i.repond(2, 1) == (200, OUI)                                         # « Non »
    assert i.boite() == SAISIE
    assert i.repond(3, 0, "Zoé") == (200, OUI)
    i.attend(lambda p: p.fini)
    assert (i.valeurs["oui"], i.valeurs["nom"], i.valeurs["valide"]) == (False, "Zoé", True) and "dialog" not in i.dernier
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == ["oui = false", "nom = Zoé", "validé = true"]
    # La fenêtre se ferme devant une boîte : le programme s'arrête.
    i = lance(programme(d), env=VITE)
    assert i.boite() == MESSAGE
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties == []
    # Sans IHM : la console. Le message s'écrit (titre : texte), la question se pose (o ou n), la saisie aussi : une ligne
    # vide garde la valeur de départ ; la fin de la saisie vaut « Annuler ».
    construit(d, "--sans-ihm")
    exe = programme(d)
    r = subprocess.run([exe], input="oui\nLéa\n", capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.splitlines() == ["Banc : Prêt ?", "Continuer ? (o/n) Votre nom [personne] oui = true", "nom = Léa", "validé = true"] and r.stderr == "", (r.stdout, r.stderr)
    r = subprocess.run([exe], input="n\n\n", capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.splitlines()[1:] == ["Continuer ? (o/n) Votre nom [personne] oui = false", "nom = personne", "validé = true"]
    r = subprocess.run([exe], input="peut-être\no\n", capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.splitlines()[1:] == ["Continuer ? (o/n) Répondez par oui ou par non (o ou n).", "Continuer ? (o/n) Votre nom [personne] ", "oui = true",
                                                               "nom = personne", "validé = false"], r.stdout
    r = subprocess.run([exe], input="", capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "plus rien à lire au clavier" in r.stderr                # la question n'a pas de réponse
    sources = set(os.listdir(os.path.join(d, "build", "gen")))
    assert {"vi_Main.cpp", "fl_dialog.h", "panel_transport.cpp", "ihm_transport.cpp", "link_transport.cpp"} <= sources


def demandes():
    """Les demandes de la console : un texte, un nombre, un entier, oui ou non, puis « Attendre la touche Entrée »."""
    noeuds, fils = [], []
    for k, (sorte, invite, sortie) in enumerate((("text", "Nom ? ", "nom"), ("f64", "Tension ? ", "tension"), ("i32", "Voies ? ", "voies"), ("bool", "Prêt ? ", "pret"))):
        x = 40 + 520 * k
        noeuds += [const(f"c{k}", "string", invite, x, 40), node(f"a{k}", "console.ask_" + sorte, x + 180, 40), wr(f"w{k}", sortie, x + 360, 44)]
        fils += [wire(2 * k, (f"c{k}", "out"), (f"a{k}", "p")), wire(2 * k + 1, (f"a{k}", "out"), (f"w{k}", "in"))]
    noeuds += [const("cp", "string", "Entrée pour finir", 2200, 40), node("p", "console.pause", 2400, 40)]
    fils.append(wire(20, ("cp", "out"), ("p", "p")))
    variables = [var("nom", "nom", "string", "out", ""), var("tension", "tension", "f64", "out", 0), var("voies", "voies", "i32", "out", 0), var("pret", "prêt", "bool", "out", False)]
    return noeuds, fils, variables


def test_demandes_de_la_console(tmp_path, lance):
    """Un programme à IHM n'a pas de console : « Demander un texte », « Demander un nombre », « Demander un entier »,
    « Demander oui ou non » et « Attendre la touche Entrée » deviennent des boîtes de sa fenêtre. La page n'accepte qu'un
    nombre là où il en faut un (« check »). Sans IHM, rien ne change : la console."""
    d = avec_ihm(projet(tmp_path, {"Main": demandes()}, nom="Demandes"), {"on": True, "zone": ZONE})
    construit(d)
    i = lance(programme(d), env=VITE)
    attendu = [("input", "Nom ? ", ["Valider"], ""), ("input", "Tension ? ", ["Valider"], "f64"), ("input", "Voies ? ", ["Valider"], "i32"), ("question", "Prêt ? ", ["Oui", "Non"], ""),
               ("message", "Entrée pour finir", ["Continuer"], "")]
    reponses = [(0, "Zoé"), (0, "3,5"), (0, "0x10"), (0, None), (0, None)]
    for k, ((sorte, texte, boutons, controle), (bouton, saisi)) in enumerate(zip(attendu, reponses)):
        b = i.boite()
        assert (b["id"], b["kind"], b["text"], b["buttons"], b["check"], b["title"], b["cancel"]) == (k + 1, sorte, texte, boutons, controle, "", False), b
        assert i.repond(k + 1, bouton, saisi) == (200, OUI)
    i.attend(lambda p: p.fini)
    assert (i.valeurs["nom"], i.valeurs["tension"], i.valeurs["voies"], i.valeurs["pret"]) == ("Zoé", 3.5, 16, True)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    construit(d, "--sans-ihm")
    r = subprocess.run([programme(d)], input="Zoé\n3,5\n0x10\no\n\n", capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.splitlines() == ["Nom ? Tension ? Voies ? Prêt ? Entrée pour finirnom = Zoé", "tension = 3.5", "voies = 16", "prêt = true"], r.stdout


# --- l'outil ----------------------------------------------------------------------------------------------------------------

def test_cli(tmp_path):
    """« build » compile le programme à IHM ; « build --sans-ihm », le programme sans elle, au même endroit : passer de l'un
    à l'autre recompile. « run » lance le programme, qui ouvre sa fenêtre : ici personne ne vient, il le dit et rend 3.
    « run --sans-ihm » : un programme de console, avec ses options. L'aide de l'outil dit l'option."""
    d = compteur(tmp_path)
    construit(d)
    assert "Déjà compilé" in construit(d)
    out = construit(d, "--sans-ihm")
    assert "Déjà compilé" not in out and "vi_Main.cpp" in out and "fl_ihm_page.cpp" not in out
    assert "Déjà compilé" in construit(d, "--sans-ihm")
    r = subprocess.run([programme(d), "--arreter=true", "--gain=1.5"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.splitlines() == ["produit = 0", "tours = 1", "total = 101"] and r.stderr == ""
    code, out = cli("run", d, "--sans-ihm", "--", "--arreter=true", "--total=7", "--pas=3")
    assert code == 0 and program_output(out) == ["produit = 0", "tours = 1", "total = 10"], out
    assert "Déjà compilé" not in construit(d) and "Déjà compilé" in construit(d)
    os.environ["FILAIRE_IHM_FIRST_MS"] = "300"
    try:
        code, out = cli("run", d)
    finally:
        del os.environ["FILAIRE_IHM_FIRST_MS"]
    assert code == 3 and re.search(r"IHM : http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32}", out) and "sa page ne s'est pas présentée" in out, out
    code, out = cli("--help")
    assert "--sans-ihm" in out, out
    code, out = cli("gen", d, "--face", "Main", "--sans-ihm")
    assert code == 0, out                                     # sans objet pour un VI exécuté seul : accepté, sans effet


def test_depuis_l_outil(tmp_path, lance):
    """L'outil compile et lance le programme à IHM comme un autre (F5) : il ouvre sa fenêtre, et l'outil relaie sa sortie ;
    « Arrêter » l'arrête. Un VI exécuté depuis sa face-avant montre ses boîtes de dialogue sur la face-avant, quand la page
    dit qu'elle sait les montrer : l'état de l'outil les porte, /api/face/answer y répond ; sinon, la console."""
    compteur(tmp_path)
    projet(tmp_path, {"Main": dialogues()}, nom="Boites")
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.request("POST", "/api/face/answer", {"id": 1, "button": 0}, token=False)[0] in (401, 403)
        assert srv.post("/api/face/answer", {"id": 1, "button": 0})[1] == {"ok": False, "idle": True, "error": "Le programme ne tourne plus : sa boîte de dialogue n'attend plus de réponse."}
        # F5 sur le projet à IHM.
        code, res = srv.post("/api/build", {"project": "Compteur", "run": True})
        assert code == 200 and res.get("job"), res
        adresse, entrees, since, limite = None, [], 0, time.time() + 180
        while adresse is None and time.time() < limite:
            _, st = srv.get(f"/api/job?since={since}")
            entrees += st["entries"]
            since = st["next"]
            for e in entrees:
                m = re.search(r"IHM : (http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32})", e["t"])
                if m:
                    adresse = m.group(1)
            assert st["running"] or adresse, entrees[-5:]
            time.sleep(0.05)
        assert adresse and any("Exécution de Compteur" in e["t"] for e in entrees), entrees[-5:]
        page = Ihm.__new__(Ihm)                                    # la page, sans lancer de programme : celui de l'outil
        page.version, page.valeurs, page.fini, page.code, page.dernier, page.page = 0, {}, False, None, {}, "p1"
        page.adresse(adresse)
        assert page.bonjour("p1") == (200, OUI)
        page.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
        assert srv.get("/api/face/state?since=0")[1] == {"waiting": True, "active": False}      # ce n'est pas un VI exécuté seul
        assert page.au_revoir() == (200, OUI)                      # la fenêtre se ferme : le programme finit, l'outil le voit
        job, sortie = srv.wait_job()
        texte = "\n".join(e["t"] for e in entrees + sortie)
        assert job["ok"] and re.search(r"tours = \d+", texte) and "Programme terminé (code 0)" in texte, texte[-600:]
        # « Arrêter » pendant qu'il attend sa fenêtre.
        srv.post("/api/build", {"project": "Compteur", "run": True})
        limite = time.time() + 60
        while time.time() < limite and not any("IHM : " in e["t"] for e in srv.get("/api/job?since=0")[1]["entries"]):
            time.sleep(0.05)
        assert srv.post("/api/job/stop", {})[0] == 200
        job, _ = srv.wait_job()
        assert not job["running"]

        # Un VI exécuté depuis sa face-avant : ses boîtes sur la face-avant.
        code, res = srv.post("/api/face/run", {"project": "Boites", "vi": "Main", "values": {}, "dialogs": True})
        assert code == 200 and res.get("job"), res
        _, st = attend_etat(srv, lambda s, v: "dialog" in s, delai=180)
        assert st["dialog"] == MESSAGE and st["done"] is False
        with open(os.path.join(str(tmp_path), "Boites", "build", "face", "face_Main", "init.json"), encoding="utf-8") as f:
            assert json.load(f)["dialogs"] is True
        assert srv.post("/api/face/answer", {"id": 9, "button": 0})[1] == {"ok": False, "error": "cette boîte n'attend plus de réponse"}
        assert srv.post("/api/face/answer", {"id": 1, "button": 0})[1] == OUI
        _, st = attend_etat(srv, lambda s, v: s.get("dialog", {}).get("id") == 2)
        assert st["dialog"] == QUESTION
        assert srv.post("/api/face/answer", {"id": 2, "button": 0})[1] == OUI
        _, st = attend_etat(srv, lambda s, v: s.get("dialog", {}).get("id") == 3)
        assert st["dialog"] == SAISIE
        assert srv.post("/api/face/answer", {"id": 3, "button": 1, "text": "x"})[1] == OUI
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        assert (valeurs["oui"], valeurs["nom"], valeurs["valide"]) == (True, "personne", False) and "dialog" not in st
        job, sortie = srv.wait_job()
        assert job["ok"] and not any("Prêt ?" in e["t"] for e in sortie)                       # rien n'est passé par la console
        # La page ne dit pas qu'elle sait les montrer : la console, où l'outil relaie ce qu'on tape.
        code, res = srv.post("/api/face/run", {"project": "Boites", "vi": "Main", "values": {}})
        assert code == 200 and res.get("job"), res
        limite, vu, since = time.time() + 60, [], 0
        while time.time() < limite and not any("Continuer ? (o/n)" in e["t"] for e in vu):
            _, st = srv.get(f"/api/job?since={since}")
            vu += st["entries"]
            since = st["next"]
            time.sleep(0.05)
        assert any("Banc : Prêt ?" in e["t"] for e in vu), vu[-4:]
        with open(os.path.join(str(tmp_path), "Boites", "build", "face", "face_Main", "init.json"), encoding="utf-8") as f:
            assert "dialogs" not in json.load(f)
        assert srv.post("/api/job/input", {"text": "n\nLéa\n"})[0] == 200
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        assert (valeurs["oui"], valeurs["nom"], valeurs["valide"]) == (False, "Léa", True)
        srv.wait_job()


def test_exemple(tmp_path, lance):
    """DemoIHM, le banc de mesure. Une boîte demande le nom de l'opérateur ; la tension suit la consigne et le voyant la
    tolérance, réglées pendant la boucle ; « Relever » ajoute la tension aux relevés, un appui, un relevé ; « Arrêter »
    finit la boucle : le message de fin compte les relevés, puis la fenêtre se ferme. « Annuler » à la saisie du nom : un
    seul tour. La fenêtre fermée en pleine boucle : la commande d'arrêt, et le programme finit de lui-même, sans attendre
    de réponse à son message. Sans IHM, le même projet est un programme de console."""
    d = str(tmp_path / "DemoIHM")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0, out
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    # 0.62 : sa zone se met à l'échelle de la fenêtre, qui s'ouvre à la taille de la zone.
    assert vi["format"] == 44 and vi["panel"]["ihm"]["fit"] == "scale" and "start" not in vi["panel"]["ihm"]
    construit(d)
    exe = programme(d)
    pres = lambda x, consigne: abs(x - consigne) <= 0.1501            # la tension : la consigne, à 0,15 V près
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})   # un bouton armé, comme le dit la page
    i = lance(exe, env=VITE)
    b = i.boite()
    assert (b["kind"], b["title"], b["text"], b["value"], b["buttons"], b["cancel"]) == ("input", "Banc de mesure", "Nom de l'opérateur", "anonyme", ["Valider", "Annuler"], True)
    time.sleep(0.3)
    assert i.etat(0)["values"]["v11"] == 0                               # la boucle attend le nom
    assert i.repond(b["id"], 0, "Zoé") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v11", 0) >= 3)
    assert i.valeurs["v8"] == "Zoé" and pres(i.valeurs["v5"], 5) and i.valeurs["v7"] == [] and i.dernier["done"] is False
    assert i.regle("v1", 8)[1]["ok"] is True and i.regle("v2", 1)[1]["ok"] is True
    i.attend(lambda p: pres(p.valeurs["v5"], 8) and p.valeurs["v6"] is True)
    assert i.regle("v2", 0)[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v6"] is False)
    for n in (1, 2):
        assert appuie(i, "v3")[1]["ok"] is True
        i.attend(lambda p: len(p.valeurs["v7"]) == n)
    time.sleep(0.35)                                                     # trois tours de plus : pas d'autre relevé
    assert len(i.etat(0)["values"]["v7"]) == 2 and all(pres(x, 8) for x in i.valeurs["v7"]) and i.valeurs["v3"] is False
    assert appuie(i, "v4")[1]["ok"] is True
    b = i.boite()
    assert (b["kind"], b["title"], b["text"], b["buttons"]) == ("message", "Banc de mesure", "Essai terminé : 2 relevé(s), opérateur « Zoé ».", ["OK"])
    assert i.repond(b["id"], 0) == (200, OUI)
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0 and "dialog" not in i.dernier
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Zoé" and i.sorties[2] == "dans la tolérance = false" and len(i.sorties) == 4, i.sorties
    # « Annuler » : le nom de départ, un seul tour, le message.
    i = lance(exe, env=VITE)
    assert i.repond(i.boite()["id"], 1) == (200, OUI)
    b = i.attend(lambda p: p.dernier.get("dialog", {}).get("kind") == "message").dernier["dialog"]
    assert b["text"] == "Essai terminé : 0 relevé(s), opérateur « anonyme »." and i.valeurs["v11"] == 1
    assert i.repond(b["id"], 0) == (200, OUI)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    # La fenêtre fermée en pleine boucle.
    i = lance(exe, env=VITE)
    assert i.repond(i.boite()["id"], 0, "Léa") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v11", 0) >= 3)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Léa" and i.sorties[3] == "relevés = []", i.sorties
    # Sans IHM : la console ; « arrêter » est une option de la ligne de commande, comme toute entrée du VI principal.
    construit(d, "--sans-ihm")
    r = subprocess.run([exe, "--arreter=true"], input="Zoé\n", capture_output=True, text=True, timeout=30)
    lignes = r.stdout.splitlines()
    assert r.returncode == 0 and lignes[0] == "Banc de mesure : Nom de l'opérateur [anonyme] Banc de mesure : Essai terminé : 0 relevé(s), opérateur « Zoé »." and lignes[1] == "opérateur = Zoé", r.stdout
    assert lignes[4] == "relevés = []" and len(lignes) == 5 and r.stderr == ""
