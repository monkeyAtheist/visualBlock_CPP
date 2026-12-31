"""La fenêtre de bureau d'une vue dessinée (après la 0.62) : le programme crée et dessine sa fenêtre lui-même, avec SDL3 et
Dear ImGui, sans navigateur ni serveur local. Le designer, le modèle et les variables sont ceux de la vue web ; seul un
réglage de la fenêtre change (« kind » : « desktop »).

Ce que l'outil en lit et en écrit (le réglage et les options de la fenêtre : la croix, la taille fixe, le déplacement, le
premier plan), ce qu'il dit de ce qui ne vit que dans un navigateur, ce qu'il génère (vue.json et les images compilés dans
le programme, le runtime resources/desktop_transport.cpp), comment il compile (Dear ImGui et le runtime une fois par poste,
dans son cache ; SDL3 liée ; la notice des licences à côté de l'exécutable) et ce qui l'en empêche.

Puis le programme lui-même, sur un écran qui n'existe pas (Xvfb, tenu par openbox) : il est joué par un scénario que le
runtime lit (FILAIRE_BUREAU_SCRIPT : un geste par ligne, des attentes, des relevés de l'état de la fenêtre en JSON) — chaque
sorte d'élément et de valeur, les écrans, le clavier, les boîtes de dialogue, la fin du diagramme, la fermeture, les options
de la fenêtre, les thèmes, l'échelle ; et par de vrais événements (xdotool) pour ce qu'un scénario ne prouve pas ; la
fenêtre redessinée hors de sa boucle pendant que le diagramme écrit. Les cadrans, les barres et les interrupteurs du
28 décembre : leurs échelles, comparées à celles que web/js/scale.js calcule sous Node, leur dessin là où un pixel est sûr,
leurs gestes, leurs polices. Ce qu'un vrai Windows a montré le 30 décembre : la hauteur d'une police telle qu'il la lit, la
fenêtre qui passe sur un écran d'une autre échelle. Enfin l'exemple DemoTableauDeBord réglé « de bureau », et l'exemple
DemoVueBureau.

Il faut SDL3 compilée pour ce poste, un écran virtuel et son gestionnaire de fenêtres ; sans eux, les essais qui compilent
ou lancent un programme sont sautés :

    bash tools/construire-sdl.sh                      # une fois par poste : deux minutes
    apt-get install xvfb openbox xdotool x11-utils
    python3 -m pytest tests/test_vue_bureau.py

Là où SDL ne trouve pas d'OpenGL, il dessine sans la carte graphique (« SDL_RENDER_DRIVER=software » le demande, pour
l'essayer ailleurs) : un trait arrondi y tombe un demi-point plus tôt, une transparence s'y arrondit autrement. Un essai qui
lit des points laisse donc un point de marge au bord d'un trait, et deux tons à une transparence.

Le tableur et l'arbre ont leur suite, tests/test_vue_bureau_tableur.py, qui se sert de l'écran et du pilote d'ici.

Sous Windows, par Wine : tests/test_windows.py (l'outil de Windows compile un programme à fenêtre de bureau, qui s'exécute).
Ce que ces essais ne voient pas : un vrai Windows, sa carte graphique (Direct3D 11), ses polices, un écran à haute densité.
"""
import ast
import importlib.util
import json
import math
import os
import platform
import random
import re
import select
import shutil
import struct
import subprocess
import textwrap
import time
import types
import zlib

import pytest

from harness import BINARY, DEV_ARGS, ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_evenements import cadre, ecoute
from test_gestes import AVERTIS, attentif, avertit, banc_dessine, geste, principal as principal_des_gestes, rappel as rappel_des_gestes
from test_methodes import ELEMENTS_A_L_ECRAN, FENETRE, ORDRES_A_L_ECRAN, banc as banc_des_methodes, banc_a_l_ecran, methode, repart
from test_proprietes import prop, tourne as tourne_des_proprietes
from test_rappels import BARRE, CHOISIES, EN_COMMANDE, FEUILLETS, GLOBALES, PAGES, banc as banc_des_rappels, dessin, execute as execute_l_ihm, quitter
from test_structures import struct as cadres
from test_face_avant import TYPES, boucle, genere, projet
from test_globales_ihm import globales
from test_ihm import demandes, dialogues, erreur
from test_variables import const, rd, var, wr
from test_vue_conteneurs import tenus
from test_vue_dessinee import FICHIERS, MODELE, dessine
from test_vue_web import POINT_PNG, compteur, fichiers_de, lit, verifie, vue, vue_json

TIERS = os.path.join(ROOT, "tiers")
# Où le compilateur trouve les en-têtes des deux bibliothèques : en « -isystem », ce sont les nôtres qu'on contrôle.
TIERS_EN_TETES = [x for sous in (("sdl3", "include"), ("imgui",), ("imgui", "backends")) for x in ("-isystem", os.path.join(TIERS, *sous))]
# Ce que l'outil demande de Dear ImGui (kDefines, src/tiers.cpp).
MACROS = "-DIMGUI_DISABLE_DEMO_WINDOWS -DIMGUI_DISABLE_DEBUG_TOOLS -DIMGUI_DISABLE_OBSOLETE_FUNCTIONS -DIMGUI_DISABLE_WIN32_FUNCTIONS -DIMGUI_USE_WCHAR32"
VUE = "L'IHM « principale »"


def cache_du_poste():
    """Où le poste garde ce qu'il compile des bibliothèques tierces, comme l'outil le cherche (src/tiers.cpp)."""
    return os.environ.get("FILAIRE_CACHE_TIERS") or os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "filaire", "tiers")


MACHINE = {"amd64": "x86_64", "arm64": "aarch64"}.get(platform.machine().lower(), platform.machine().lower())


def sdl_du_poste():
    """La bibliothèque SDL3 de ce poste, que tools/construire-sdl.sh construit ; None si elle n'y est pas."""
    for base in (TIERS, cache_du_poste()):
        chemin = os.path.join(base, "sdl3", "linux-" + MACHINE, "libSDL3.a")
        if os.path.isfile(chemin):
            return chemin
    return None


SDL = sdl_du_poste()
avec_sdl = pytest.mark.skipif(not SDL, reason="il faut SDL3 compilée pour ce poste : bash tools/construire-sdl.sh")
a_l_ecran = pytest.mark.skipif(not SDL or not (shutil.which("xvfb-run") and shutil.which("openbox")),
                               reason="il faut SDL3 compilée pour ce poste (bash tools/construire-sdl.sh), xvfb-run et openbox")
avec_xdotool = pytest.mark.skipif(not SDL or not (shutil.which("xvfb-run") and shutil.which("openbox") and shutil.which("xdotool")),
                                  reason="il faut SDL3 compilée pour ce poste (bash tools/construire-sdl.sh), xvfb-run, openbox et xdotool")


def outil(*args, env=None, delai=300):
    """L'outil, comme test_core.cli, avec des variables d'environnement en plus : (code, ce qu'il a écrit)."""
    r = subprocess.run([BINARY, args[0], *DEV_ARGS, *args[1:]], capture_output=True, text=True, timeout=delai, env=dict(os.environ, **(env or {})))
    return r.returncode, r.stdout + r.stderr


def bureau(modele, **fenetre):
    """Le même modèle, dans une fenêtre de bureau, avec ses réglages."""
    return {**modele, "window": {**modele.get("window", {}), "kind": "desktop", **fenetre}}


def fenetre_de(d, **reglages):
    """Change des réglages de la fenêtre dans le modèle du projet ; None en retire un."""
    chemin = os.path.join(d, "ihm", "principale", "vue.ihm.json")
    with open(chemin, encoding="utf-8") as f:
        modele = json.load(f)
    for cle, valeur in reglages.items():
        if valeur is None:
            modele["window"].pop(cle, None)
        else:
            modele["window"][cle] = valeur
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(modele, f, ensure_ascii=False)
    return d


def fichiers_generes(d):
    return sorted(os.listdir(os.path.join(d, "build", "gen")))


# Ce que l'outil génère pour le compteur d'essai, selon sa fenêtre : celle d'un navigateur, puis celle de bureau.
RUNTIME = ["fl_algebra.h", "fl_analysis.h", "fl_bytes.h", "fl_files.h", "fl_http.h", "fl_json.h", "fl_panel.h", "fl_runtime.h", "fl_signal.h", "fl_sync.h", "fl_text.h"]
GEN_WEB = sorted(["CMakeLists.txt", "main.cpp", "face_Main.cpp", "face_Main.h", "fl_ihm_page.cpp", "panel_transport.h", "panel_events.h", "panel_transport.cpp", "ihm_transport.h", "ihm_transport.cpp",
                  "disk_transport.h", "frame_transport.h", "link_transport.h", "link_transport.cpp", "fl_link.h", *RUNTIME])
GEN_BUREAU = sorted(["CMakeLists.txt", "main.cpp", "face_Main.cpp", "face_Main.h", "fl_ihm_page.cpp", "panel_transport.h", "panel_events.h", "fl_desktop.h", "desktop_transport.h", "desktop_transport.cpp",
                     "disk_transport.h", "frame_transport.h", *RUNTIME])
IMAGES = ["image_transport.h", "image_codecs.cpp"]


# --- le réglage, dans le modèle --------------------------------------------------------------------------------------------

def test_le_reglage_et_les_options_de_la_fenetre(tmp_path):
    """« window.kind » vaut « desktop », ou ne se dit pas : la fenêtre est alors celle du navigateur. Les options de la
    fenêtre de bureau se disent par ce qui les distingue du cas ordinaire — « closable », « resizable », « movable » :
    false ; « top » : true — et se gardent quelle que soit la fenêtre : on revient à la fenêtre de bureau sans les refaire.
    Le format du modèle ne monte pas : une vue dessinée reste au format 2, comme pour « theme »."""
    d = dessine(tmp_path, [])
    with Server(workspace=str(tmp_path)) as srv:
        def enregistre(fenetre):
            code, res = srv.post("/api/view/save", {"project": "Compteur", "model": {"window": fenetre, "items": []}, "digest": ""})
            assert code == 200 and res["ok"] is True, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))

        # Tout ce qui se règle, dans l'ordre où l'outil l'écrit.
        modele = enregistre({"top": True, "movable": False, "resizable": False, "closable": False, "kind": "desktop", "h": 300, "w": 500})
        assert modele == {"format": 2, "window": {"w": 500, "h": 300, "kind": "desktop", "closable": False, "resizable": False, "movable": False, "top": True}, "items": []}
        assert '"window": {"w": 500, "h": 300, "kind": "desktop", "closable": false, "resizable": false, "movable": false, "top": true}' in lit(d, "ihm", "principale", "vue.ihm.json")
        # Le cas ordinaire ne se dit pas ; ce qui n'est pas un booléen non plus ; une autre sorte de fenêtre est celle du navigateur.
        assert enregistre({"w": 500, "h": 300, "kind": "web", "closable": True, "resizable": True, "movable": True, "top": False})["window"] == {"w": 500, "h": 300}
        assert enregistre({"w": 500, "h": 300, "kind": "sdl", "closable": 0, "resizable": "non", "movable": None, "top": "oui"})["window"] == {"w": 500, "h": 300}
        assert enregistre({"w": 500, "h": 300, "kind": "Desktop"})["window"] == {"w": 500, "h": 300}
        # Dans la fenêtre du navigateur, les options restent écrites : elles attendent qu'on y revienne.
        assert enregistre({"w": 500, "h": 300, "closable": False, "top": True})["window"] == {"w": 500, "h": 300, "closable": False, "top": True}
        # Avec les autres réglages de la fenêtre, et des écrans : le format est celui que les écrans demandent.
        code, res = srv.post("/api/view/save", {"project": "Compteur", "digest": "", "model": {
            "window": {"title": "Banc", "w": 500, "h": 300, "start": "maximized", "fit": "scale", "end": "close", "stop": "arrêter", "theme": "dark", "kind": "desktop", "top": True},
            "screens": [{"id": "a", "title": "A"}, {"id": "b", "title": "B"}], "items": []}})
        assert code == 200, res
        modele = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
        assert modele["format"] == 3 and modele["window"]["kind"] == "desktop" and modele["window"]["top"] is True and modele["window"]["theme"] == "dark"
        assert list(modele["window"])[-2:] == ["kind", "top"]


# --- ce que l'outil génère -------------------------------------------------------------------------------------------------

def test_ce_que_l_outil_genere(tmp_path):
    """Pour une fenêtre de bureau, le programme n'emporte ni la page, ni ses modules, ni le serveur local, ni de quoi
    chercher un navigateur : vue.json — le même qu'une page recevrait, avec « desktop » et les options de la fenêtre — et
    les images que ses éléments nomment, compilés dans fl_ihm_page.cpp ; le runtime de la fenêtre (desktop_transport.cpp),
    qui rend en mémoire ce que panel_transport.h déclare ; fl_desktop.h. Le point d'entrée tient en un appel : la fenêtre
    garde le premier fil, le diagramme a le sien, et aucune variable de plus n'y est déclarée. Le code généré se compile
    sans un avertissement. Revenir à la fenêtre du navigateur rend ce qui était généré avant, à l'octet près."""
    web = compteur(tmp_path, MODELE, FICHIERS, nom="Web")
    assert cli("gen", web)[0] == 0 and fichiers_generes(web) == GEN_WEB
    avant = {nom: lit(web, "build", "gen", nom) for nom in GEN_WEB}
    v_web = vue_json(web)

    d = compteur(tmp_path, bureau(MODELE, closable=False, resizable=False, movable=False, top=True), FICHIERS)
    code, out = cli("gen", d)
    assert code == 0, out
    assert fichiers_generes(d) == sorted(GEN_BUREAU + IMAGES)                 # la vue a une image : de quoi la décoder
    principal = genere(d, "main.cpp")
    assert principal.splitlines()[0].endswith("exécute le VI principal « Main », dont l'IHM « principale » est l'IHM du programme, dans une fenêtre de bureau.")
    assert principal.index("#define FLRT_DESKTOP_IMAGES") < principal.index('#include "fl_desktop.h"')
    assert "const fl::panel::Asset* ihm_page(std::size_t& count);" in principal
    assert '    return flrt::panel_desktop("Compteur", &flrt::ihm_page, &flrt::desktop_decode, nullptr, nullptr, [&]() {\n        flp::vi_Main(' in principal
    for absent in ("fl::panel::Ihm", "panel_window", "panel_close", "ihm_transport", "pageCount", "kPanel"):
        assert absent not in principal, absent
    # Les sorties s'écrivent encore à la fin du diagramme, dans son fil.
    assert principal.endswith('        flp::vi_Main(gain, total, pas, arreter, produit, tours);\n\n        flrt::show("produit", produit.get());\n        flrt::show("tours", tours.get());\n'
                              '        flrt::show("total", total.get());\n    });\n}\n')
    page = genere(d, "fl_ihm_page.cpp")
    assert "vue.json, ce que l'outil sait de l'IHM « principale » (ihm/principale), et les images qu'elle nomme." in page.splitlines()[0]
    servis = fichiers_de(page)
    assert list(servis) == ["vue.json", "logo.png"] and servis["logo.png"] == ("image/png", POINT_PNG)
    v = vue_json(d)
    # La même description que pour la fenêtre du navigateur, avec les réglages de la fenêtre de bureau ; sans la feuille de
    # style ni le script de l'utilisateur (« own »), qu'elle ne lit pas.
    assert v == {**v_web, "project": "Compteur", "desktop": True, "closable": False, "resizable": False, "movable": False, "top": True, "own": []} and v_web["own"] == ["perso.css", "perso.js"]
    cmake = genere(d, "CMakeLists.txt")
    assert "  desktop_transport.cpp\n  image_codecs.cpp\n)" in cmake and "panel_transport.cpp" not in cmake and "WIN32_EXECUTABLE ON" in cmake
    assert 'set(FILAIRE_TIERS "" CACHE PATH' in cmake and '"${FILAIRE_TIERS}/imgui/backends/imgui_impl_sdlrenderer3.cpp"' in cmake and "find_package(Threads REQUIRED)" in cmake
    strict(d, *TIERS_EN_TETES, *MACROS.split(), only=("main.cpp", "face_Main.cpp", "fl_ihm_page.cpp", "desktop_transport.cpp"))
    # Le runtime copié est celui de l'outil.
    for nom in ("desktop_transport.cpp", "desktop_transport.h", "fl_desktop.h"):
        assert lit(d, "build", "gen", nom) == lit(ROOT, "resources", nom), nom

    # Sans image ni icône : ni codec, ni la macro qui les amène.
    sans = dessine(tmp_path, [x for x in MODELE["items"] if x["kind"] != "image"], nom="SansImage", window={**MODELE["window"], "kind": "desktop"})
    assert cli("gen", sans)[0] == 0 and fichiers_generes(sans) == GEN_BUREAU
    principal = genere(sans, "main.cpp")
    assert "FLRT_DESKTOP_IMAGES" not in principal and '&flrt::ihm_page, nullptr, nullptr, nullptr, [&]() {' in principal
    assert list(fichiers_de(genere(sans, "fl_ihm_page.cpp"))) == ["vue.json"]
    v = vue_json(sans)
    assert v["desktop"] is True and all(k not in v for k in ("closable", "resizable", "movable", "top"))

    # D'une fenêtre à l'autre dans le même projet. Le dossier généré garde ce qui sert au programme d'un VI exécuté seul,
    # qui le partage (le serveur de la face-avant, de quoi ouvrir sa fenêtre) : rien de tout cela n'est compilé ni lié ici.
    fenetre_de(web, kind="desktop")
    assert cli("gen", web)[0] == 0
    assert fichiers_generes(web) == sorted(GEN_BUREAU + IMAGES + ["panel_transport.cpp", "ihm_transport.h", "ihm_transport.cpp"])
    cmake = genere(web, "CMakeLists.txt")
    assert "panel_transport.cpp" not in cmake and "ihm_transport" not in cmake and "link_transport" not in cmake
    # Retour à la fenêtre du navigateur : rien ne reste de l'autre, et tout est comme avant, à l'octet près.
    fenetre_de(web, kind=None)
    assert cli("gen", web)[0] == 0 and fichiers_generes(web) == GEN_WEB
    assert {nom: lit(web, "build", "gen", nom) for nom in GEN_WEB} == avant and vue_json(web) == v_web


def test_l_icone_et_les_images(tmp_path):
    """Le programme emporte les images que ses éléments nomment et que sa fenêtre sait lire (PNG, BMP, JPEG), une fois
    chacune, et l'icône de la vue (favicon.ico) ; rien d'autre du dossier. Une image d'un autre format (SVG, GIF, WebP) est
    dite en avertissement : un cadre vide tient sa place. Une icône seule suffit à amener les codecs."""
    items = [{"id": "a", "kind": "image", "x": 0, "y": 0, "src": "logo.png"}, {"id": "b", "kind": "image", "x": 50, "y": 0, "src": "logo.png"},
             {"id": "c", "kind": "image", "x": 100, "y": 0, "src": "img/photo.JPG"}, {"id": "d", "kind": "image", "x": 150, "y": 0, "src": "plan.svg"},
             {"id": "e", "kind": "image", "x": 200, "y": 0, "src": "anime.gif"}, {"id": "f", "kind": "image", "x": 250, "y": 0, "src": "absente.png"},
             {"id": "g", "kind": "image", "x": 300, "y": 0}]
    fichiers = {"logo.png": POINT_PNG, "img/photo.JPG": b"\xff\xd8\xff", "plan.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>", "anime.gif": b"GIF89a", "autre.bmp": b"BM",
                "favicon.ico": b"\0\0\1\0", "notes.txt": "rien"}
    d = dessine(tmp_path, items, fichiers, window={"w": 400, "h": 200, "kind": "desktop"})
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == []
    assert f"{VUE} : l'image « d » (« plan.svg ») ne se dessine pas dans une fenêtre de bureau, qui lit les images PNG, BMP et JPEG. Un cadre vide tient sa place." in avertissements
    assert f"{VUE} : l'image « e » (« anime.gif ») ne se dessine pas dans une fenêtre de bureau, qui lit les images PNG, BMP et JPEG. Un cadre vide tient sa place." in avertissements
    assert not any("« a »" in x or "« c »" in x for x in avertissements)
    assert cli("gen", d)[0] == 0
    servis = fichiers_de(genere(d, "fl_ihm_page.cpp"))
    assert sorted(servis) == ["favicon.ico", "img/photo.JPG", "logo.png", "vue.json"] and list(servis)[0] == "vue.json"
    assert vue_json(d)["icon"] == "favicon.ico"
    assert fichiers_generes(d) == sorted(GEN_BUREAU + IMAGES)
    seule = dessine(tmp_path, [{"id": "t", "kind": "label", "x": 0, "y": 0, "text": "Rien"}], {"favicon.ico": b"\0\0\1\0"}, nom="Icone", window={"w": 400, "h": 200, "kind": "desktop"})
    assert cli("gen", seule)[0] == 0 and fichiers_generes(seule) == sorted(GEN_BUREAU + IMAGES) and "#define FLRT_DESKTOP_IMAGES" in genere(seule, "main.cpp")


def test_ce_qui_ne_vit_que_dans_un_navigateur(tmp_path):
    """La feuille de style et le script de l'utilisateur, un bloc de HTML : la fenêtre de bureau n'a pas de navigateur, et
    l'onglet « Erreurs » le dit en avertissement — rien n'empêche de compiler. Une vue dont la page est écrite à la main ne
    peut pas avoir de fenêtre de bureau : c'est une erreur, qui dit quoi faire. Dans la fenêtre du navigateur, rien de tout
    cela ne se dit. Ce que le programme sait de sa vue (vue.json) ne nomme la feuille et le script que pour la fenêtre du
    navigateur : l'aperçu d'une vue à fenêtre de bureau, joué dans un navigateur, ne les charge donc pas."""
    d = compteur(tmp_path, bureau(MODELE), FICHIERS)
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == []
    assert avertissements == [
        "ihm/principale/perso.css : la fenêtre de bureau n'a pas de navigateur, cette feuille de style ne s'y applique pas.",
        "ihm/principale/perso.js : la fenêtre de bureau n'a pas de navigateur, ce script ne s'y exécute pas.",
        f"{VUE} : le bloc de HTML « bloc » ne se dessine pas dans une fenêtre de bureau, qui n'a pas de navigateur. Un cadre vide tient sa place."]
    web = compteur(tmp_path, MODELE, FICHIERS, nom="Web")
    assert verifie(web) == (0, [], [])
    assert cli("gen", d)[0] == 0 and cli("gen", web)[0] == 0
    assert (vue_json(d)["own"], vue_json(web)["own"]) == ([], ["perso.css", "perso.js"])
    # Une page écrite à la main.
    page = compteur(tmp_path, {"format": 1, "window": {"w": 500, "h": 380, "kind": "desktop"}, "page": "index.html", "vars": []}, None, nom="Page")
    code, erreurs, avertissements = verifie(page)
    assert code != 0 and erreurs == [f"{VUE} demande une fenêtre de bureau, que le programme dessine lui-même d'après les éléments de la vue : sa page écrite à la main, "
                                     "« index.html », ne s'y montre pas. Choisissez la fenêtre du navigateur dans la fiche de la vue, ou dessinez la vue."]
    code, out = cli("build", page)
    assert code != 0 and "ne s'y montre pas" in out and not os.path.exists(os.path.join(page, "build", "bin"))


def test_tout_ce_que_pose_le_designer_se_verifie_sans_remarque(tmp_path):
    """Ce que le designer pose et ce qu'il règle, la fenêtre de bureau le dessine : une vue qui a un panneau, des onglets, une
    barre de menus, des éléments grisés, invisibles, dont les lettres, le fond, la bordure sont réglés, se vérifie avec elle
    comme avec la fenêtre du navigateur, sans une remarque ; et un nœud « Propriétés » qui écrit ces réglages aussi, par la
    variable, par le nom de l'élément, pour une variable globale."""
    elements = [{"id": "cadre", "kind": "frame", "x": 10, "y": 300, "w": 200, "h": 60, "text": "Essai", "fill": "#eef2f6"},
                {"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 640, "h": 30, "dock": "top", "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir"}]}]},
                {"id": "boite", "kind": "panel", "x": 10, "y": 40, "w": 300, "h": 200, "text": "Réglages", "border": "blue"},
                {"id": "gain", "kind": "slider", "var": "gain", "in": "boite", "x": 10, "y": 10, "dimmed": True},
                {"id": "onglets", "kind": "tabs", "x": 330, "y": 40, "w": 300, "h": 200, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
                {"id": "produit", "kind": "bar", "var": "produit", "in": "onglets", "page": "deux", "x": 10, "y": 10},
                {"id": "sous", "kind": "label", "x": 220, "y": 300, "text": "Essai", "size": 14, "italic": True, "font": "Georgia"},
                {"id": "tours", "kind": "field", "var": "tours", "x": 330, "y": 300, "radius": 0, "fill": "#eef2f6", "borderWidth": 2, "border": "blue", "labelInk": "green", "size": 18, "bold": True,
                 "ink": "red", "invisible": True}]
    for nom, fenetre in (("Bureau", {"kind": "desktop"}), ("Web", {})):
        assert verifie(dessine(tmp_path, elements, nom=nom, format=6, window={"w": 640, "h": 400, **fenetre})) == (0, [], []), nom
    noeuds, fils, variables, _ = boucle()
    noeuds = noeuds + [const("oui", "bool", True, 700, 20), const("dix", "f64", 10, 700, 60), const("vingt", "i32", 20, 700, 100),
                       prop("PG", 860, 20, ["=dimmed", "=max", "invisible"], {"var": "gain"}), prop("PT", 860, 140, ["=size", "=italic"], {"element": "titre"}),
                       prop("PN", 860, 240, ["=invisible"], {"global": "g1"}), prop("PB", 860, 320, ["=dimmed", "=text"], {"element": "boite"}), const("mot", "string", "Réglages", 700, 320)]
    fils = fils + [wire(901, ("oui", "out"), ("PG", "=dimmed")), wire(902, ("dix", "out"), ("PG", "=max")), wire(903, ("vingt", "out"), ("PT", "=size")),
                   wire(904, ("oui", "out"), ("PT", "=italic")), wire(905, ("oui", "out"), ("PN", "=invisible")), wire(906, ("oui", "out"), ("PB", "=dimmed")), wire(907, ("mot", "out"), ("PB", "=text"))]
    poses = [{"id": "titre", "kind": "label", "x": 10, "y": 10, "text": "Banc", "size": 22}, {"id": "boite", "kind": "panel", "x": 10, "y": 60, "w": 240, "h": 160, "text": "Commandes"},
             {"id": "gain", "kind": "slider", "var": "gain", "in": "boite", "x": 10, "y": 10}, {"id": "niveau", "kind": "tank", "var": "g1", "x": 300, "y": 10}]
    d = vue(projet(tmp_path, {"Main": (noeuds, fils, variables)}, nom="Ecrits"), {"format": 5, "items": poses, "window": {"w": 640, "h": 400, "kind": "desktop"}}, {})
    assert cli("check", globales(d, [{"id": "g1", "name": "niveau", "type": "f64", "default": 1}])) == (0, "Projet « Ecrits » : 1 VI, aucune erreur.\n")


def test_sans_ihm_et_un_vi_seul(tmp_path):
    """« --sans-ihm » génère le programme de console, sans rien de la fenêtre de bureau ni des bibliothèques tierces ; un
    VI exécuté seul (« --face ») garde sa face-avant, que l'éditeur montre : la fenêtre de bureau est celle du programme."""
    d = compteur(tmp_path, bureau(MODELE), FICHIERS)
    code, out = cli("gen", d, "--sans-ihm")
    assert code == 0, out
    generes = fichiers_generes(d)
    assert not any(f in generes for f in ("desktop_transport.cpp", "fl_desktop.h", "fl_ihm_page.cpp", "image_codecs.cpp")) and "FILAIRE_TIERS" not in genere(d, "CMakeLists.txt")
    assert "panel_desktop" not in genere(d, "main.cpp")
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    generes = fichiers_generes(d)
    assert "desktop_transport.cpp" not in generes and "panel_transport.cpp" in generes and "FILAIRE_TIERS" not in genere(d, "CMakeLists.txt")


def test_les_autres_programmes_ne_changent_pas(tmp_path):
    """Un programme de console, un programme à face-avant, un programme à vue web : rien des bibliothèques tierces n'y
    entre — ni un fichier généré, ni une option du compilateur, ni une ligne de leur CMakeLists.txt."""
    noeuds, fils, variables, elements = boucle()
    console = projet(tmp_path, {"Main": (noeuds, fils, variables)}, nom="Console")
    web = compteur(tmp_path, MODELE, FICHIERS, nom="Web")
    for d in (console, web):
        code, out = outil("build", d)
        assert code == 0, out
        assert not any("desktop" in f or "imgui" in f for f in fichiers_generes(d))
        for mot in ("tiers", "imgui", "SDL", "FILAIRE_TIERS"):
            assert mot not in out and mot not in genere(d, "CMakeLists.txt"), mot
        assert not os.path.exists(os.path.join(d, "build", "bin", os.path.basename(d) + ".licences.txt"))


# --- compiler ---------------------------------------------------------------------------------------------------------------

def test_ce_qui_empeche_de_compiler(tmp_path, monkeypatch):
    """Le dossier « tiers » qui manque, la SDL3 qu'on nomme et qui n'existe pas, celle de ce poste qui n'a pas été
    construite : la compilation le dit d'une phrase, avant toute commande, et ne laisse pas d'exécutable ; l'éditeur
    montre la même phrase. Le code, lui, est généré : rien de tout cela ne l'empêche."""
    d = compteur(tmp_path, bureau(MODELE), FICHIERS)
    vide = str(tmp_path / "vide")
    os.makedirs(vide)
    absente = str(tmp_path / "ailleurs" / "libSDL3.a")
    sans_tiers = ("La fenêtre de bureau demande Dear ImGui et SDL3, que Filaire garde dans son dossier « tiers » : celui que nomme FILAIRE_TIERS, " + vide +
                  ", ne les contient pas. Laissez l'outil dans le dossier de Filaire, ou nommez ce dossier « tiers » dans la variable d'environnement FILAIRE_TIERS")
    cas = [({"FILAIRE_TIERS": vide}, sans_tiers),
           ({"FILAIRE_SDL": absente}, "La variable d'environnement FILAIRE_SDL nomme la bibliothèque SDL3 à lier, « " + absente + " », qui n'existe pas")]
    if not os.path.isfile(os.path.join(TIERS, "sdl3", "linux-" + MACHINE, "libSDL3.a")):
        cas.append(({"FILAIRE_CACHE_TIERS": vide, "FILAIRE_SDL": ""},
                    f" ni dans le cache du poste ({vide}). Sous Linux, tools/construire-sdl.sh la construit ; ou nommez-la dans la variable d'environnement FILAIRE_SDL"))
    for env, attendu in cas:
        code, out = outil("build", d, env=env)
        assert code == 1 and out.rstrip().endswith(attendu) and "\nErreur : " in out, out
        assert not re.search(r"^  \S", out, re.M), out                        # aucune commande n'a été lancée
        assert not os.path.exists(os.path.join(d, "build", "bin", "Compteur"))
        assert outil("gen", d, env=env)[0] == 0
    if len(cas) == 3:
        assert f"demande SDL3 compilée pour ce compilateur (" in out and f"« linux-{MACHINE} ») : Filaire la livre pour « mingw-x86_64 », et ne trouve sdl3/linux-{MACHINE}/libSDL3.a ni dans son dossier « tiers » (" in out
    # Dans l'éditeur : « Exécuter » rend la même phrase à la console, et rien n'est lancé.
    monkeypatch.setenv("FILAIRE_TIERS", vide)
    with Server(workspace=str(tmp_path)) as srv:
        code, res = srv.post("/api/build", {"project": "Compteur", "run": True})
        assert code == 200 and res["ok"], res
        etat, lignes = srv.wait_job()
        assert etat["ok"] is False and [x["t"] for x in lignes if x["k"] == "err"] == ["Erreur : " + sans_tiers + "."], lignes
        assert not any(x["k"] in ("cmd", "out") for x in lignes)


def test_ce_que_l_outil_demande_au_compilateur_sous_windows(tmp_path):
    """La branche Windows de ce que l'outil demande au compilateur, exécutée contre un faux Windows
    (tests/banc_bureau_windows.cpp) ; rien n'est lancé. Le cache du poste est %LOCALAPPDATA%\\Filaire\\Tiers. Avec g++ ou
    clang++ de MinGW-w64 : Dear ImGui et le runtime de la fenêtre vont dans un dossier du cache propre au compilateur —
    un autre g++, un autre dossier —, SDL3 est celle que Filaire livre, suivie des bibliothèques de Windows qu'elle
    demande, et le programme n'a pas de console. Sans cache, tout va avec les objets du projet. MSVC, un clang++ qui vise
    MSVC, un MinGW pour ARM64 : refusés d'une phrase qui dit quoi faire — même si FILAIRE_SDL nomme une bibliothèque, pour
    MSVC, dont la ligne de commande ne sait pas compiler Dear ImGui."""
    banc = str(tmp_path / "banc")
    src = os.path.join(ROOT, "src")
    r = subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-DFL_FAKE_WINDOWS", "-I", os.path.join(ROOT, "tests", "winstub"), "-I", src,
                        os.path.join(ROOT, "tests", "banc_bureau_windows.cpp"),
                        *[os.path.join(src, source) for source in ("tiers.cpp", "toolchain.cpp", "options.cpp", "json.cpp", "util.cpp")],
                        "-Wl,--unresolved-symbols=ignore-all", "-o", banc], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    lignes = subprocess.run([banc, TIERS], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
    en_tetes = "-I <tiers>/imgui -I <tiers>/imgui/backends -I <tiers>/sdl3/include"
    commun = f"-std=c++17 -O2 {MACROS} {en_tetes}"
    windows = "-lkernel32 -luser32 -lgdi32 -lwinmm -limm32 -lole32 -loleaut32 -lversion -luuid -ladvapi32 -lsetupapi -lshell32"
    cache = "C:/Users/moi/AppData/Local/Filaire/Tiers"
    msvc = ("La fenêtre de bureau ne se compile pas encore avec {} : Filaire livre SDL3 compilée pour MinGW-w64 (g++ ou clang++, 64 bits). Choisissez ce compilateur, ou la "
            "fenêtre du navigateur dans la fiche de la vue")
    sans_tiers = ("La fenêtre de bureau demande Dear ImGui et SDL3, que Filaire garde dans son dossier « tiers » : celui que nomme FILAIRE_TIERS, <tiers>/imgui, ne les contient "
                  "pas. Laissez l'outil dans le dossier de Filaire, ou nommez ce dossier « tiers » dans la variable d'environnement FILAIRE_TIERS")

    def plan(titre, dossier, sdl="<tiers>/sdl3/mingw-x86_64/libSDL3.a"):
        """Les lignes d'un plan dont les objets partagés vont dans ce dossier du cache."""
        ou = f"{cache}/{dossier}"
        return [f"{titre}|projet|-std=c++17 -fwrapv -O2 -I gen -c gen/main.cpp -o obj/release/main.o",
                f"{titre}|partagé|{commun} -c <tiers>/imgui/imgui.cpp -o {ou}/imgui.o",
                f"{titre}|partagé|{commun} -c <tiers>/imgui/imgui_draw.cpp -o {ou}/imgui_draw.o",
                f"{titre}|partagé|{commun} -fwrapv -c gen/desktop_transport.cpp -o {ou}/desktop_transport.o",
                f"{titre}|lien|-o bin/Banc.exe obj/release/main.o {ou}/imgui.o {ou}/imgui_draw.o {ou}/desktop_transport.o {sdl} -static -mwindows {windows}",
                f"{titre}|bibliothèques|{sdl}"]

    # Les dossiers du cache : un par compilateur, par cible et par jeu d'options.
    dossiers = {}
    for ligne in lignes:
        m = re.search(re.escape(cache) + r"/((gcc|clang)-mingw-(x86_64|aarch64)-[0-9a-f]{16})/imgui\.o$", ligne)
        if m and "|partagé|" in ligne:
            dossiers[ligne.split("|")[0]] = m.group(1)
    assert sorted(dossiers) == ["FILAIRE_SDL", "clang++ de MinGW", "g++", "un autre g++"] and len(set(dossiers.values())) == 4, dossiers
    assert dossiers["g++"].startswith("gcc-mingw-x86_64-") and dossiers["clang++ de MinGW"].startswith("clang-mingw-x86_64-") and dossiers["FILAIRE_SDL"].startswith("gcc-mingw-aarch64-")
    assert lignes == [
        "cache|rien|",
        "cache|LOCALAPPDATA|C:\\Users\\moi\\AppData\\Local/Filaire/Tiers",       # « / » : le banc tourne sous Linux
        "cache|FILAIRE_CACHE_TIERS|/poste/cache",
        "dossier|1|<tiers>|",
        "dossier|sources|" + " ".join("<tiers>/imgui/" + x for x in ("imgui.cpp", "imgui_draw.cpp", "imgui_tables.cpp", "imgui_widgets.cpp", "backends/imgui_impl_sdl3.cpp",
                                                                      "backends/imgui_impl_sdlrenderer3.cpp")),
        "dossier|en-têtes|<tiers>/imgui <tiers>/imgui/backends <tiers>/sdl3/include",
        "dossier|macros|" + MACROS.replace("-D", ""),
        "dossier|cache|/poste/cache",
        "dossier vide|" + sans_tiers,
        "cible|x86_64-w64-mingw32|mingw-x86_64", "cible|x86_64-w64-windows-gnu|mingw-x86_64", "cible|aarch64-w64-mingw32|mingw-aarch64", "cible|x86_64-pc-windows-msvc|", "cible|x64|",
        "cible|x86_64-linux-gnu|linux-x86_64", "cible|aarch64-linux-gnu|linux-aarch64", "cible|AMD64-pc-linux-gnu|linux-x86_64", "cible|arm64-apple-darwin23|macos-aarch64",
        "cible|riscv64-unknown-elf|", "cible||",
        "clé|cbf29ce484222325|af63dc4c8601ec8c|85944171f73967e8",
        *plan("g++", dossiers["g++"]),
        *plan("un autre g++", dossiers["un autre g++"]),
        *plan("clang++ de MinGW", dossiers["clang++ de MinGW"]),
        "sans cache|projet|-std=c++17 -fwrapv -O2 -I gen -c gen/main.cpp -o obj/release/main.o",
        f"sans cache|projet|-std=c++17 -fwrapv -O2 -I gen {MACROS} {en_tetes} -c gen/desktop_transport.cpp -o obj/release/desktop_transport.o",
        f"sans cache|partagé|{commun} -c <tiers>/imgui/imgui.cpp -o obj/tiers/imgui.o",
        f"sans cache|partagé|{commun} -c <tiers>/imgui/imgui_draw.cpp -o obj/tiers/imgui_draw.o",
        f"sans cache|lien|-o bin/Banc.exe obj/release/main.o obj/release/desktop_transport.o obj/tiers/imgui.o obj/tiers/imgui_draw.o <tiers>/sdl3/mingw-x86_64/libSDL3.a -static -mwindows {windows}",
        "sans cache|bibliothèques|<tiers>/sdl3/mingw-x86_64/libSDL3.a",
        "ARM64|refus|La fenêtre de bureau demande SDL3 compilée pour ce compilateur (g++ 16.1.0, « mingw-aarch64 ») : Filaire la livre pour « mingw-x86_64 », et ne trouve "
        f"sdl3/mingw-aarch64/libSDL3.a ni dans son dossier « tiers » (<tiers>) ni dans le cache du poste ({cache}). Sous Linux, tools/construire-sdl.sh la construit ; ou nommez-la "
        "dans la variable d'environnement FILAIRE_SDL",
        "MSVC|refus|" + msvc.format("MSVC 2022"),
        "clang++ de MSVC|refus|" + msvc.format("clang++ 20.1.0"),
        *plan("FILAIRE_SDL", dossiers["FILAIRE_SDL"], "<tiers>/sdl3/LICENSE.txt"),
        "FILAIRE_SDL et MSVC|refus|" + msvc.format("MSVC 2022"),
        "FILAIRE_SDL absente|refus|La variable d'environnement FILAIRE_SDL nomme la bibliothèque SDL3 à lier, « D:\\absente\\libSDL3.a », qui n'existe pas",
        "dossier vide|refus|" + sans_tiers,
    ]


@pytest.fixture(scope="module")
def poste(tmp_path_factory):
    """Un poste neuf, dont le cache est vide : la première compilation d'un programme à fenêtre de bureau y range Dear
    ImGui et le runtime de la fenêtre. Faite ici, une fois pour la suite ; ce qu'elle a écrit est gardé pour l'essai qui le
    lit. La SDL3 est celle du poste, nommée à l'outil : le cache des essais n'est pas le sien."""
    racine = tmp_path_factory.mktemp("poste")
    p = types.SimpleNamespace(racine=str(racine), cache=str(racine / "cache"))
    p.env = {"FILAIRE_CACHE_TIERS": p.cache, "FILAIRE_SDL": SDL, "FILAIRE_TIERS": ""}
    p.premier = compteur(p.racine, bureau(MODELE), FICHIERS, nom="Premier")
    debut = time.time()
    p.code, p.sortie = outil("build", p.premier, env=p.env, delai=900)
    p.duree = time.time() - debut
    return p


def construit(poste, d, *options):
    """Compile le projet avec le cache du poste d'essai ; rend son exécutable."""
    code, out = outil("build", d, *options, env=poste.env)
    assert code == 0, out
    return os.path.join(d, "build", "bin", os.path.basename(d))


def objets_du_cache(poste):
    """Les objets de la fenêtre que le poste garde, et leur date : {nom: date}. Ceux du débogage ont leur dossier à eux."""
    dossiers = [x for x in os.listdir(poste.cache) if not os.path.exists(os.path.join(poste.cache, x, "debug_transport.o"))]
    assert len(dossiers) == 1 and re.fullmatch(r"(gcc|clang)-linux-" + MACHINE + r"-[0-9a-f]{16}", dossiers[0]), dossiers
    ou = os.path.join(poste.cache, dossiers[0])
    return {nom: os.stat(os.path.join(ou, nom)).st_mtime_ns for nom in sorted(os.listdir(ou))}


OBJETS = ["desktop_transport.o", "imgui.o", "imgui_draw.o", "imgui_impl_sdl3.o", "imgui_impl_sdlrenderer3.o", "imgui_tables.o", "imgui_widgets.o"]


@avec_sdl
def test_le_poste_compile_une_fois_ce_qui_est_commun(poste, tmp_path):
    """La première compilation sur un poste compile Dear ImGui et le runtime de la fenêtre, et le dit ; leurs objets vont
    dans le cache du poste, un dossier par compilateur, chacun avec l'empreinte de ce que sa compilation a lu. Un autre
    projet ne compile plus que ses trois fichiers ; « tout recompiler » et le mode Débogage ne refont pas ce qui est au
    poste. Un autre runtime — une autre version de Filaire — refait le sien, et lui seul. L'exécutable ne dépend d'aucune
    bibliothèque SDL du système, et la notice des licences l'accompagne."""
    assert poste.code == 0, poste.sortie
    assert "\n  La fenêtre de bureau : ce qu'elle a de commun à tous les projets (Dear ImGui, son runtime) est compilé pour ce poste, une fois, puis gardé.\n" in poste.sortie
    avant = objets_du_cache(poste)
    assert sorted(avant) == sorted(OBJETS + [x + ".filaire" for x in OBJETS])
    dossier = os.path.join(poste.cache, os.listdir(poste.cache)[0])
    for nom in OBJETS:
        source = "gen/desktop_transport.cpp" if nom == "desktop_transport.o" else nom[:-2] + ".cpp"
        assert re.search(r"^  \S+ -std=c\+\+17 -O2 -DIMGUI_DISABLE_DEMO_WINDOWS .* -c \S*" + re.escape(source) + " -o " + re.escape(os.path.join(dossier, nom)) + "$", poste.sortie, re.M), nom
    assert re.search(r"^  \S+ -pthread -o bin/Premier obj/release/main\.o .*" + re.escape(os.path.join(dossier, "desktop_transport.o")) + " " + re.escape(SDL) + " -lm -ldl$", poste.sortie, re.M)
    binaires = os.path.join(poste.premier, "build", "bin")
    assert sorted(os.listdir(binaires)) == ["Premier", "Premier.licences.txt"]
    notice = lit(binaires, "Premier.licences.txt")
    assert notice == lit(TIERS, "NOTICE.txt") and "SDL" in notice and "Dear ImGui" in notice and "zlib" in notice and "MIT" in notice
    liees = subprocess.run(["ldd", os.path.join(binaires, "Premier")], capture_output=True, text=True, timeout=60).stdout
    assert "SDL" not in liees and "libstdc++" in liees, liees
    # Un autre projet : ses fichiers seulement.
    second = compteur(tmp_path, bureau(MODELE), {"logo.png": POINT_PNG}, nom="Second")
    code, out = outil("build", second, env=poste.env)
    assert code == 0 and "  4 fichiers à compiler sur 11 : les autres n'ont pas changé.\n" in out and "imgui.cpp" not in out and "ce qu'elle a de commun" not in out, out
    assert objets_du_cache(poste) == avant
    assert outil("build", second, env=poste.env)[1].count("rien n'a changé depuis") == 1
    # Tout recompiler, puis le mode Débogage : ce qui est au poste y reste, optimisé.
    code, out = outil("build", second, "--rebuild", env=poste.env)
    assert code == 0 and "  4 fichiers à compiler sur 11 : les autres n'ont pas changé.\n" in out and objets_du_cache(poste) == avant, out
    code, out = outil("build", second, "--debug", env=poste.env)
    assert code == 0 and " -g " in out and "obj/debug/main.o" in out and "imgui.cpp" not in out and objets_du_cache(poste) == avant, out
    # Un autre runtime : une copie des ressources de l'outil, dont celui de la fenêtre a une ligne de plus.
    autre = tmp_path / "autre-filaire"
    shutil.copytree(os.path.join(ROOT, "resources"), autre / "resources")
    os.symlink(os.path.join(ROOT, "web"), autre / "web")
    with open(autre / "resources" / "desktop_transport.cpp", "a", encoding="utf-8") as f:
        f.write("// une autre version\n")
    garde = str(tmp_path / "cache-garde")
    shutil.copytree(poste.cache, garde, copy_function=shutil.copy2)
    try:
        r = subprocess.run([BINARY, "build", "--dev", str(autre), second], capture_output=True, text=True, timeout=600, env={**os.environ, **poste.env, "FILAIRE_TIERS": TIERS})
        assert r.returncode == 0 and "  1 fichier à compiler sur 11 : les autres n'ont pas changé.\n" in r.stdout and "imgui.cpp" not in r.stdout, r.stdout + r.stderr
        assert "gen/desktop_transport.cpp -o " + os.path.join(dossier, "desktop_transport.o") in r.stdout
        apres = objets_du_cache(poste)
        assert sorted(nom for nom in avant if apres[nom] != avant[nom]) == ["desktop_transport.o", "desktop_transport.o.filaire"]
    finally:
        # Le cache de la suite retrouve le runtime de l'outil : les essais suivants ne le recompilent pas.
        shutil.rmtree(poste.cache)
        shutil.copytree(garde, poste.cache, copy_function=shutil.copy2)
    assert objets_du_cache(poste) == avant
    code, out = outil("build", second, env=poste.env)
    assert code == 0 and "imgui.cpp" not in out and "desktop_transport.cpp -o" not in out, out


@avec_sdl
@pytest.mark.skipif(not shutil.which("cmake"), reason="cmake absent")
def test_le_code_genere_se_compile_sans_l_outil(poste, tmp_path):
    """Le CMakeLists.txt généré compile le programme sans Filaire : on lui nomme le dossier « tiers », et la SDL3 à lier
    quand ce n'est pas celle que Filaire livre. Sans le dossier, il dit ce qu'il lui faut."""
    gen = os.path.join(poste.premier, "build", "gen")
    r = subprocess.run(["cmake", "-S", gen, "-B", str(tmp_path / "sans")], capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and "La fenetre de bureau demande Dear ImGui et SDL3 : -DFILAIRE_TIERS=<dossier de Filaire>/tiers" in " ".join(r.stderr.split()), r.stdout + r.stderr
    fait = str(tmp_path / "fait")
    for commande in (["cmake", "-S", gen, "-B", fait, "-DCMAKE_BUILD_TYPE=Release", "-DFILAIRE_TIERS=" + TIERS, "-DFILAIRE_SDL=" + SDL], ["cmake", "--build", fait, "--parallel", "4"]):
        r = subprocess.run(commande, capture_output=True, text=True, timeout=900)
        assert r.returncode == 0, r.stdout + r.stderr
    assert "warning" not in r.stdout + r.stderr, r.stdout + r.stderr
    r = subprocess.run([os.path.join(fait, "Premier"), "--help"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.startswith("Usage : Premier [--gain=<nombre>]"), r.stdout + r.stderr


# --- le programme, sur un écran qui n'existe pas -------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ecran():
    """Un écran de 1280 × 800 qui n'existe pas (Xvfb), tenu par un gestionnaire de fenêtres (openbox) : sans lui, une
    fenêtre n'a pas de barre de titre, ne s'agrandit pas et ne passe pas en plein écran. Un seul pour la suite ; chaque
    programme y est seul le temps de son essai. Rend l'environnement qui y mène."""
    yield from ecran_virtuel(1280, 800)


def ecran_virtuel(large, haut):
    """L'écran de ces essais, à la taille qu'on veut : l'environnement qui y mène ; il s'arrête avec l'essai, ou la suite."""
    lecture, ecriture = os.pipe()
    serveur = subprocess.Popen(["Xvfb", "-displayfd", str(ecriture), "-screen", "0", f"{large}x{haut}x24", "-nolisten", "tcp"], pass_fds=[ecriture],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(ecriture)
    # Il écrit son numéro, puis sa fin de ligne, en deux fois. Fermer le tube entre les deux l'arrête aussitôt (« Cannot
    # write display number ») : on lit jusqu'à la fin de la ligne.
    numero = ""
    while not numero.endswith("\n") and select.select([lecture], [], [], 30)[0]:
        lu = os.read(lecture, 16).decode()
        if not lu:
            break
        numero += lu
    os.close(lecture)
    numero = numero.strip()
    assert numero.isdigit(), "Xvfb n'a pas démarré"
    # XInput 2 coupé : sous Xvfb, chaque clic de xdotool arriverait deux fois à SDL.
    env = {"DISPLAY": ":" + numero, "SDL_VIDEO_X11_XINPUT2": "0"}
    gestionnaire = subprocess.Popen(["openbox"], env=dict(os.environ, **env), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    limite = time.time() + 20
    while shutil.which("xdotool") and time.time() < limite:
        # Il est là quand l'écran dit combien de bureaux il tient : avant, une fenêtre s'ouvrirait sans lui.
        if subprocess.run(["xdotool", "get_num_desktops"], env=dict(os.environ, **env), capture_output=True).returncode == 0:
            break
        time.sleep(0.05)
    else:
        time.sleep(0.7)
    yield env
    for p in (gestionnaire, serveur):
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


class Image:
    """Une capture de la fenêtre, telle que le runtime l'écrit (BMP sans compression, 24 ou 32 bits)."""

    def __init__(self, chemin):
        with open(chemin, "rb") as f:
            self.d = f.read()
        assert self.d[:2] == b"BM", chemin
        self.debut, = struct.unpack_from("<I", self.d, 10)
        _, self.l, h, _, bits, compression = struct.unpack_from("<IiiHHI", self.d, 14)
        assert bits in (24, 32) and compression in (0, 3), (bits, compression)
        self.h, self.haut_en_bas, self.octets = abs(h), h < 0, bits // 8
        self.pas = (self.l * self.octets + 3) & ~3
        # Où sont le rouge, le vert et le bleu dans un pixel : dits par des masques, sinon bleu, vert, rouge.
        masques = struct.unpack_from("<III", self.d, 54) if compression == 3 else (0xFF0000, 0xFF00, 0xFF)
        self.rangs = [(m & -m).bit_length() // 8 for m in masques]

    def pixel(self, x, y):
        """(rouge, vert, bleu) du pixel de la colonne x, ligne y, depuis le coin en haut à gauche."""
        i = self.debut + (y if self.haut_en_bas else self.h - 1 - y) * self.pas + x * self.octets
        return tuple(self.d[i + r] for r in self.rangs)


class Passe:
    """Ce qu'un programme a fait sur l'écran : son code de retour, ce qu'il a écrit, les réglages que sa fenêtre a faits
    (FILAIRE_BUREAU_TRACE : « nom = valeur »), les étapes du scénario qui n'ont pas trouvé ce qu'elles attendaient, et les
    relevés que le scénario a demandés — l'état de la fenêtre (« etat:nom »), son image (« capture:nom »)."""

    def __init__(self, code, sortie, erreurs, dossier, duree):
        self.code, self.sortie, self.erreurs, self.dossier, self.duree = code, sortie, erreurs, dossier, duree
        self.reglages = re.findall(r"^IHM :\s*[\d.]+ s  (.*)$", erreurs, re.M)
        self.manques = re.findall(r"^filaire : scénario, (.*)$", erreurs, re.M)

    def etat(self, nom):
        with open(os.path.join(self.dossier, nom + ".json"), encoding="utf-8") as f:
            return json.load(f)

    def image(self, nom):
        return Image(os.path.join(self.dossier, nom + ".bmp"))


def scenario_de(dossier, scenario):
    """Écrit un scénario dans le dossier, une étape par ligne ; « etat:nom » et « capture:nom » y prennent leur chemin.
    Rend ce que FILAIRE_BUREAU_SCRIPT doit dire."""
    lignes = []
    for ligne in textwrap.dedent(scenario).strip().splitlines():
        m = re.fullmatch(r"(etat|capture):([\w-]+)", ligne.strip())
        lignes.append(f"{m.group(1)}:{os.path.join(dossier, m.group(2))}.{'json' if m.group(1) == 'etat' else 'bmp'}" if m else ligne.strip())
    fichier = os.path.join(dossier, "scenario.txt")
    with open(fichier, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    return "@" + fichier


class Lance:
    """Un programme lancé sur l'écran, qui joue son scénario : on peut lui envoyer de vrais événements du système
    (xdotool) pendant qu'il tourne, lire les relevés que son scénario écrit, puis attendre sa fin."""

    def __init__(self, ecran, dossier, exe, scenario, *args, env=None, vue=None):
        self.dossier, self.ecran = str(dossier), ecran
        os.makedirs(self.dossier, exist_ok=True)
        milieu = dict(os.environ, **ecran, FILAIRE_BUREAU_SCRIPT=scenario_de(self.dossier, scenario), FILAIRE_BUREAU_TRACE="1", **(env or {}))
        if vue is not None:
            milieu["FILAIRE_BUREAU_VUE"] = os.path.join(self.dossier, "vue.json")
            with open(milieu["FILAIRE_BUREAU_VUE"], "w", encoding="utf-8") as f:
                json.dump(vue, f, ensure_ascii=False)
        self.debut = time.time()
        self.p = subprocess.Popen([exe, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=milieu, cwd=self.dossier, start_new_session=True)

    def etat(self, nom, delai=20):
        """Le relevé « etat:nom » du scénario, dès qu'il est écrit."""
        chemin, limite = os.path.join(self.dossier, nom + ".json"), time.time() + delai
        while not os.path.exists(chemin):
            if time.time() > limite or self.p.poll() is not None:
                self.tue()
                pytest.fail(f"le scénario n'a pas écrit « {nom} »")
            time.sleep(0.03)
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)

    def x(self, *args):
        """Une commande de xdotool sur l'écran des essais : ce qu'elle écrit."""
        r = subprocess.run(["xdotool", *args], env=dict(os.environ, **self.ecran), capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def visibles(self, titre):
        """Les identifiants, pour le système, des fenêtres de ce titre qui sont à l'écran : une fenêtre réduite n'y est pas."""
        return self.x("search", "--onlyvisible", "--name", f"^{titre}$").split()

    def fenetre(self, titre):
        """L'identifiant, pour le système, de la fenêtre qui porte ce titre."""
        return self.visibles(titre)[-1]

    def devant(self, est, sinon, delai=20):
        """Attend que la fenêtre de devant, celle à qui le système donne le clavier, soit la bonne : est(son identifiant)."""
        limite = time.time() + delai
        while True:                                # entre deux fenêtres, aucune n'est devant : xdotool rend une erreur
            r = subprocess.run(["xdotool", "getactivewindow"], env=dict(os.environ, **self.ecran), capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and est(r.stdout.strip()):
                return
            assert time.time() < limite, (sinon, r.stdout, r.stderr)
            time.sleep(0.05)

    def clic(self, fenetre, etat, zone, fx=0.5, fy=0.5):
        """Un vrai clic dans une zone de la fenêtre, là où le relevé la situe."""
        x0, y0, x1, y1 = etat["zones"][zone]
        self.x("mousemove", "--window", fenetre, str(int(x0 + (x1 - x0) * fx)), str(int(y0 + (y1 - y0) * fy)), "click", "1")

    def tue(self):
        if self.p.poll() is None:
            os.killpg(self.p.pid, 9)

    def finit(self, delai=60, manques=False):
        """Attend la fin du programme : ce qu'il a fait. Un scénario dont une étape a manqué fait échouer l'essai, sauf
        si l'essai dit qu'il s'y attend (manques)."""
        try:
            sortie, erreurs = self.p.communicate(timeout=delai)
        except subprocess.TimeoutExpired:
            self.tue()
            sortie, erreurs = self.p.communicate()
            pytest.fail(f"le programme n'a pas fini en {delai} s :\n{sortie}\n{erreurs}")
        passe = Passe(self.p.returncode, sortie, erreurs, self.dossier, time.time() - self.debut)
        if not manques:
            assert passe.manques == [], erreurs
        return passe


def joue(ecran, dossier, exe, scenario, *args, env=None, delai=60, manques=False, vue=None):
    """Lance le programme sur l'écran, lui fait jouer le scénario et attend qu'il finisse. vue : une autre description de
    la vue que celle du programme (FILAIRE_BUREAU_VUE) — d'autres réglages de la fenêtre, sans recompiler."""
    return Lance(ecran, dossier, exe, scenario, *args, env=env, vue=vue).finit(delai, manques)


# Le projet « Tout » : chaque sorte d'élément du designer, chaque sorte de valeur, sur quatre écrans. Son diagramme recopie
# à chaque tour chaque entrée dans une sortie (« écho … ») — ce qu'on règle se lit en face —, compte ses tours et trace une
# onde ; il s'arrête par « arrêter ». (identifiant, nom, type, valeur de départ)
PAIRES = [
    ("marche", "marche", "bool", False), ("option", "option", "bool", True), ("top", "impulsion", "bool", False), ("tenu", "maintien", "bool", False),
    ("entier", "entier", "i32", 7), ("reel", "réel", "f64", 2.5), ("octet", "octet", "u8", 200), ("grand", "grand", "i64", "9007199254740993"),
    ("simple", "simple", "f32", 0.1), ("pct", "taux", "f64", 40),
    ("mot", "mot", "string", "été"), ("notes", "notes", "string", "ligne 1\nligne 2\nligne 3"),
    ("couleur", "couleur", "Couleur", "v2"), ("point", "point", "Point", None), ("releve", "relevé", "Relevé", None),
    ("serie", "série", "f64[]", [1, 4, 2, 8, 5, 7]), ("mots", "mots", "string[]", ["un", "deux", "trois"]), ("mat", "matrice", "mat", [[1, 2], [3, 4.5]]),
    ("cplx", "complexe", "c64", [1.5, -2]), ("dico", "dico", "dict<string,f64>", {"a": 1, "b": 2}), ("drap", "drapeaux", "bool[]", [True, False, True]),
    ("pts", "points", "Point[]", [{"f1": 0, "f2": 0}, {"f1": 1, "f2": 2}, {"f1": 2, "f2": 1}, {"f1": 3, "f2": 3}]),
    ("cs", "complexes", "c64[]", [[0, 0], [1, 1], [2, 0.5], [3, 2]]),
]
ECRANS = [{"id": "bools", "title": "Booléens et nombres"}, {"id": "textes", "title": "Textes et choix"}, {"id": "tableaux", "title": "Tableaux"}, {"id": "graphes", "title": "Graphes"}]


def diagramme_de_tout():
    interieur, fils, variables = [], [], []
    for k, (ident, nom, typ, defaut) in enumerate(PAIRES):
        variables += [var("a_" + ident, nom, typ, "in", defaut), var("s_" + ident, "écho " + nom, typ, "out", [] if typ == "mat" else None)]
        interieur += [rd(f"r{k}", "a_" + ident, 40, 40 + 60 * k), wr(f"w{k}", "s_" + ident, 300, 40 + 60 * k)]
        fils.append(wire(k, (f"r{k}", "out"), (f"w{k}", "in")))
    n = len(PAIRES)
    variables += [var("arreter", "arrêter", "bool", "in", False), var("tours", "tours", "i32", "out", 0), var("onde", "onde", "f64", "out", 0),
                  var("cosinus", "cosinus", "f64", "local", 0)]
    interieur += [
        rd("ra", "arreter", 40, 40 + 60 * n), node("inc", "num.inc", 40, 100 + 60 * n), wr("wt", "tours", 200, 100 + 60 * n),
        node("f", "num.to_f64", 40, 160 + 60 * n), node("k", "const.f64", 40, 220 + 60 * n, value=0.1), node("mu", "num.mul", 200, 160 + 60 * n),
        node("si", "num.sin", 340, 160 + 60 * n), wr("wo", "onde", 480, 160 + 60 * n), node("co", "num.cos", 340, 220 + 60 * n), wr("wc", "cosinus", 480, 220 + 60 * n),
        node("c20", "const.i32", 40, 280 + 60 * n, value=20), node("at", "time.wait", 200, 280 + 60 * n),
    ]
    fils += [
        wire(n + 1, ("ra", "out"), ("L", "stop")), wire(n + 2, ("L", "i"), ("inc", "x")), wire(n + 3, ("inc", "out"), ("wt", "in")),
        wire(n + 4, ("L", "i"), ("f", "x")), wire(n + 5, ("f", "out"), ("mu", "x")), wire(n + 6, ("k", "out"), ("mu", "y")),
        wire(n + 7, ("mu", "out"), ("si", "x")), wire(n + 8, ("si", "out"), ("wo", "in")), wire(n + 9, ("mu", "out"), ("co", "x")), wire(n + 10, ("co", "out"), ("wc", "in")),
        wire(n + 11, ("c20", "out"), ("at", "ms")),
    ]
    boucle_ = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 700, "h": 400 + 60 * n, "tunnels": [], "frames": [{"nodes": interieur, "wires": fils}]}
    return [boucle_], [], variables


def elements_de_tout():
    e = [
        {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Tout ce que le designer pose", "size": 20},
        {"id": "barre", "kind": "nav", "x": 20, "y": 48, "w": 860, "h": 34},
        {"id": "arreter", "kind": "button", "var": "arreter", "x": 760, "y": 556, "w": 120, "text": "Arrêter"},
        {"id": "avant", "kind": "goto", "x": 20, "y": 556, "w": 120, "to": "-1"},
        {"id": "apres", "kind": "goto", "x": 150, "y": 556, "w": 120, "to": "+1"},
        {"id": "tours", "kind": "field", "var": "tours", "x": 300, "y": 546, "w": 110},
        {"id": "logo", "kind": "image", "x": 820, "y": 6, "w": 36, "h": 36, "src": "logo.png", "alt": "Logo"},
    ]
    s = "bools"
    e += [
        {"id": "cadre_b", "kind": "frame", "screen": s, "x": 20, "y": 96, "w": 420, "h": 440, "text": "Booléens"},
        {"id": "marche", "kind": "switch", "screen": s, "var": "a_marche", "x": 40, "y": 130},
        {"id": "option", "kind": "check", "screen": s, "var": "a_option", "x": 40, "y": 200},
        {"id": "top", "kind": "button", "screen": s, "var": "a_top", "x": 40, "y": 270, "text": "Impulsion"},
        {"id": "tenu", "kind": "button", "screen": s, "var": "a_tenu", "x": 40, "y": 340, "text": "Maintenir", "action": "switch-hold"},
        {"id": "bascule", "kind": "button", "screen": s, "var": "a_marche", "x": 40, "y": 410, "text": "Bascule", "action": "switch-release"},
        {"id": "arme", "kind": "button", "screen": s, "var": "a_top", "x": 40, "y": 480, "text": "Armer", "action": "latch-hold"},
        {"id": "v_marche", "kind": "led", "screen": s, "var": "s_marche", "x": 240, "y": 130, "color": "green", "onText": "en marche", "offText": "à l'arrêt"},
        {"id": "v_option", "kind": "check", "screen": s, "var": "s_option", "x": 240, "y": 200},
        {"id": "v_top", "kind": "led", "screen": s, "var": "s_top", "x": 240, "y": 270, "color": "red"},
        {"id": "v_tenu", "kind": "led", "screen": s, "var": "s_tenu", "x": 240, "y": 340, "color": "amber"},
        {"id": "cadre_n", "kind": "frame", "screen": s, "x": 460, "y": 96, "w": 420, "h": 440, "text": "Nombres"},
        {"id": "entier", "kind": "field", "screen": s, "var": "a_entier", "x": 480, "y": 130, "min": -10, "max": 100, "step": 5},
        {"id": "reel", "kind": "slider", "screen": s, "var": "a_reel", "x": 480, "y": 200, "w": 200, "min": 0, "max": 10, "unit": "V", "digits": 2},
        {"id": "octet", "kind": "field", "screen": s, "var": "a_octet", "x": 480, "y": 270, "base": "hex"},
        {"id": "grand", "kind": "field", "screen": s, "var": "a_grand", "x": 480, "y": 340, "w": 190},
        {"id": "simple", "kind": "field", "screen": s, "var": "a_simple", "x": 480, "y": 410, "digits": 3, "unit": "A"},
        {"id": "pct", "kind": "slider", "screen": s, "var": "a_pct", "x": 480, "y": 470, "w": 200, "min": 0, "max": 100, "step": 10},
        {"id": "v_entier", "kind": "field", "screen": s, "var": "s_entier", "x": 700, "y": 130, "w": 160},
        {"id": "v_reel", "kind": "bar", "screen": s, "var": "s_reel", "x": 700, "y": 200, "w": 160, "min": 0, "max": 10, "unit": "V", "digits": 1},
        {"id": "v_octet", "kind": "field", "screen": s, "var": "s_octet", "x": 700, "y": 270, "w": 160, "base": "bin"},
        {"id": "v_grand", "kind": "field", "screen": s, "var": "s_grand", "x": 700, "y": 340, "w": 170},
        {"id": "v_simple", "kind": "field", "screen": s, "var": "s_simple", "x": 700, "y": 410, "w": 160, "digits": 3, "unit": "A"},
        {"id": "v_pct", "kind": "bar", "screen": s, "var": "s_pct", "x": 700, "y": 470, "w": 160, "max": 100},
    ]
    s = "textes"
    e += [
        {"id": "mot", "kind": "text", "screen": s, "var": "a_mot", "x": 30, "y": 100},
        {"id": "notes", "kind": "text", "screen": s, "var": "a_notes", "x": 30, "y": 170, "lines": 3},
        {"id": "couleur", "kind": "select", "screen": s, "var": "a_couleur", "x": 30, "y": 300},
        {"id": "point", "kind": "group", "screen": s, "var": "a_point", "x": 30, "y": 370},
        {"id": "v_mot", "kind": "text", "screen": s, "var": "s_mot", "x": 300, "y": 100},
        {"id": "v_notes", "kind": "text", "screen": s, "var": "s_notes", "x": 300, "y": 170, "lines": 3},
        {"id": "v_couleur", "kind": "field", "screen": s, "var": "s_couleur", "x": 300, "y": 300},
        {"id": "v_point", "kind": "group", "screen": s, "var": "s_point", "x": 300, "y": 370},
        {"id": "releve", "kind": "group", "screen": s, "var": "a_releve", "x": 580, "y": 100, "w": 290},
        {"id": "bloc", "kind": "html", "screen": s, "x": 300, "y": 480, "w": 240, "h": 50, "html": "<p>Bonjour</p>"},
        {"id": "note", "kind": "label", "screen": s, "x": 30, "y": 480, "w": 250, "bold": False, "color": "#2a6f97",
         "text": "Une note sur plusieurs lignes, qui se plie à la largeur qu'on lui donne."},
    ]
    s = "tableaux"
    e += [
        {"id": "serie", "kind": "text", "screen": s, "var": "a_serie", "x": 30, "y": 100},
        {"id": "mots", "kind": "text", "screen": s, "var": "a_mots", "x": 30, "y": 170},
        {"id": "matrice", "kind": "text", "screen": s, "var": "a_mat", "x": 30, "y": 240},
        {"id": "cplx", "kind": "text", "screen": s, "var": "a_cplx", "x": 30, "y": 370},
        {"id": "dico", "kind": "text", "screen": s, "var": "a_dico", "x": 30, "y": 440},
        {"id": "v_serie", "kind": "list", "screen": s, "var": "s_serie", "x": 300, "y": 100, "h": 130, "digits": 2},
        {"id": "v_mots", "kind": "list", "screen": s, "var": "s_mots", "x": 490, "y": 100, "h": 130},
        {"id": "v_drap", "kind": "list", "screen": s, "var": "s_drap", "x": 680, "y": 100, "h": 130},
        {"id": "v_mat", "kind": "text", "screen": s, "var": "s_mat", "x": 300, "y": 260},
        {"id": "v_cplx", "kind": "text", "screen": s, "var": "s_cplx", "x": 300, "y": 390},
        {"id": "v_dico", "kind": "text", "screen": s, "var": "s_dico", "x": 300, "y": 450},
        {"id": "v_pts", "kind": "list", "screen": s, "var": "s_pts", "x": 580, "y": 260, "w": 280, "h": 130},
        {"id": "v_texte", "kind": "text", "screen": s, "var": "s_serie", "x": 580, "y": 420, "w": 280},
    ]
    s = "graphes"
    e += [
        {"id": "courbe", "kind": "chart", "screen": s, "var": "onde", "x": 20, "y": 96, "w": 420, "h": 220, "label": "onde au fil du temps", "yLabel": "amplitude",
         "more": ["cosinus"], "history": 200},
        {"id": "graphe", "kind": "graph", "screen": s, "var": "s_serie", "x": 460, "y": 96, "w": 420, "h": 220, "xLabel": "rang", "yLabel": "valeur", "plot": "both"},
        {"id": "xy", "kind": "xy", "screen": s, "var": "s_mat", "x": 20, "y": 326, "w": 220, "h": 210, "plot": "both", "square": True},
        {"id": "xyc", "kind": "xy", "screen": s, "var": "s_cs", "x": 250, "y": 326, "w": 220, "h": 210, "plot": "points"},
        {"id": "gmat", "kind": "graph", "screen": s, "var": "s_cs", "x": 480, "y": 326, "w": 400, "h": 210, "yMin": -1, "yMax": 4, "x0": 10, "dx": 0.5},
    ]
    return e


def projet_tout(racine, nom="Tout", **fenetre):
    """Le projet « Tout », dans une fenêtre de bureau."""
    d = projet(str(racine), {"Main": diagramme_de_tout()}, types=TYPES, nom=nom)
    modele = {"format": 3, "window": {"title": "Tout", "w": 900, "h": 600, "fit": "scale", "stop": "arreter", "kind": "desktop", **fenetre}, "screens": ECRANS,
              "items": elements_de_tout()}
    return vue(d, modele, {"logo.png": POINT_PNG})


@pytest.fixture(scope="module")
def tout(poste, tmp_path_factory):
    """Le programme « Tout », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = projet_tout(tmp_path_factory.mktemp("tout"))
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == [] and avertissements == [f"{VUE} : le bloc de HTML « bloc » ne se dessine pas dans une fenêtre de bureau, qui n'a pas de navigateur. "
                                                             "Un cadre vide tient sa place."]
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@a_l_ecran
def test_les_booleens_et_les_nombres(tout, ecran, tmp_path):
    """Chaque booléen et chaque nombre, réglés comme on le fait à la souris et au clavier ; ce que la fenêtre règle arrive
    au diagramme, qui le recopie en face. Un interrupteur, une case, un bouton à impulsion (armé jusqu'à ce que le
    diagramme l'ait lu), un bouton vrai tant qu'on appuie, un bouton qui bascule au relâchement, un bouton armé tant
    qu'on le tient ; les deux pas d'un champ, ses bornes ;
    une glissière, à la souris puis au clavier ; un entier saisi en hexadécimal et montré en binaire ; un entier de
    64 bits, exact ; une saisie qui ne se lit pas, abandonnée par Échap. À la fermeture, la commande d'arrêt passe à
    vrai : le diagramme finit, écrit ses sorties, et le programme rend 0."""
    p = joue(ecran, tmp_path, tout.exe, """
        voir:v_marche=à l'arrêt
        voir:v_entier=7
        etat:depart
        clic:marche
        voir:v_marche=en marche
        voir:marche=vrai
        clic:option
        voir:v_option=faux
        clic:top
        voir:v_top=faux
        appuyer:tenu
        voir:v_tenu=vrai
        lacher
        voir:v_tenu=faux
        appuyer:bascule
        attendre:150
        voir:v_marche=en marche
        lacher
        voir:v_marche=à l'arrêt
        appuyer:arme
        voir:v_top=vrai
        attendre:150
        voir:v_top=vrai
        lacher
        voir:v_top=faux
        clic:entier/plus
        voir:v_entier=12
        clic:entier/moins
        clic:entier/moins
        voir:v_entier=2
        clic:reel@0.8,0.5
        voir:v_reel=8.3 V
        clic:octet
        taper:0x1F
        touche:Entrée
        voir:v_octet=0b0001_1111
        clic:grand
        taper:-9223372036854775808
        touche:Tab
        voir:v_grand=-9223372036854775808
        voir:#clavier=simple
        taper:abc
        etat:saisie
        touche:Échap
        clic:pct@0.5,0.5
        voir:v_pct=50
        touche:Droite
        voir:v_pct=60
        touche:Fin
        voir:v_pct=100
        touche:Début
        voir:v_pct=0
        touche:PagePréc
        voir:v_pct=10
        etat:fin
        fermer
    """)
    assert p.code == 0, p.erreurs
    assert p.reglages == ["marche = true", "option = false", "impulsion = true (armé)", "maintien = true", "maintien = false", "marche = false",
                          "impulsion = true (armé) (tenu)", "entier = 12", "entier = 7", "entier = 2", "réel = 8.3", "octet = 31", 'grand = "-9223372036854775808"', "taux = 50", "taux = 60", "taux = 100", "taux = 0",
                          "taux = 10", "arrêter = true"], p.reglages
    depart, saisie, fin = p.etat("depart"), p.etat("saisie"), p.etat("fin")
    assert depart["said"]["marche"] == "faux" and depart["said"]["option"] == "vrai" and depart["said"]["v_reel"] == "2.5 V" and depart["said"]["v_octet"] == "0b1100_1000"
    assert depart["said"]["v_grand"] == "9007199254740993" and depart["said"]["v_simple"] == "0.100 A" and depart["said"]["reel"] == "2.50 V"
    # Tab mène au champ suivant et y sélectionne tout : ce qu'on tape le remplace ; ce qui ne se lit pas ne règle rien.
    assert saisie["focus"] == "simple" and saisie["focusVisible"] is True and saisie["said"]["simple"] == "abc A"
    assert fin["said"]["simple"] == "0.1 A" and fin["said"]["v_simple"] == "0.100 A"                 # Échap : la saisie est abandonnée
    assert "écho entier = 2\n" in p.sortie and "écho octet = 31\n" in p.sortie and "écho grand = -9223372036854775808\n" in p.sortie and "écho taux = 10\n" in p.sortie


@a_l_ecran
def test_un_nombre_a_mi_chemin_s_arrondit_comme_dans_la_page(tout, ecran, tmp_path):
    """Un nombre montré avec ses décimales (« digits ») s'écrit comme la page l'écrit — toFixed, de JavaScript :
    exactement à mi-chemin, il s'éloigne de zéro, là où printf prendrait le chiffre pair. 2,5 sans décimale se lit « 3 »,
    -2,5 « -3 », 0,5 « 1 » ; 0,125 à deux décimales « 0.13 », 0,25 à une « 0.3 ». Ce qui n'est pas à mi-chemin ne
    change pas : 0,15 et 1,005, qu'un flottant tient un peu en dessous, se lisent « 0.1 » et « 1.00 ». Les textes
    attendus sont ceux que Node donne pour ces valeurs.

    La vue est celle du programme « Tout », récrite sans le recompiler : la glissière de « réel » va de -5 à 5 par pas
    d'un huitième, et trois afficheurs montrent son écho à zéro, une et deux décimales."""
    modele = json.loads(json.dumps(tout.vue))
    garde = {x["id"]: x for x in modele["items"]}
    modele["items"] = [garde["barre"], garde["arreter"], dict(garde["reel"], min=-5, max=5, step=0.125, digits=3, unit="")] + [
        {"id": "saisie", "kind": "field", "var": "a_reel", "screen": "bools", "x": 480, "y": 270},
        {"id": "d0", "kind": "field", "var": "s_reel", "screen": "bools", "x": 700, "y": 130, "w": 160, "digits": 0},
        {"id": "d1", "kind": "field", "var": "s_reel", "screen": "bools", "x": 700, "y": 200, "w": 160, "digits": 1},
        {"id": "d2", "kind": "field", "var": "s_reel", "screen": "bools", "x": 700, "y": 270, "w": 160, "digits": 2},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:d0=3
        voir:d1=2.5
        voir:d2=2.50
        clic:reel@0.5,0.5
        touche:Début
        voir:d1=-5.0
        voir:d0=-5
        touche:PagePréc
        touche:PagePréc
        voir:d1=-3.0
        touche:Droite
        touche:Droite
        touche:Droite
        touche:Droite
        voir:d1=-2.5
        voir:d0=-3
        touche:Droite
        voir:d2=-2.38
        voir:d1=-2.4
        voir:d0=-2
        voir:reel=-2.375
        touche:PagePréc
        touche:PagePréc
        voir:d2=-0.38
        touche:Droite
        voir:d2=-0.25
        voir:d1=-0.3
        touche:Droite
        voir:d2=-0.13
        touche:Droite
        voir:d2=0.00
        voir:d0=0
        touche:Droite
        voir:d2=0.13
        voir:d1=0.1
        voir:d0=0
        touche:Droite
        voir:d2=0.25
        voir:d1=0.3
        touche:Droite
        touche:Droite
        voir:d1=0.5
        voir:d0=1
        clic:saisie
        taper:0.15
        touche:Entrée
        voir:d2=0.15
        voir:d1=0.1
        touche:Ctrl+A
        taper:1.005
        touche:Entrée
        voir:d2=1.00
        voir:d1=1.0
        voir:d0=1
        touche:Ctrl+A
        taper:1.5
        touche:Entrée
        voir:d0=2
        fermer
    """, vue=modele)
    assert p.code == 0, p.erreurs
    assert p.reglages[-4:] == ["réel = 0.15", "réel = 1.005", "réel = 1.5", "arrêter = true"], p.reglages


@a_l_ecran
def test_les_textes_les_choix_et_les_groupes(tout, ecran, tmp_path):
    """Un texte d'une ligne : le premier clic y sélectionne tout, Entrée le valide, cliquer ailleurs aussi, Échap
    l'abandonne. Un texte de plusieurs lignes : Entrée y va à la ligne, Ctrl+Entrée le valide. Une liste de choix : elle
    se déplie au clic, se choisit à la souris ou au clavier, se referme par Échap ou par un clic ailleurs, et les flèches
    la règlent sans la déplier. Un groupe règle son cluster champ par champ, et tout le cluster part à chaque réglage :
    un nombre et ses pas, un texte, un cluster dans le cluster, une énumération, un tableau, une matrice et un
    dictionnaire écrits en texte."""
    p = joue(ecran, tmp_path, tout.exe, """
        clic:barre/textes
        voir:#ecran=textes
        etat:depart
        clic:mot
        taper:Jérôme
        touche:Entrée
        voir:v_mot=Jérôme
        touche:Ctrl+A
        taper:abc
        clic:#fenetre@0.9,0.9
        voir:v_mot=abc
        etat:ailleurs
        clic:mot
        taper:xyz
        touche:Échap
        voir:mot=abc
        clic:notes
        touche:Ctrl+Fin
        touche:Entrée
        taper:ligne 4
        etat:notes
        touche:Ctrl+Entrée
        voir:v_notes~ligne 4
        clic:couleur
        voir:#clavier=couleur
        attendre:100
        etat:depliee
        clic:couleur/2
        voir:v_couleur=Bleu
        clic:couleur
        touche:Échap
        touche:Haut
        voir:v_couleur=Vert
        clic:couleur
        touche:Bas
        touche:Entrée
        voir:v_couleur=Bleu
        clic:couleur
        attendre:100
        clic:#fenetre@0.9,0.9
        attendre:100
        etat:repliee
        clic:point/f1/plus
        voir:v_point/f1=1
        clic:point/f2
        taper:7.25
        touche:Entrée
        voir:v_point/f2=7.25
        clic:releve/f1
        taper:U2
        touche:Entrée
        clic:releve/f7/f2/plus
        clic:releve/f3
        clic:releve/f3/1
        clic:releve/f4
        taper:1; 2; 3
        touche:Entrée
        clic:releve/f5
        taper:1; 2
        touche:Ctrl+Entrée
        clic:releve/f6
        taper:k = 0.5
        touche:Ctrl+Entrée
        voir:releve/f6=k = 0.5
        etat:fin
        fermer
    """)
    assert p.code == 0, p.erreurs
    releve = '{"f1":"U2","f7":{"f1":0,"f2":%s},"f3":%s,"f4":%s,"f5":%s,"f6":%s}'
    assert p.reglages == ['mot = "Jérôme"', 'mot = "abc"', 'notes = "ligne 1\\nligne 2\\nligne 3\\nligne 4"', "couleur = -2", "couleur = 5", "couleur = -2",
                          'point = {"f1":1,"f2":1.5}', 'point = {"f1":1,"f2":7.25}', "relevé = " + releve % ("1.5", "0", "[]", "[]", "{}"),
                          "relevé = " + releve % ("2.5", "0", "[]", "[]", "{}"), "relevé = " + releve % ("2.5", "5", "[]", "[]", "{}"),
                          "relevé = " + releve % ("2.5", "5", "[1,2,3]", "[]", "{}"), "relevé = " + releve % ("2.5", "5", "[1,2,3]", "[[1,2]]", "{}"),
                          "relevé = " + releve % ("2.5", "5", "[1,2,3]", "[[1,2]]", '{"k":0.5}'), "arrêter = true"], p.reglages
    depart, ailleurs, notes, depliee, repliee, fin = (p.etat(nom) for nom in ("depart", "ailleurs", "notes", "depliee", "repliee", "fin"))
    dit = depart["said"]
    assert (dit["mot"], dit["v_mot"], dit["notes"], dit["couleur"], dit["v_couleur"]) == ("été", "été", "ligne 1\nligne 2\nligne 3", "Vert", "Vert")
    assert (dit["point/f1"], dit["point/f2"], dit["v_point/f2"], dit["releve/f1"], dit["releve/f3"], dit["releve/f7/f2"]) == ("0", "1.5", "1.5", "U1", "Rouge", "1.5")
    # Les décors de l'écran : la note, l'image de tous les écrans, et le bloc de HTML, dont un cadre tient la place.
    assert dit["note"].startswith("Une note sur plusieurs lignes") and dit["logo"] == "logo.png" and dit["bloc"] == "Bloc HTML"
    assert ailleurs["focus"] == "" and ailleurs["said"]["mot"] == "abc"
    # Le texte de plusieurs lignes n'est réglé qu'une fois validé : en face, les trois lignes d'avant.
    assert notes["focus"] == "notes" and notes["said"]["notes"].endswith("ligne 3\nligne 4") and notes["said"]["v_notes"] == "ligne 1\nligne 2\nligne 3"
    lignes = lambda etat, cle: sorted(z for z in etat["zones"] if z.startswith(cle + "/"))
    assert lignes(depliee, "couleur") == ["couleur/0", "couleur/1", "couleur/2"] and lignes(repliee, "couleur") == [] and repliee["said"]["couleur"] == "Bleu"
    dit = fin["said"]
    assert (dit["releve/f1"], dit["releve/f3"], dit["releve/f4"], dit["releve/f5"], dit["releve/f6"], dit["releve/f7/f2"]) == ("U2", "Vert", "1; 2; 3", "1; 2", "k = 0.5", "2.5")
    assert "écho mot = abc\n" in p.sortie and "écho notes = ligne 1\nligne 2\nligne 3\nligne 4\n" in p.sortie and "écho couleur = Bleu\n" in p.sortie
    assert "écho point = {x: 1, y: 7.25}\n" in p.sortie
    assert 'écho relevé = {voie: "U2", où: {x: 0, y: 2.5}, couleur: Vert, points: [1, 2, 3], matrice: [[1, 2]], notes: {"k": 0.5}}\n' in p.sortie


@a_l_ecran
def test_les_tableaux_et_les_listes(tout, ecran, tmp_path):
    """Un tableau, une matrice, un complexe, un dictionnaire se règlent par leur écriture, comme dans la page : des
    valeurs séparées par « ; », une ligne par ligne de matrice, « clé = valeur ». Ce qui ne se lit pas ne règle rien :
    le champ est marqué, Échap y remet la valeur. En face, les listes montrent une valeur par ligne — des nombres au
    nombre de décimales demandé, des textes, des booléens, des clusters."""
    p = joue(ecran, tmp_path, tout.exe, """
        clic:barre/tableaux
        voir:#ecran=tableaux
        etat:depart
        clic:serie
        taper:3; 1; 4; 1; 5; 9; 2; 6
        touche:Entrée
        voir:v_texte=3; 1; 4; 1; 5; 9; 2; 6
        touche:Ctrl+A
        taper:1; deux
        touche:Entrée
        attendre:150
        etat:refus
        touche:Échap
        voir:serie=3; 1; 4; 1; 5; 9; 2; 6
        etat:rendu
        clic:mots
        touche:Ctrl+A
        taper:alpha
        touche:Entrée
        taper:beta
        touche:Ctrl+Entrée
        voir:v_mots~beta
        clic:matrice
        touche:Ctrl+A
        taper:1; 2; 3
        touche:Entrée
        taper:4; 5; 6
        touche:Ctrl+Entrée
        voir:v_mat~4; 5; 6
        clic:cplx
        taper:3+4i
        touche:Entrée
        voir:v_cplx=3+4i
        clic:dico
        touche:Ctrl+A
        taper:x = 1.5
        touche:Ctrl+Entrée
        voir:v_dico=x = 1.5
        etat:fin
        fermer
    """)
    assert p.code == 0, p.erreurs
    assert p.reglages == ["série = [3,1,4,1,5,9,2,6]", 'mots = ["alpha","beta"]', "matrice = [[1,2,3],[4,5,6]]", "complexe = [3,4]", 'dico = {"x":1.5}', "arrêter = true"], p.reglages
    depart, refus, rendu, fin = (p.etat(nom) for nom in ("depart", "refus", "rendu", "fin"))
    dit = depart["said"]
    assert (dit["serie"], dit["mots"], dit["matrice"], dit["cplx"], dit["dico"]) == ("1; 4; 2; 8; 5; 7", "un\ndeux\ntrois", "1; 2\n3; 4.5", "1.5-2i", "a = 1\nb = 2")
    assert (dit["v_serie"], dit["v_mots"], dit["v_drap"]) == ("1.00\n4.00\n2.00\n8.00\n5.00\n7.00", "un\ndeux\ntrois", "vrai\nfaux\nvrai")
    # Quatre points, aux valeurs de départ de leur type : un tableau de clusters ne garde pas d'autres valeurs initiales.
    assert dit["v_pts"] == "\n".join(["{x: 0, y: 1.5}"] * 4) and (dit["v_mat"], dit["v_cplx"], dit["v_dico"], dit["v_texte"]) == ("1; 2\n3; 4.5", "1.5-2i", "a = 1\nb = 2", "1; 4; 2; 8; 5; 7")
    assert depart["invalid"] == [] and refus["invalid"] == ["serie"] and refus["focus"] == "serie" and refus["said"]["serie"] == "1; deux"
    assert refus["said"]["v_texte"] == "3; 1; 4; 1; 5; 9; 2; 6" and rendu["invalid"] == []
    dit = fin["said"]
    assert (dit["v_serie"], dit["v_mots"], dit["v_mat"]) == ("\n".join(f"{x}.00" for x in (3, 1, 4, 1, 5, 9, 2, 6)), "alpha\nbeta", "1; 2; 3\n4; 5; 6")
    assert "écho série = [3, 1, 4, 1, 5, 9, 2, 6]\n" in p.sortie and 'écho mots = ["alpha", "beta"]\n' in p.sortie and "écho matrice = [[1, 2, 3], [4, 5, 6]]\n" in p.sortie
    assert "écho complexe = 3+4i\n" in p.sortie and 'écho dico = {"x": 1.5}\n' in p.sortie


def graphe_dit(texte):
    """Ce qu'un graphe dit de lui : sa sorte, ses courbes, ses points, ce qu'il montre (x de, x à, y de, y à), son cadre
    dans la fenêtre, s'il est agrandi, les noms de ses courbes."""
    m = re.fullmatch(r"(Graphe[^:]*) : (\d+) courbes?, (\d+) points? \| vue=([^|]*) \| cadre=([^|]*) \| zoom=(\d) \| noms=(.*)", texte)
    assert m, texte
    return types.SimpleNamespace(sorte=m.group(1), courbes=int(m.group(2)), points=int(m.group(3)), vue=[float(x) for x in m.group(4).split(",")],
                                 cadre=[float(x) for x in m.group(5).split(",")], zoom=m.group(6) == "1", noms=m.group(7).split(";"))


@a_l_ecran
def test_les_graphes(tout, ecran, tmp_path):
    """Les trois graphes. Le graphe déroulant garde les derniers points de sa variable et de celles qu'on lui ajoute,
    jusqu'à son historique ; un clic sur un nom de sa légende cache la courbe, un autre la remontre. Le graphe d'un
    tableau trace ses valeurs contre leur rang — ou contre « x0 » et « dx » —, entre les bornes qu'on lui donne ; un
    tableau de complexes y donne deux courbes. Le graphe XY trace une matrice (sa première ligne en abscisse) ou des
    complexes. Le pointeur lit le point survolé ; tirer un rectangle agrandit, un double clic revient à tout."""
    p = joue(ecran, tmp_path, tout.exe, """
        clic:barre/graphes
        voir:#ecran=graphes
        voir:graphe~6 points
        etat:depart
        survol:courbe/tracé@0.5,0.5
        voir:courbe/lecture~point =
        clic:courbe/courbe/1
        voir:courbe~cosinus (cachée)
        etat:cachee
        clic:courbe/courbe/1
        voir:courbe~2 courbes
        survol:graphe/tracé@0.41,0.5
        voir:graphe/lecture~rang = 2
        etat:lecture
        appuyer:graphe/tracé@0.2,0.2
        survol:graphe/tracé@0.7,0.8
        lacher
        voir:graphe~zoom=1
        etat:agrandi
        double:graphe/tracé@0.5,0.5
        voir:graphe~zoom=0
        etat:entier
        voir:courbe~, 400 points
        attendre:300
        etat:plein
        fermer
    """)
    assert p.code == 0 and p.reglages == ["arrêter = true"], p.erreurs
    depart, cachee, lecture, agrandi, entier, plein = (p.etat(nom) for nom in ("depart", "cachee", "lecture", "agrandi", "entier", "plein"))
    courbe, graphe, xy, xyc, gmat = (graphe_dit(depart["said"][nom]) for nom in ("courbe", "graphe", "xy", "xyc", "gmat"))
    assert courbe.sorte == "Graphe déroulant" and courbe.courbes == 2 and courbe.noms == ["onde au fil du temps", "cosinus"]
    assert graphe.sorte == "Graphe" and (graphe.courbes, graphe.points, graphe.vue, graphe.noms) == (1, 6, [0, 5, 0, 8], ["écho série"])
    # « x0 » : 10, « dx » : 0,5 ; les bornes de l'axe des y sont celles du modèle.
    assert (gmat.courbes, gmat.points, gmat.vue, gmat.noms) == (2, 8, [10, 11.5, -1, 4], ["écho complexes, réel", "écho complexes, imaginaire"])
    assert xy.sorte == "Graphe XY" and (xy.courbes, xy.points, xy.noms) == (1, 2, ["écho matrice, ligne 1"]) and xy.vue[2:] == [3, 4.5]
    # « square » : la même échelle sur les deux axes — le cadre est plus large que haut, l'axe des x montre donc plus.
    assert (xy.vue[1] - xy.vue[0]) / xy.cadre[2] == pytest.approx((xy.vue[3] - xy.vue[2]) / xy.cadre[3], rel=0.02)
    assert (xyc.courbes, xyc.points, xyc.vue, xyc.noms) == (1, 4, [0, 3, 0, 2], ["écho complexes"])
    # Chaque cadre est dans son élément.
    for nom, g in (("courbe", courbe), ("graphe", graphe), ("xy", xy), ("xyc", xyc), ("gmat", gmat)):
        x, y, l, h = depart["items"][nom]["rect"]
        assert x < g.cadre[0] and y < g.cadre[1] and g.cadre[0] + g.cadre[2] < x + l and g.cadre[1] + g.cadre[3] < y + h, (nom, g.cadre)
    une = graphe_dit(cachee["said"]["courbe"])
    assert une.courbes == 1 and une.noms == ["onde au fil du temps", "cosinus (cachée)"]
    assert lecture["said"]["graphe/lecture"].startswith("rang = 2") and "courbe/lecture" not in lecture["said"]
    pres, tout_ = graphe_dit(agrandi["said"]["graphe"]), graphe_dit(entier["said"]["graphe"])
    # Le rectangle tiré va de 20 % à 70 % de la largeur du corps du graphe, de 20 % à 80 % de sa hauteur — le corps, avec
    # ses graduations, dépasse le cadre du tracé : ce que le graphe montre ensuite se compte dans le cadre.
    x0, y0, x1, y1 = lecture["zones"]["graphe/tracé"]
    en_x = lambda part: (x0 + (x1 - x0) * part - graphe.cadre[0]) / graphe.cadre[2] * 5
    en_y = lambda part: 8 - (y0 + (y1 - y0) * part - graphe.cadre[1]) / graphe.cadre[3] * 8
    assert pres.zoom and pres.vue == pytest.approx([en_x(0.2), en_x(0.7), en_y(0.8), en_y(0.2)], abs=0.08), pres.vue
    assert not tout_.zoom and tout_.vue == [0, 5, 0, 8]
    # L'historique : 200 points par courbe, pas un de plus ; les plus anciens s'en vont. L'axe des y suit ce qui est
    # tracé : un sinus et un cosinus, de -1 à 1.
    fin = graphe_dit(plein["said"]["courbe"])
    assert fin.points == 400 and fin.vue[1] - fin.vue[0] == 199 and fin.vue[0] > 0 and fin.vue[2:] == [-1, 1], plein["said"]["courbe"]


def couleur_css(texte):
    """(rouge, vert, bleu, opacité de 0 à 255) d'une couleur de feuille de style : « #rgb », « #rrggbb », « rgba(…) »."""
    texte = texte.strip()
    if m := re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", texte, re.I):
        h = m.group(1) if len(m.group(1)) == 6 else "".join(c * 2 for c in m.group(1))
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
    m = re.fullmatch(r"rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\s*\)", texte)
    assert m, texte
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), round(float(m.group(4)) * 255))


def palettes_de_l_editeur():
    """Les variables de couleur de web/style.css : {nom: couleur} pour le thème clair, puis pour le thème sombre."""
    feuille = lit(ROOT, "web", "style.css")
    rendu = []
    for debut in (":root {", ':root[data-theme="dark"] {'):
        bloc = feuille[feuille.index("\n" + debut) + 1:]
        lues = dict(re.findall(r"--([\w-]+):\s*([^;]+);", bloc[:bloc.index("\n}")]))
        # Une couleur qui en nomme une autre : « var(--panel-2) ».
        rendu.append({nom: lues[m.group(1)] if (m := re.fullmatch(r"var\(--([\w-]+)\)", valeur.strip())) and m.group(1) in lues else valeur for nom, valeur in lues.items()})
    return rendu


# Les couleurs du runtime, dans l'ordre de sa structure Palette, et la variable de web/style.css que chacune recopie.
# Celle qui n'en a pas est le bord des boîtes de dialogue de web/js/filaire.js. Viennent ensuite les huit courbes de web/js/plot.js, puis ce
# que demandent les familles de design : ce qu'on pousse, la couleur des ombres, et leurs matières.
PALETTE = ["ink", "ink-2", "slate", "slate-2", "paper", "panel", "panel-2", "line", "line-2", "hi", "err", "surface", "pop", "on-ink", "on-color", "led-off", "led-amber",
           "invalid", "err-text", "selection", "plot-bg", "plot-grid", "plot-zero", "backdrop", None, "hover", "info", "ok", "warn", "ask", "t-f64", "t-i32", "t-bool", "t-string", "t-c64", "t-mat", "t-image", "t-sound",
           "t-dict", "t-cluster", "t-enum", "t-unknown"]
MATIERES = ["thumb", "shade", "metal-1", "metal-2", "metal-3", "metal-4", "collar", "collar-2", "collar-line", "glass", "lcd", "lcd-ink", "night", "night-2", "night-line"]


def test_la_palette_est_celle_de_l_editeur():
    """La fenêtre de bureau ne charge pas de feuille de style : ses couleurs sont recopiées dans son runtime, pour le
    thème clair et pour le thème sombre. Chacune est celle de la variable de web/style.css qu'elle recopie ; le bord
    des boîtes de dialogue est celui de web/js/filaire.js, les courbes des graphes celles de web/js/plot.js. Qui change
    une couleur de l'éditeur la change aussi dans resources/desktop_transport.cpp (kLight, kDark), et dans filaire.js celles
    d'une boîte, d'une popup, d'une notification."""
    runtime, boites, graphes = lit(ROOT, "resources", "desktop_transport.cpp"), lit(ROOT, "web", "js", "filaire.js"), lit(ROOT, "web", "js", "plot.js")
    courbes = [re.findall(r"#[0-9a-f]{6}", re.search(r"export const " + nom + r" = \[(.*?)\];", graphes).group(1)) for nom in ("COLORS", "COLORS_DARK")]
    # Les couleurs d'une boîte, d'une popup, d'une notification dans la page d'une vue : des variables, claires puis sombres.
    en_page = [dict(re.findall(r"--([\w-]+): (#[0-9a-f]{3,6});", re.search(debut + r"\.filaire-avis \{([^}]*)\}", boites).group(1))) for debut in (r"dialog\.filaire-boite, ", r'data-theme="dark"\] ')]
    assert [list(x) for x in en_page] == [["ink", "ink-2", "on-ink", "on-color", "slate", "edge", "surface", "pop", "hover", "info", "ok", "warn", "err", "ask"]] * 2
    for feuille, page in zip(palettes_de_l_editeur(), en_page):
        assert {nom: couleur_css(v) for nom, v in page.items() if nom != "edge"} == {nom: couleur_css(feuille[nom]) for nom in page if nom != "edge"}
    for nom, feuille, traits, bord in zip(("kLight", "kDark"), palettes_de_l_editeur(), courbes, [x["edge"] for x in en_page]):
        ecrites = [(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(a) if a else 255)
                   for h, a in re.findall(r"rgb\(0x([0-9a-f]{6})(?:, (\d+))?\)", re.search(r"const Palette " + nom + r" = \{(.*?)\n\};", runtime, re.S).group(1))]
        # Celle des ombres s'écrit « 24, 34, 46 » : chaque règle y met son opacité.
        matieres = [f"rgba({feuille[v]}, 1)" if v == "shade" else feuille[v] for v in MATIERES]
        attendues = [couleur_css(bord if v is None else feuille[v]) for v in PALETTE] + [couleur_css(c) for c in [*traits, *matieres]]
        assert len(ecrites) == len(attendues) == 65, (nom, len(ecrites))
        for k, (ecrite, attendue) in enumerate(zip(ecrites, attendues)):
            assert ecrite == attendue, f"{nom}, couleur n° {k + 1} ({(PALETTE + ['courbe'] * 8 + MATIERES)[k] or 'bord des boîtes'}) : {ecrite} dans le runtime, {attendue} dans l'éditeur"


@a_l_ecran
def test_ce_que_la_fenetre_dessine(tout, ecran, tmp_path):
    """L'image de la fenêtre, là où un pixel est sûr. Le fond est le papier de l'éditeur ; chaque élément est dans le
    rectangle que le designer lui donne, à l'échelle 1 pour une fenêtre à la taille de la vue ; un cadre a son trait ;
    l'onglet de l'écran montré est plein, les autres non ; un voyant éteint, puis allumé à sa couleur — vert, ambre,
    rouge — ; une barre remplie à la part de sa valeur ; une image à sa place."""
    p = joue(ecran, tmp_path, tout.exe, """
        voir:v_marche=à l'arrêt
        voir:v_entier=7
        attendre:150
        etat:depart
        capture:depart
        clic:marche
        voir:v_marche=en marche
        appuyer:tenu
        voir:v_tenu=vrai
        attendre:150
        capture:tenu
        lacher
        appuyer:arme
        voir:v_top=vrai
        attendre:150
        capture:arme
        lacher
        fermer
    """)
    assert p.code == 0, p.erreurs
    clair = {nom: couleur_css(valeur)[:3] for nom, valeur in palettes_de_l_editeur()[0].items() if re.fullmatch(r"#[0-9a-f]{3,6}", valeur.strip(), re.I)}
    etat, depart, tenu, arme = p.etat("depart"), p.image("depart"), p.image("tenu"), p.image("arme")
    assert (depart.l, depart.h) == (900, 600) and etat["scale"] == 1 and etat["origin"] == [0, 0] and etat["window"]["pixels"] == [900, 600]
    assert depart.pixel(4, 4) == clair["paper"] and depart.pixel(895, 300) == clair["paper"]

    # Chaque élément de l'écran montré, là où le modèle le pose ; ceux des autres écrans ne sont pas dessinés.
    for e in elements_de_tout():
        if e.get("screen", "bools") != "bools":
            assert e["id"] not in etat["items"], e["id"]
            continue
        x, y, largeur, hauteur = etat["items"][e["id"]]["rect"]
        assert (x, y) == (e["x"], e["y"]) and largeur == e.get("w", largeur) and hauteur == e.get("h", hauteur), (e["id"], etat["items"][e["id"]])

    def compte(image, element, couleur):
        x, y, largeur, hauteur = (int(v) for v in etat["items"][element]["rect"])
        return sum(image.pixel(i, j) == couleur for j in range(y, y + hauteur) for i in range(x, x + largeur))

    def plages(image, y, de, a):
        """Les couleurs d'une ligne de l'image, plage par plage : [(couleur, longueur)]."""
        rendu = []
        for x in range(de, a):
            c = image.pixel(x, y)
            if rendu and rendu[-1][0] == c:
                rendu[-1][1] += 1
            else:
                rendu.append([c, 1])
        return [(c, n) for c, n in rendu]

    # Le cadre « Booléens » : un trait d'un pixel, à l'encre, sur son bord gauche et sur son bord haut.
    assert plages(depart, 300, 16, 26) == [(clair["paper"], 4), (clair["ink"], 1), (clair["paper"], 5)]
    assert [depart.pixel(200, y) == clair["ink"] for y in (95, 96, 97)] == [False, True, False]
    # La barre d'écrans : l'onglet montré est plein, à l'encre ; les autres sont clairs.
    x0, y0, x1, y1 = etat["zones"]["barre/bools"]
    assert depart.pixel((x0 + x1) // 2, y0 + 3) == clair["ink"] and depart.pixel((x0 + x1) // 2, y1 - 4) == clair["ink"]
    x0, y0, x1, y1 = etat["zones"]["barre/textes"]
    assert depart.pixel((x0 + x1) // 2, y0 + 3) == clair["surface"]
    # Les voyants : un disque de vingt pixels, éteint, puis à sa couleur.
    for voyant in ("v_marche", "v_top", "v_tenu"):
        assert compte(depart, voyant, clair["led-off"]) > 60, voyant
    assert compte(tenu, "v_marche", clair["t-bool"]) > 60 and compte(tenu, "v_marche", clair["led-off"]) == 0
    assert compte(tenu, "v_tenu", clair["led-amber"]) > 60 and compte(tenu, "v_top", clair["led-off"]) > 60
    assert compte(arme, "v_top", clair["err"]) > 60 and compte(arme, "v_tenu", clair["led-off"]) > 60
    # Les barres : remplies à la couleur de leur type, à la part de leur valeur entre leurs bornes (2,5 sur 10 ; 40 sur 100).
    for barre, part in (("v_reel", 0.25), ("v_pct", 0.40)):
        x, y, largeur, _ = (int(v) for v in etat["items"][barre]["rect"])
        (plein, n_plein), (vide, n_vide), (bord, n_bord) = plages(depart, y + 28, x, x + largeur)[:3]
        assert plein == bord == clair["t-f64"] and vide == clair["surface"] and n_bord == 1, (barre, plein, vide, bord)
        assert (n_plein - 1) / (n_plein - 1 + n_vide) == pytest.approx(part, abs=0.015), (barre, n_plein, n_vide)
    # L'image : un point rouge, étiré à ses 36 pixels de côté.
    assert compte(depart, "logo", (255, 0, 0)) == 36 * 36 and etat["said"]["logo"] == "logo.png"


@a_l_ecran
def test_les_ecrans(tout, ecran, tmp_path):
    """Plusieurs écrans dans la fenêtre : elle en montre un, le premier au départ. La barre d'écrans et les boutons
    « Précédent » et « Suivant » en changent ; « Précédent » est éteint sur le premier écran, « Suivant » sur le dernier.
    Ce qui est sur un autre écran n'est ni dessiné ni atteint par la touche Tab ; ce qui n'a pas d'écran est sur tous.
    Un écran qui s'en va valide la saisie en cours et rend le clavier."""
    p = joue(ecran, tmp_path, tout.exe, """
        voir:#ecran=bools
        attendre:100
        etat:premier
        clic:avant
        attendre:150
        voir:#ecran=bools
        clic:apres
        voir:#ecran=textes
        attendre:100
        etat:deuxieme
        clic:barre/graphes
        voir:#ecran=graphes
        clic:apres
        attendre:150
        voir:#ecran=graphes
        etat:dernier
        clic:avant
        voir:#ecran=tableaux
        clic:barre/bools
        voir:#ecran=bools
        clic:octet
        taper:0x10
        clic:barre/textes
        voir:#ecran=textes
        attendre:100
        etat:parti
        fermer
    """)
    assert p.code == 0 and p.reglages == ["octet = 16", "arrêter = true"], p.erreurs
    premier, deuxieme, dernier, parti = (p.etat(nom) for nom in ("premier", "deuxieme", "dernier", "parti"))
    partout = ["apres", "arreter", "avant", "barre/bools", "barre/graphes", "barre/tableaux", "barre/textes"]
    dit = premier["said"]
    assert (dit["avant"], dit["apres"], dit["barre/bools"], dit["barre/textes"]) == ("Précédent (éteint)", "Suivant", "Booléens et nombres (montré)", "Textes et choix")
    assert all(z in premier["zones"] for z in partout + ["marche", "entier/plus", "pct"]) and "mot" not in premier["zones"] and "v_mot" not in dit
    # Le deuxième écran : ses éléments, et ceux de tous les écrans ; la touche Tab les suit dans l'ordre du modèle.
    assert all(z in deuxieme["zones"] for z in partout + ["mot", "couleur", "releve/f7/f2/plus"]) and "marche" not in deuxieme["zones"]
    assert "v_marche" not in deuxieme["said"] and "tours" in deuxieme["said"] and "titre" in deuxieme["said"] and deuxieme["said"]["avant"] == "Précédent"
    assert deuxieme["stops"] == ["barre/bools", "barre/textes", "barre/tableaux", "barre/graphes", "arreter", "avant", "apres", "mot", "notes", "couleur", "point/f1", "point/f2",
                                 "releve/f1", "releve/f7/f1", "releve/f7/f2", "releve/f3", "releve/f4", "releve/f5", "releve/f6"]
    assert (dernier["said"]["avant"], dernier["said"]["apres"], dernier["said"]["barre/graphes"]) == ("Précédent", "Suivant (éteint)", "Graphes (montré)")
    assert "apres" not in dernier["stops"] and "avant" in dernier["stops"]
    # La saisie laissée sur le premier écran est validée, et le clavier n'est plus à un champ que l'on ne voit pas.
    assert parti["focus"] == "barre/textes" and "écho octet = 16\n" in p.sortie


@a_l_ecran
def test_la_variable_de_l_ecran_montre(tout, ecran, tmp_path):
    """La variable que la vue lie à l'écran montré : un nombre, le rang de l'écran à partir de 0, ou un texte, son nom.
    En commande, la fenêtre la règle à chaque changement — au départ aussi, si elle ne désigne aucun écran — et suit ce
    qui s'y écrit ; une valeur qui ne désigne aucun écran laisse la fenêtre où elle est. En indicateur, seul le
    diagramme choisit l'écran : la barre et les boutons sont éteints tant qu'il tourne, et l'écran qui s'en va relâche
    le bouton qu'on y tenait ; quand il a fini, la fenêtre en change librement."""
    # Une commande, un nombre : « entier », qui vaut 7 au départ.
    p = joue(ecran, tmp_path / "rang", tout.exe, """
        voir:#ecran=bools
        clic:barre/tableaux
        voir:#ecran=tableaux
        clic:barre/bools
        voir:#ecran=bools
        clic:entier
        taper:3
        touche:Entrée
        voir:#ecran=graphes
        clic:avant
        voir:#ecran=tableaux
        clic:barre/bools
        voir:#ecran=bools
        clic:entier/plus
        voir:v_entier=5
        attendre:150
        voir:#ecran=bools
        fermer
    """, vue=dict(tout.vue, screen="a_entier"))
    assert p.code == 0 and p.reglages == ["entier = 0", "entier = 2", "entier = 0", "entier = 3", "entier = 2", "entier = 0", "entier = 5", "arrêter = true"], p.erreurs

    # Une commande, un texte : « mot ».
    p = joue(ecran, tmp_path / "nom", tout.exe, """
        voir:#ecran=bools
        clic:barre/textes
        voir:#ecran=textes
        clic:mot
        taper:graphes
        touche:Entrée
        voir:#ecran=graphes
        clic:barre/textes
        voir:#ecran=textes
        clic:mot
        taper:nulle part
        touche:Entrée
        voir:v_mot=nulle part
        attendre:150
        voir:#ecran=textes
        fermer
    """, vue=dict(tout.vue, screen="a_mot"))
    assert p.code == 0 and p.reglages == ['mot = "bools"', 'mot = "textes"', 'mot = "graphes"', 'mot = "textes"', 'mot = "nulle part"', "arrêter = true"], p.erreurs

    # Un indicateur : « écho entier », que le diagramme recopie de « entier ». Le bouton « Maintenir » est tenu quand
    # l'écran change : il est relâché. « Arrêter » finit le diagramme, la fenêtre reste, et change alors d'écran.
    p = joue(ecran, tmp_path / "indicateur", tout.exe, """
        voir:#ecran=bools
        voir:v_entier=7
        etat:depart
        clic:barre/graphes
        attendre:150
        voir:#ecran=bools
        clic:entier
        taper:1
        appuyer:tenu
        voir:#ecran=textes
        lacher
        attendre:100
        etat:mene
        clic:arreter
        voir:#fin=1
        clic:barre/graphes
        voir:#ecran=graphes
        etat:libre
        fermer
    """, vue=dict(tout.vue, screen="s_entier"))
    assert p.code == 0 and sorted(p.reglages[:2]) == ["entier = 1", "maintien = true"] and p.reglages[2:] == ["maintien = false", "arrêter = true (armé)"], p.reglages
    depart, mene, libre = p.etat("depart"), p.etat("mene"), p.etat("libre")
    assert {cle: depart["said"][cle] for cle in ("avant", "apres", "barre/bools", "barre/graphes")} == {
        "avant": "Précédent (éteint)", "apres": "Suivant (éteint)", "barre/bools": "Booléens et nombres (montré)", "barre/graphes": "Graphes (éteint)"}
    assert not {"avant", "apres", "barre/graphes"} & set(depart["stops"]) and mene["said"]["barre/textes"] == "Textes et choix (montré)"
    assert libre["ended"] is True and libre["said"]["barre/textes"] == "Textes et choix" and libre["said"]["barre/graphes"] == "Graphes (montré)"


@a_l_ecran
def test_le_clavier(tout, ecran, tmp_path):
    """La fenêtre se pilote sans souris. Tab passe d'un élément réglable au suivant, dans l'ordre du modèle, et revient
    au premier après le dernier ; Maj+Tab remonte. Ce qui est éteint et ce qui ne se règle pas sont sautés. Espace
    bascule un interrupteur et une case, Entrée et Espace pressent un bouton ; les flèches règlent un champ d'un pas, une
    glissière d'un pas — un deux-centième de son étendue pour un flottant qui n'en dit pas. L'anneau du clavier ne se
    montre qu'à qui s'en sert, et un clic hors de tout rend le clavier. « tab », dans le modèle, donne un rang : ces
    éléments-là passent d'abord, du plus petit rang au plus grand, puis les autres."""
    p = joue(ecran, tmp_path / "ordre", tout.exe, """
        voir:v_entier=7
        clic:marche
        voir:v_marche=en marche
        etat:souris
        touche:Tab
        etat:suivant
        clic:#fenetre@0.5,0.99
        attendre:100
        etat:rendu
        touche:Tab
        etat:premier
        touche:Maj+Tab
        etat:dernier
        touche:Tab
        touche:Tab
        touche:Tab
        touche:Tab
        touche:Tab
        touche:Tab
        touche:Tab
        etat:interrupteur
        touche:Espace
        voir:v_marche=à l'arrêt
        touche:Tab
        touche:Espace
        voir:v_option=faux
        touche:Tab
        touche:Entrée
        voir:v_top=faux
        touche:Tab
        touche:Espace
        voir:v_tenu=faux
        touche:Tab
        touche:Tab
        touche:Tab
        etat:champ
        touche:Haut
        voir:v_entier=12
        touche:Bas
        touche:Bas
        voir:v_entier=2
        touche:Tab
        touche:Droite
        voir:v_reel=2.5 V
        voir:reel=2.55 V
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        etat:remonte
        fermer
    """)
    assert p.code == 0, p.erreurs
    assert p.reglages == ["marche = true", "marche = false", "option = false", "impulsion = true (armé)", "maintien = true", "maintien = false", "entier = 12", "entier = 7",
                          "entier = 2", "réel = 2.55", "arrêter = true"], p.reglages
    a = {nom: p.etat(nom) for nom in ("souris", "suivant", "rendu", "premier", "dernier", "interrupteur", "champ", "remonte")}
    qui = {nom: (etat["focus"], etat["focusVisible"]) for nom, etat in a.items()}
    assert qui == {"souris": ("marche", False), "suivant": ("option", True), "rendu": ("", False), "premier": ("barre/bools", True), "dernier": ("pct", True),
                   "interrupteur": ("marche", True), "champ": ("entier", True), "remonte": ("bascule", True)}, qui
    # « Précédent » est éteint sur le premier écran : Tab le saute ; les indicateurs, les cadres et les titres aussi.
    assert a["premier"]["stops"] == ["barre/bools", "barre/textes", "barre/tableaux", "barre/graphes", "arreter", "apres", "marche", "option", "top", "tenu", "bascule", "arme",
                                     "entier", "reel", "octet", "grand", "simple", "pct"]

    modele = json.loads(json.dumps(tout.vue))
    for element in modele["items"]:
        if element["id"] in ("pct", "arreter", "marche"):
            element["tab"] = 1 if element["id"] == "pct" else 2
    p = joue(ecran, tmp_path / "rangs", tout.exe, """
        voir:v_entier=7
        touche:Tab
        voir:#clavier=pct
        touche:Tab
        voir:#clavier=arreter
        touche:Tab
        voir:#clavier=marche
        touche:Tab
        voir:#clavier=barre/bools
        etat:rangs
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        voir:#clavier=simple
        fermer
    """, vue=modele)
    assert p.code == 0 and p.reglages == ["arrêter = true"], p.erreurs
    assert p.etat("rangs")["stops"] == ["pct", "arreter", "marche", "barre/bools", "barre/textes", "barre/tableaux", "barre/graphes", "apres", "option", "top", "tenu", "bascule",
                                        "arme", "entier", "reel", "octet", "grand", "simple"]


# --- les boîtes de dialogue, la fin du diagramme, la fermeture ------------------------------------------------------------------

def programme_de(poste, racine, nom, diagramme, elements, fichiers=None, **fenetre):
    """Un projet dont la vue dessinée montre ces éléments dans une fenêtre de bureau, compilé : (dossier, exécutable)."""
    modele = {"format": 2, "window": {"title": nom, "w": 420, "h": 260, "kind": "desktop", **fenetre}, "items": elements}
    d = vue(projet(str(racine), {"Main": diagramme}, nom=nom), modele, fichiers or {})
    return d, construit(poste, d)


@a_l_ecran
def test_les_boites_de_dialogue(poste, ecran, tmp_path):
    """Un message, une question, une saisie s'ouvrent dans la fenêtre, par-dessus la vue, qui ne se règle plus tant
    qu'une boîte attend. Le premier bouton a le clavier : Entrée le presse, Tab passe au suivant ; dans une saisie, le
    champ a le clavier, son texte de départ est sélectionné, Entrée valide. Échap referme une boîte qui peut l'être sans
    réponse — une saisie —, pas les autres. Le diagramme reçoit chaque réponse ; quand il a fini, la fenêtre le dit."""
    _, exe = programme_de(poste, tmp_path, "Boites", dialogues(), [
        {"id": "oui", "kind": "led", "var": "oui", "x": 20, "y": 20}, {"id": "nom", "kind": "text", "var": "nom", "x": 20, "y": 80},
        {"id": "valide", "kind": "led", "var": "valide", "x": 20, "y": 150}])
    p = joue(ecran, tmp_path / "clavier", exe, """
        voir:#boite~Prêt ?
        attendre:150
        etat:message
        capture:message
        touche:Échap
        attendre:150
        voir:#boite~Prêt ?
        touche:Entrée
        voir:#boite~Continuer ?
        attendre:100
        etat:question
        touche:Tab
        attendre:100
        etat:non
        touche:Entrée
        voir:#boite~Votre nom
        voir:#clavier=boite/saisie
        etat:saisie
        taper:Ada
        touche:Entrée
        voir:nom=Ada
        voir:#fin=1
        attendre:150
        etat:fin
        capture:fin
        fermer
    """)
    assert p.code == 0 and p.reglages == [] and p.sortie.splitlines() == ["oui = false", "nom = Ada", "validé = true"], p.sortie + p.erreurs
    message, question, non, saisie, fin = (p.etat(nom) for nom in ("message", "question", "non", "saisie", "fin"))
    boite = lambda etat: {cle: etat["dialog"][cle] for cle in ("kind", "title", "text", "buttons", "value", "button", "typing")}
    assert boite(message) == {"kind": "message", "title": "Banc", "text": "Prêt ?", "buttons": ["OK"], "value": "", "button": 0, "typing": False}
    # Tant qu'une boîte attend, rien d'autre ne se règle : la vue n'a plus de zone, et son image est assombrie.
    assert sorted(message["zones"]) == ["boite/0"] and message["ended"] is False
    assert sum(p.image("message").pixel(4, 4)) < sum(p.image("fin").pixel(4, 4)) - 150
    assert boite(question) == {"kind": "question", "title": "", "text": "Continuer ?", "buttons": ["Oui", "Non"], "value": "", "button": 0, "typing": False}
    assert non["dialog"]["button"] == 1 and sorted(non["zones"]) == ["boite/0", "boite/1"]
    assert boite(saisie) == {"kind": "input", "title": "", "text": "Votre nom", "buttons": ["Valider", "Annuler"], "value": "personne", "button": -1, "typing": True}
    assert sorted(saisie["zones"]) == ["boite/0", "boite/1", "boite/saisie"]
    assert fin["dialog"] is None and fin["ended"] is True and fin["status"] == "Programme terminé" and fin["said"] == {"oui": "faux", "nom": "Ada", "valide": "vrai"}

    # À la souris ; la saisie refermée par Échap rend son texte de départ, sans validation.
    p = joue(ecran, tmp_path / "souris", exe, """
        voir:#boite~Prêt ?
        clic:boite/0
        voir:#boite~Continuer ?
        clic:boite/0
        voir:#boite~Votre nom
        voir:oui=vrai
        taper:Ada
        touche:Échap
        voir:#fin=1
        fermer
    """)
    assert p.code == 0 and p.sortie.splitlines() == ["oui = true", "nom = personne", "validé = false"], p.sortie + p.erreurs
    # … et par son bouton « Annuler ».
    p = joue(ecran, tmp_path / "annuler", exe, """
        voir:#boite~Prêt ?
        clic:boite/0
        voir:#boite~Continuer ?
        clic:boite/1
        voir:#boite~Votre nom
        taper:Ada
        clic:boite/1
        voir:#fin=1
        fermer
    """)
    assert p.code == 0 and p.sortie.splitlines() == ["oui = false", "nom = personne", "validé = false"], p.sortie + p.erreurs


@a_l_ecran
def test_les_demandes_de_la_console(poste, ecran, tmp_path):
    """Un programme à fenêtre de bureau n'a pas de console non plus : « Demander un texte », « un nombre », « un entier »,
    « oui ou non » et « Attendre la touche Entrée » s'ouvrent en boîtes dans sa fenêtre. Là où il faut un nombre, la
    boîte n'en accepte pas d'autre : elle dit ce qu'elle attend et garde la saisie. La virgule et l'hexadécimal se
    lisent comme dans la console."""
    _, exe = programme_de(poste, tmp_path, "Demandes", demandes(), [
        {"id": "nom", "kind": "text", "var": "nom", "x": 20, "y": 20}, {"id": "tension", "kind": "field", "var": "tension", "x": 20, "y": 80},
        {"id": "voies", "kind": "field", "var": "voies", "x": 220, "y": 80}, {"id": "pret", "kind": "led", "var": "pret", "x": 20, "y": 150}])
    p = joue(ecran, tmp_path / "passe", exe, """
        voir:#boite~Nom ?
        voir:#clavier=boite/saisie
        etat:nom
        taper:Zoé
        clic:boite/0
        voir:#boite~Tension ?
        taper:abc
        touche:Entrée
        attendre:150
        etat:refus
        touche:Ctrl+A
        taper:3,5
        touche:Entrée
        voir:#boite~Voies ?
        taper:1.5
        touche:Entrée
        attendre:150
        etat:entier
        touche:Ctrl+A
        taper:0x10
        touche:Entrée
        voir:#boite~Prêt ?
        etat:pret
        touche:Entrée
        voir:#boite~Entrée pour finir
        etat:pause
        touche:Espace
        voir:#fin=1
        fermer
    """)
    assert p.code == 0 and p.sortie.splitlines() == ["nom = Zoé", "tension = 3.5", "voies = 16", "prêt = true"], p.sortie + p.erreurs
    nom, refus, entier, pret, pause = (p.etat(x)["dialog"] for x in ("nom", "refus", "entier", "pret", "pause"))
    assert (nom["kind"], nom["text"], nom["buttons"], nom["value"], nom["typing"]) == ("input", "Nom ? ", ["Valider"], "", True)
    assert (refus["text"], refus["value"], refus["refusal"]) == ("Tension ? ", "abc", "Un nombre est attendu, par exemple 12 ou 3,5.")
    assert (entier["text"], entier["value"], entier["refusal"]) == ("Voies ? ", "1.5", "Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.")
    assert (pret["kind"], pret["buttons"], pret["button"]) == ("question", ["Oui", "Non"], 0)
    assert (pause["kind"], pause["text"], pause["buttons"]) == ("message", "Entrée pour finir", ["Continuer"])


@a_l_ecran
def test_la_fin_du_diagramme(tout, poste, ecran, tmp_path):
    """Quand le diagramme a fini, la fenêtre reste et le dit : « Programme terminé », que l'on efface d'un clic. Ses
    commandes ne règlent plus rien et ne prennent plus le clavier ; elle change encore d'écran. La fermer finit le
    programme, avec le code du diagramme. Une vue qui le demande (« end » : « close ») se ferme d'elle-même. Une erreur
    que rien n'attrape s'écrit dans la fenêtre, en rouge, et la tient ouverte même si elle devait se fermer : le
    programme rend 1, l'erreur sur sa sortie d'erreur, comme tout programme."""
    p = joue(ecran, tmp_path / "reste", tout.exe, """
        voir:v_entier=7
        clic:arreter
        voir:#fin=1
        voir:#etat=Programme terminé
        etat:fin
        clic:marche
        clic:entier/plus
        clic:barre/textes
        voir:#ecran=textes
        clic:mot
        taper:abc
        touche:Entrée
        clic:etat
        voir:#etat=
        etat:apres
        fermer
    """)
    assert p.code == 0 and p.reglages == ["arrêter = true (armé)"] and "écho entier = 7\n" in p.sortie and "écho mot = été\n" in p.sortie, p.sortie + p.erreurs
    fin, apres = p.etat("fin"), p.etat("apres")
    assert (fin["ended"], fin["code"], fin["error"], fin["status"], fin["statusError"]) == (True, 0, "", "Programme terminé", False)
    assert fin["stops"] == ["barre/bools", "barre/textes", "barre/tableaux", "barre/graphes", "apres"]
    assert apres["status"] == "" and apres["focus"] == "" and apres["said"]["mot"] == "été" and "etat" not in apres["zones"]

    # « end » : « close ». Personne ne ferme la fenêtre : elle s'en va avec le diagramme, une fois le scénario joué.
    p = joue(ecran, tmp_path / "ferme", tout.exe, """
        voir:v_entier=7
        clic:arreter
        voir:#fin=1
        etat:fin
    """, vue=dict(tout.vue, end="close"))
    assert p.code == 0 and p.reglages == ["arrêter = true (armé)"] and "écho entier = 7\n" in p.sortie and p.etat("fin")["status"] == "", p.sortie + p.erreurs

    _, sonde = programme_de(poste, tmp_path, "Sonde", erreur(), [{"id": "n", "kind": "field", "var": "n", "x": 20, "y": 20}], end="close")
    p = joue(ecran, tmp_path / "erreur", sonde, """
        voir:#fin=1
        attendre:150
        etat:erreur
        capture:erreur
        fermer
    """)
    message = "Erreur 7 : la sonde ne répond pas (VI « Main », bloc e)"
    assert p.code == 1 and p.sortie == "" and p.erreurs.strip().splitlines() == [message], p.erreurs
    etat = p.etat("erreur")
    assert (etat["ended"], etat["code"], etat["error"], etat["statusError"]) == (True, 1, message, True) and etat["said"]["n"] == "1"
    assert etat["status"] == "Le programme s'est arrêté sur une erreur.\n" + message
    # La ligne d'état, en bas de la fenêtre, sur le rouge que la page d'un programme donne à la sienne (web/js/filaire.js).
    x0, y0, x1, y1 = (int(v) for v in etat["zones"]["etat"])
    image, rouge = p.image("erreur"), couleur_css(re.search(r"#filaire-etat\.erreur \{ background: (#[0-9a-f]{6}); \}", lit(ROOT, "web", "js", "filaire.js")).group(1))[:3]
    assert y1 > 150 and sum(image.pixel(x, y) == rouge for y in range(y0, y1) for x in range(x0, x1)) > (x1 - x0) * (y1 - y0) // 2


@a_l_ecran
def test_fermer_la_fenetre(tout, poste, ecran, tmp_path):
    """Fermer la fenêtre d'un programme qui tourne met sa commande d'arrêt à vrai : le diagramme finit de lui-même, écrit
    ses sorties, et le programme rend son code. S'il ne finit pas dans le délai (dix secondes ; ici FILAIRE_IHM_STOP_MS),
    ou si la vue n'a pas de commande d'arrêt, le programme s'arrête là, comme un programme dont on ferme la fenêtre :
    code 0, sans ses sorties. Une boîte de dialogue en attente n'y change rien. Une vue peut rendre la croix inactive
    tant que le diagramme tourne (« closable » : false) : la demande est alors ignorée, et la commande d'arrêt n'est pas
    touchée. Sans écran, la fenêtre ne s'ouvre pas : le programme le dit et rend 3."""
    p = joue(ecran, tmp_path / "arret", tout.exe, "voir:v_entier=7\nfermer")
    assert p.code == 0 and p.reglages == ["arrêter = true"] and "écho entier = 7\n" in p.sortie and re.search(r"^tours = \d+$", p.sortie, re.M) and p.duree < 8, p.sortie

    p = joue(ecran, tmp_path / "sans", tout.exe, "voir:v_entier=7\nfermer", vue=dict(tout.vue, stop=""))
    assert p.code == 0 and p.reglages == [] and p.sortie == "" and p.duree < 5, (p.sortie, p.duree)

    # La commande d'arrêt est ici « marche », que le diagramme n'écoute pas : il a 600 ms, puis le programme finit.
    p = joue(ecran, tmp_path / "sourd", tout.exe, "voir:v_entier=7\nfermer", vue=dict(tout.vue, stop="a_marche"), env={"FILAIRE_IHM_STOP_MS": "600"})
    assert p.code == 0 and p.reglages == ["marche = true"] and p.sortie == "" and 0.6 < p.duree < 8, (p.sortie, p.duree)

    p = joue(ecran, tmp_path / "croix", tout.exe, """
        voir:v_entier=7
        fermer
        attendre:400
        voir:#fin=0
        etat:ignoree
        clic:arreter
        voir:#fin=1
        fermer
    """, vue=dict(tout.vue, closable=False))
    assert p.code == 0 and p.reglages == ["arrêter = true (armé)"] and "écho entier = 7\n" in p.sortie and p.etat("ignoree")["ended"] is False, p.sortie + p.erreurs

    _, boites = programme_de(poste, tmp_path, "Boites", dialogues(), [{"id": "nom", "kind": "text", "var": "nom", "x": 20, "y": 80}])
    p = joue(ecran, tmp_path / "boite", boites, "voir:#boite~Prêt ?\nfermer")
    assert p.code == 0 and p.sortie == "" and p.duree < 5, (p.sortie, p.duree)

    sans_ecran = {cle: valeur for cle, valeur in os.environ.items() if cle not in ("DISPLAY", "WAYLAND_DISPLAY")}
    r = subprocess.run([tout.exe], capture_output=True, text=True, timeout=30, env=sans_ecran)
    assert r.returncode == 3 and r.stdout == "" and r.stderr.startswith("Tout : La fenêtre du programme ne s'ouvre pas : "), r.stderr


# --- les événements : ce que l'utilisateur fait dans la fenêtre arrive aux structures d'événements -----------------------------

def elements_des_gestes(stop=True):
    """La vue du VI d'essai des événements (tests/test_evenements.py, ecoute) : ses commandes, et en face ce que ses cadres
    ont noté. « témoin » montre la même variable que le bouton « marche » : ce qu'elle vaut."""
    return [{"id": "marche", "kind": "button", "var": "marche", "x": 20, "y": 20, "w": 150, "text": "Marche"},
            {"id": "temoin", "kind": "check", "var": "marche", "x": 20, "y": 215},
            {"id": "consigne", "kind": "field", "var": "consigne", "x": 20, "y": 80},
            *([{"id": "stop", "kind": "button", "var": "stop", "x": 20, "y": 170, "w": 150, "text": "Stop"}] if stop else []),
            {"id": "dernier", "kind": "text", "var": "dernier", "x": 200, "y": 20, "w": 200},
            {"id": "etat", "kind": "led", "var": "etat", "x": 200, "y": 80},
            {"id": "vu", "kind": "field", "var": "vu", "x": 200, "y": 130, "digits": 1},
            {"id": "avant", "kind": "field", "var": "avant", "x": 310, "y": 130, "digits": 1},
            {"id": "tours", "kind": "field", "var": "tours", "x": 200, "y": 190},
            {"id": "fin", "kind": "text", "var": "fin", "x": 310, "y": 190, "w": 100}]


@a_l_ecran
def test_les_gestes_sont_des_evenements_pour_le_diagramme(poste, ecran, tmp_path):
    """Une structure d'événements (format 46 des VI) reçoit ce que l'utilisateur fait dans la fenêtre de bureau, comme
    elle le reçoit de la page d'un navigateur. Tant que rien ne se passe, son cadre « délai écoulé » compte ses tours.
    Un bouton pressé exécute le cadre qui l'écoute, qui lit le nom de la commande et sa valeur ; armé, il reste enfoncé
    le temps de ce cadre, puis retombe sans que le diagramme l'ait lu. Un nombre saisi arrive avec sa valeur d'avant.
    Fermer la fenêtre presse la commande d'arrêt, et cela aussi est un événement : son cadre finit la boucle, le
    diagramme écrit ses sorties et le programme rend 0. Sans commande d'arrêt, la structure qui attend « fenêtre fermée »
    la reçoit, et le diagramme a de même le temps de finir de lui-même — au lieu que le programme s'arrête là."""
    _, exe = programme_de(poste, tmp_path, "Gestes", ecoute(), elements_des_gestes(), stop="stop")
    p = joue(ecran, tmp_path / "gestes", exe, """
        voir:fin=pas finie
        attendre:700
        etat:veille
        clic:marche
        voir:dernier=marche
        voir:etat=vrai
        voir:temoin=faux
        clic:consigne
        taper:2.5
        touche:Entrée
        voir:vu=2.5
        voir:avant=1.5
        etat:regle
        fermer
    """)
    assert p.code == 0, p.erreurs
    assert p.reglages == ["marche = true (armé)", "consigne = 2.5", "stop = true"], p.reglages
    veille, regle = p.etat("veille"), p.etat("regle")
    assert int(veille["said"]["tours"]) >= 2 and veille["said"]["dernier"] == "" and veille["said"]["vu"] == "0.0", veille["said"]
    assert regle["said"]["fin"] == "pas finie" and regle["ended"] is False, regle["said"]
    for ligne in ("dernier = marche\n", "état = true\n", "vu = 2.5\n", "avant = 1.5\n", "fin = stop\n"):
        assert ligne in p.sortie, p.sortie
    assert p.duree < 8, p.duree

    # Sans commande d'arrêt : « fenêtre fermée » suffit au diagramme pour finir de lui-même, et il écrit ses sorties.
    _, sourd = programme_de(poste, tmp_path, "Fermee", ecoute(stop=False), elements_des_gestes(stop=False))
    p = joue(ecran, tmp_path / "fermee", sourd, "voir:fin=pas finie\nattendre:300\nfermer")
    assert p.code == 0 and p.reglages == [], (p.reglages, p.erreurs)
    assert "fin = \n" in p.sortie and re.search(r"^tours = \d+$", p.sortie, re.M) and p.duree < 8, (p.sortie, p.duree)


# --- les VI de rappel : un geste appelle un VI du projet ------------------------------------------------------------------------

def elements_des_rappels():
    """La vue du projet d'essai des VI de rappel (tests/test_rappels.py, banc) : une glissière, un champ et un bouton armé,
    chacun avec le sien ; en face, ce que ces VI écrivent. Le pas de la glissière est grand : un clic en son milieu donne 5,
    quelle que soit la police, dont les chiffres à côté d'elle prennent leur largeur."""
    return [{"id": "glisse", "kind": "slider", "var": "g1", "role": "control", "x": 20, "y": 20, "w": 160, "max": 10, "step": 5, "digits": 2, "on": "Doubler"},
            {"id": "mode", "kind": "field", "var": "g8", "role": "control", "x": 20, "y": 90, "on": "Noter"},
            {"id": "quitter", "kind": "button", "var": "stop", "x": 20, "y": 170, "w": 150, "text": "Quitter", "on": "Quitter"},
            {"id": "double", "kind": "field", "var": "g2", "x": 210, "y": 20, "digits": 2},
            {"id": "dernier", "kind": "text", "var": "g3", "x": 210, "y": 70, "w": 180},
            {"id": "gestes", "kind": "field", "var": "g4", "x": 210, "y": 120},
            {"id": "texte", "kind": "text", "var": "g5", "x": 210, "y": 190, "w": 80},
            {"id": "avant", "kind": "text", "var": "g6", "x": 310, "y": 190, "w": 80}]


@a_l_ecran
def test_les_vi_de_rappel(poste, ecran, tmp_path):
    """Un VI de rappel (format 50 des VI, format 7 des vues) est appelé depuis une fenêtre de bureau comme depuis la page
    d'un navigateur : ce qu'on règle prend la file des événements, et le programme appelle le VI ; la fenêtre n'a rien de
    plus à faire. Régler la glissière appelle le sien avec sa valeur ; un nombre saisi, le sien avec le nom de la
    commande, sa valeur et celle d'avant ; et la fenêtre montre ce qu'ils écrivent. Le bouton « Quitter », armé, appelle
    le VI qui quitte l'IHM : « Exécuter l'IHM » rend son code, le diagramme écrit ses sorties et la fenêtre se ferme avec
    lui. La croix, elle, finit « Exécuter l'IHM » en disant la fenêtre fermée."""
    d = vue(banc_des_rappels(tmp_path, elements=[], nom="Rappels"), dessin(elements_des_rappels(), w=420, h=260, kind="desktop", end="close"), {})
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    p = joue(ecran, tmp_path / "gestes", exe, """
        voir:double=0.00
        clic:glisse@0.5,0.5
        voir:double=10.00
        clic:mode
        taper:3
        touche:Entrée
        voir:dernier=mode
        etat:note
        clic:quitter
    """)
    assert p.code == 0 and p.reglages == ["consigne = 5", "mode = 3", "stop = true (armé)"], (p.reglages, p.erreurs)
    dit = p.etat("note")["said"]
    assert (dit["glisse"], dit["double"], dit["gestes"], dit["texte"], dit["avant"]) == ("5.00", "10.00", "1", "3", "0"), dit
    assert p.sortie == "code = 7\nfermée = false\n" and p.duree < 8, (p.sortie, p.duree)
    p = joue(ecran, tmp_path / "croix", exe, "voir:double=0.00\nattendre:200\nfermer")
    assert p.code == 0 and p.reglages == [] and p.sortie == "code = 0\nfermée = true\n" and p.duree < 8, (p.sortie, p.erreurs, p.duree)


@a_l_ecran
def test_le_vi_de_rappel_d_une_barre_de_menus_et_d_onglets(poste, ecran, tmp_path):
    """Une barre de menus, des onglets d'une fenêtre de bureau appellent le leur comme ceux d'une page : à chaque article
    choisi, le même deux fois de suite compris, à chaque onglet que l'utilisateur montre. Le VI reçoit le nom de l'article,
    de l'onglet, et ce qu'il y avait avant."""
    vus = [e for e in elements_des_rappels() if e["id"] in ("dernier", "gestes", "texte", "avant")]
    d = vue(banc_des_rappels(tmp_path, elements=[], principal=lambda e: execute_l_ihm(e, CHOISIES), nom="Choix"),
            {**dessin([BARRE, {**FEUILLETS, "w": 170}, *vus], w=420, h=260, kind="desktop", end="close"), "vars": EN_COMMANDE}, {})
    assert verifie(d) == (0, [], [])
    p = joue(ecran, tmp_path / "gestes", construit(poste, d), """
        voir:feuillets=mesures
        clic:menus/fichier
        clic:menus/ouvrir
        voir:gestes=1
        clic:menus/fichier
        clic:menus/ouvrir
        voir:gestes=2
        etat:article
        clic:feuillets/reglages
        voir:gestes=3
        etat:onglet
        fermer
    """)
    assert p.code == 0 and p.reglages == ['choix = "ouvrir"', 'choix = "ouvrir"', 'onglet = "reglages"'], (p.reglages, p.erreurs)
    dits = [[p.etat(nom)["said"][e] for e in ("dernier", "texte", "avant")] for nom in ("article", "onglet")]
    assert dits == [["choix", "ouvrir", "ouvrir"], ["onglet", "reglages", "mesures"]] and p.sortie == "code = 0\nfermée = true\n", (dits, p.sortie)


# --- ce qu'on fait d'un élément sans rien y régler : un clic, une touche, le clavier qui vient ou qui s'en va -------------------

def au_point(x, y, l=700, h=560):
    """La cible d'un scénario à cet endroit de la vue, en pixels du modèle : là où rien ne se règle, aucune zone ne se dit."""
    return f"#fenetre@{(x + 0.5) / l},{(y + 0.5) / h}"


@avec_xdotool
def test_les_gestes_sur_un_element(poste, ecran, tmp_path):
    """Un clic, un double clic, une touche, le clavier qui vient à un élément ou qui s'en va (format 51 des VI, format 9 des
    vues) : la fenêtre de bureau les annonce comme la page d'un navigateur (tests/test_ui_gestes.py joue la même vue). Le VI
    que l'élément nomme pour ce geste reçoit son ID, l'endroit, la touche, la valeur montrée. Un clic vient après la valeur
    qu'il a changée ; un geste vaut pour l'élément, puis pour ce qui le contient. Un bouton pressé au clavier n'est pas
    cliqué. Rien ne s'annonce d'un élément grisé, d'une glissière qu'on tire, ni du clavier qui passe d'un élément d'un
    panneau à l'autre. Un texte ne prend le pointeur que parce qu'un clic y est attendu."""
    d = vue(globales(projet(str(tmp_path), {"Main": principal_des_gestes([]), "Noter": rappel_des_gestes(), "Quitter": quitter()}, nom="Banc"), GLOBALES),
            banc_dessine(kind="desktop", end="close"), {})
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    rien = "?|?|0.5|-1|?"                      # ce que lit une entrée que le geste ne remplit pas : sa valeur initiale
    p = joue(ecran, tmp_path / "gestes", exe, f"""
        voir:Compte=0
        clic:{au_point(30, 25)}
        voir:Compte=1
        attendre:600
        double:{au_point(32, 26)}
        voir:Compte=4
        clic:Bascule
        voir:Compte=6
        touche:Espace
        voir:Compte=7
        clic:{au_point(200, 75)}
        clic:{au_point(170, 25)}
        appuyer:Saisie@0.95,0.5
        voir:Compte=8
        lacher
        voir:Compte=9
        touche:Fin
        touche:A
        taper:a
        touche:Entrée
        voir:Compte=15
        touche:Tab
        voir:Compte=17
        etat:panneau
        appuyer:Glissiere@0.3,0.5
        survol:Glissiere@0.6,0.5
        lacher
        attendre:200
        clic:Glissiere@0.5,0.5
        voir:Compte=19
        clic:{au_point(400, 540)}
        voir:Compte=20
        clic:Feuillets/reglages
        voir:Compte=21
        clic:Barre/fichier
        voir:Compte=22
        clic:Barre/ouvrir
        voir:Compte=23
        attendre:200
        etat:fin
        clic:Fin
    """)
    notes = p.etat("fin")["said"]["Journal"].strip().split("\n")
    assert p.code == 0 and len(notes) == 23, (notes, p.erreurs)
    assert notes[:4] == ["clic|Titre|?|?|10|5|?", "clic|Titre|?|?|12|6|?", "clic|Titre|?|?|12|6|?", "double clic|Titre|?|?|12|6|?"], notes[:4]
    assert notes[4] == "changement|marche|true|false|0.5|-1|?" and re.fullmatch(r"clic\|Bascule\|true\|true\|\d+\|\d+\|\?", notes[5]), notes[4:6]
    assert notes[6] == "changement|marche|false|true|0.5|-1|?", notes[6]                                  # au clavier : sa valeur, sans clic
    assert notes[7] == f"focus reçu|Reglages|{rien}" and re.fullmatch(r"clic\|Reglages\|\?\|\?\|\d+\|\d+\|\?", notes[8]), notes[7:9]
    saisie = lambda valeur, touche: [f"touche|Saisie|{valeur}|{valeur}|0.5|-1|{touche}", f"touche|Reglages|?|?|0.5|-1|{touche}"]             # noqa: E731
    assert notes[9:17] == [*saisie("banc", "Fin"), *saisie("banc", "A"), *saisie("banca", "Entrée"), *saisie("banca", "Tab")], notes[9:17]
    assert p.etat("panneau")["focus"].startswith("Glissiere"), p.etat("panneau")["focus"]                  # le clavier n'a pas quitté le panneau
    assert re.fullmatch(r"clic\|Glissiere\|5\|5\|\d+\|\d+\|\?", notes[17]) and re.fullmatch(r"clic\|Reglages\|\?\|\?\|\d+\|\d+\|\?", notes[18]), notes[17:19]
    assert notes[19] == f"focus perdu|Reglages|{rien}", notes[19]
    # Des onglets, une barre de menus disent la variable qu'ils règlent, une fois qu'elle l'est ; la liste d'un menu est la barre.
    for lue, attendue in zip(notes[20:], (r"clic\|Feuillets\|reglages\|reglages", r"clic\|Barre\|\|", r"clic\|Barre\|ouvrir\|ouvrir")):
        assert re.fullmatch(attendue + r"\|-?\d+\|-?\d+\|\?", lue), notes[20:]
    assert p.sortie == "code = 7\nfermée = false\n", p.sortie

    # Au vrai clavier : une touche qui écrit dans un champ arrive après le texte qu'elle a changé, si le champ le donne
    # pendant la saisie.
    lance = Lance(ecran, tmp_path / "clavier", exe, "voir:Compte=0\nattendre:300\netat:pret\nvoir:Compte=10\netat:ecrit\nvoir:#fin=1")
    pret, f = lance.etat("pret"), lance.fenetre("Rappels")
    lance.x("windowactivate", "--sync", f)
    lance.clic(f, pret, "Saisie", 0.95)
    lance.x("key", "--delay", "60", "End", "x", "y", "BackSpace")
    ecrit = lance.etat("ecrit")["said"]["Journal"].strip().split("\n")
    assert ecrit[2:] == [*saisie("banc", "Fin"), *saisie("bancx", "X"), *saisie("bancxy", "Y"), *saisie("bancx", "Retour arrière")], ecrit
    lance.clic(f, pret, "Fin")
    assert lance.finit().code == 0


@a_l_ecran
def test_les_gestes_dans_une_fenetre_a_l_echelle(poste, ecran, tmp_path):
    """Une fenêtre plus grande que sa vue, dont le contenu suit la taille. L'endroit d'un clic se compte en pixels du modèle,
    depuis le coin de l'élément, puis de la fenêtre. Un geste attendu par la variable que montre un élément arrive, quel que
    soit l'ID de cet élément. Dans un texte de plusieurs lignes, Entrée arrive après la ligne qu'elle ajoute. Une boîte de
    dialogue garde ses touches et ses clics, celui qu'on fait à côté d'elle compris, même relâché une fois qu'elle s'en est
    allée : rien ne s'en dit à la fenêtre, ni après. Un texte dont on attend un clic le prend au bouton qu'il couvre ; un autre
    laisse le sien au champ qu'il couvre. Des onglets ont le clavier, quel que soit celui qu'on choisit : passer de l'un à
    l'autre n'est ni le perdre, ni le recevoir."""
    lues = ("compte", "x", "y", "qui", "ex", "ey", "frappe", "lu", "key", "vu", "fois")
    textes = [{"id": nom, "kind": "label", "text": nom, "x": x, "y": y, "w": 40, "h": 24} for nom, x, y in (("Calque", 60, 80), ("Voile", 100, 160))]
    elements = [*AVERTIS, *textes, {"id": "Feuillets", "kind": "tabs", "x": 40, "y": 450, "w": 300, "h": 60, "pages": PAGES},
                *({"id": nom, "kind": "text" if nom in ("qui", "frappe", "lu", "key", "vu") else "field", "var": nom, "x": 40 + 120 * (k % 3), "y": 220 + 55 * (k // 3), "w": 100}
                  for k, nom in enumerate(lues))]
    compte = [wr("wvu", "vu", 220, 20), rd("rfo", "fois", 40, 240), node("ifo", "num.inc", 140, 240), wr("wfo", "fois", 240, 244)]
    autre = cadre([geste("click", element="Voile"), geste("focus", element="Feuillets"), geste("blur", element="Feuillets")], compte,
                  [wire(80, ("E", "what"), ("wvu", "in")), wire(81, ("rfo", "out"), ("ifo", "x")), wire(82, ("ifo", "out"), ("wfo", "in"))])
    _, exe = programme_de(poste, tmp_path, "Avertis", avertit(encore=[autre], variables=[var("vu", "vu", "string", "out", ""), var("fois", "fois", "i32", "out", 0)]), elements,
                          w=400, h=520, fit="scale", stop="stop", end="close")
    ici = lambda x, y: au_point(x, y, 400, 520)                                                              # noqa: E731
    p = joue(ecran, tmp_path / "echelle", exe, f"""
        voir:compte=0
        taille:600x780
        attendre:300
        clic:{ici(70, 90)}
        voir:compte=1
        etat:clic
        touche:Fin
        voir:key=Fin
        touche:Entrée
        voir:compte=3
        etat:ligne
        clic:Avis@0.2,0.5
        voir:#boite~Attention
        attendre:150
        clic:{ici(370, 20)}
        attendre:150
        appuyer:{ici(370, 20)}
        touche:Entrée
        voir:compte=4
        attendre:150
        lacher
        attendre:200
        etat:lache
        attendre:600
        clic:Avis@0.2,0.5
        voir:#boite~Attention
        attendre:150
        clic:boite/0
        voir:compte=5
        attendre:300
        clic:{ici(370, 20)}
        voir:compte=6
        etat:vide
        clic:{ici(120, 172)}
        voir:compte=7
        attendre:100
        etat:voile
        clic:Feuillets/mesures
        voir:compte=8
        touche:Tab
        voir:#clavier=Feuillets/reglages
        voir:compte=9
        attendre:100
        etat:onglets
        clic:{ici(370, 20)}
        voir:compte=10
        voir:vu=focus perdu
        etat:apres
        clic:Fin
    """)
    clic, ligne, lache, vide, voile, onglets, apres = (p.etat(nom)["said"] for nom in ("clic", "ligne", "lache", "vide", "voile", "onglets", "apres"))
    la = lambda dit, **ou: all(abs(int(dit[k]) - v) <= 1 for k, v in ou.items())                             # noqa: E731 — à un pixel près
    assert clic["qui"] == "nom" and la(clic, x=70, y=90, ex=30, ey=50), clic
    assert (ligne["frappe"], ligne["key"], ligne["lu"]) == ("Entrée", "Entrée", "banc\n"), ligne
    assert lache["compte"] == "4" and p.etat("lache")["dialog"] is None, lache
    assert la(vide, x=370, y=20) and vide["fois"] == "0", vide
    assert (voile["vu"], voile["fois"]) == ("clic", "1") and p.etat("voile")["dialog"] is None, voile
    assert (onglets["vu"], onglets["fois"], apres["fois"]) == ("focus reçu", "2", "3"), (onglets, apres)
    assert p.code == 0, p.erreurs


@avec_xdotool
def test_de_vrais_gestes_sur_un_element(poste, ecran, tmp_path):
    """Les mêmes, par la souris et le clavier du système (xdotool) : un clic, un double clic, des touches. Une structure
    d'événements attend ce qui se fait dans toute la fenêtre, et les touches d'un champ : une frappe dans ce champ en fait
    deux. Une touche se dit du nom que lui donne la page : « A », « Ctrl+S », « Maj+Tab », « F5 », « ? » ; Maj seule n'en est
    pas une. Huit frappes d'un coup arrivent toutes, chacune après la lettre qu'elle écrit. Et une touche se dit du caractère
    qu'elle écrit sur un clavier français : « é », le « 2 » de Maj, « @ » et « € » d'AltGr."""
    elements = [{"id": "nom", "kind": "text", "var": "nom", "when": "input", "x": 20, "y": 20, "w": 160}, {"id": "stop", "kind": "button", "var": "stop", "x": 20, "y": 80, "w": 150, "text": "Stop"},
                *({"id": nom, "kind": "text" if nom in ("source", "what", "key", "lu") else "field", "var": nom, "x": 220, "y": 20 + 50 * k, "w": 160}
                  for k, nom in enumerate(("source", "what", "x", "y", "key", "compte", "lu")))]
    _, exe = programme_de(poste, tmp_path, "Attentif", attentif(geste("double"), lit=True), elements, w=420, h=390, stop="stop", end="close")
    frappes = [("F5", "F5"), ("a", "A"), ("shift+a", "Maj+A"), ("ctrl+s", "Ctrl+S"), ("question", "?"), ("Return", "Entrée"), ("KP_Enter", "Entrée"), ("Prior", "Page préc."), ("shift+Tab", "Maj+Tab")]
    etapes = "".join(f"\nvoir:key={nom}\nvoir:compte={k + 5}\netat:t{k}" for k, (_, nom) in enumerate(frappes))
    lance = Lance(ecran, tmp_path / "vrais", exe, "voir:compte=0\nattendre:300\netat:pret\nvoir:compte=1\netat:un\nvoir:compte=4\netat:quatre" + etapes
                  + f"\nvoir:compte={len(frappes) + 5}\netat:champ\nvoir:compte={len(frappes) + 21}\netat:rafale\nvoir:#fin=1")
    pret = lance.etat("pret")
    f = lance.fenetre("Attentif")
    lance.x("windowactivate", "--sync", f)
    lance.x("mousemove", "--window", f, "60", "300", "click", "1")
    un = lance.etat("un")["said"]
    assert (un["source"], un["what"], un["x"], un["y"]) == ("", "clic", "60", "300"), un
    time.sleep(0.7)                                                                             # que le clic d'avant ne compte pas pour un double clic
    lance.x("mousemove", "--window", f, "70", "310", "click", "--repeat", "2", "--delay", "80", "1")
    quatre = lance.etat("quatre")["said"]
    assert (quatre["what"], quatre["x"], quatre["y"]) == ("double clic", "70", "310"), quatre
    lance.x("key", "shift")
    for k, (touche, nom) in enumerate(frappes):
        lance.x("key", "--delay", "40", touche)
        assert lance.etat(f"t{k}")["said"]["what"] == "touche", (touche, nom)
    lance.clic(f, pret, "nom", 0.95)                                                             # il donne le clavier au champ, et prend tout son texte
    lance.etat("champ")
    lance.x("type", "--delay", "0", "aaaaaaaa")
    rafale = lance.etat("rafale")["said"]
    assert (rafale["key"], rafale["nom"], rafale["lu"]) == ("A", "a" * 8, "a" * 8), rafale
    lance.clic(f, pret, "stop")
    p = lance.finit()
    assert p.code == 0, p.erreurs

    # Sur un clavier français.
    frappes = [("eacute", "é"), ("2", "2"), ("at", "@"), ("EuroSign", "€"), ("q", "Q"), ("KP_1", "1")]
    disposition = lambda nom: subprocess.run(["setxkbmap", nom], env=dict(os.environ, **ecran), check=True, timeout=30)             # noqa: E731
    disposition("fr")
    try:
        lance = Lance(ecran, tmp_path / "azerty", exe, "voir:compte=0\nattendre:300\netat:pret\nvoir:compte=1\netat:un"
                      + "".join(f"\nvoir:key={nom}\nvoir:compte={2 * k + 3}\netat:t{k}" for k, (_, nom) in enumerate(frappes)) + "\nvoir:#fin=1")
        pret, f = lance.etat("pret"), lance.fenetre("Attentif")
        lance.x("windowactivate", "--sync", f)
        lance.clic(f, pret, "nom", 0.95)
        lance.etat("un")
        for k, (touche, _) in enumerate(frappes):
            lance.x("key", "--delay", "40", touche)
            lu = lance.etat(f"t{k}")["said"]
        assert lu["nom"] == "é2@€q1", lu               # le clic qui a donné le clavier au champ a pris tout son texte
        lance.clic(f, pret, "stop")
        p = lance.finit()
    finally:
        disposition("us")
    assert p.code == 0, p.erreurs


# --- les propriétés : un réglage que le diagramme écrit rhabille l'élément -----------------------------------------------------

def diagramme_des_reglages():
    """Le VI d'essai des propriétés. À chaque tour, tant que « écrire » est vrai, trois nœuds « Propriétés » écrivent : le
    maximum (« maxi »), le libellé (« texte ») et les décimales (« chiffres ») de la variable « jauge » — de tous les
    éléments qui la montrent ; le texte (« texte ») de l'élément « titre » ; la gauche et la largeur (« place ») de
    l'élément « cadre ». Et un quatrième écrit sans cesse les décimales du champ « place » — le rang du tour, modulo 7 :
    ce champ est refait pendant qu'on y écrit."""
    ecrit = cadres("C", "case", 40, 60, 460, 380, frames=[
        ([rd("rm", "maxi", 20, 20), rd("rt", "texte", 20, 90), rd("rc", "chiffres", 20, 160), rd("rp", "place", 20, 250),
          prop("PJ", 220, 20, ["=max", "=label", "=digits"], {"var": "jauge"}),
          prop("PT", 220, 170, ["=text"], {"element": "titre"}),
          prop("PC", 220, 250, ["=x", "=w"], {"element": "cadre"})],
         [wire(30, ("rm", "out"), ("PJ", "=max")), wire(31, ("rt", "out"), ("PJ", "=label")), wire(32, ("rc", "out"), ("PJ", "=digits")),
          wire(33, ("rt", "out"), ("PT", "=text")), wire(34, ("rp", "out"), ("PC", "=x")), wire(35, ("rp", "out"), ("PC", "=w"))]),
        ([], []),
    ])
    variables = [var("ecrire", "écrire", "bool", "in", False), var("maxi", "maxi", "f64", "in", 50), var("texte", "texte", "string", "in", "Tension"),
                 var("chiffres", "chiffres", "i32", "in", 2), var("place", "place", "i32", "in", 120), var("stop", "stop", "bool", "in", False),
                 var("jauge", "jauge", "f64", "out", 0), var("tours", "tours", "i32", "out", 0)]
    sans_cesse = [prop("PF", 600, 300, ["=digits"], {"var": "place"}), node("mo", "num.quotrem", 520, 300), const("c7", "i32", 7, 440, 340)]
    fils = [wire(1, ("re", "out"), ("C", "sel")), wire(70, ("L", "i"), ("mo", "x")), wire(71, ("c7", "out"), ("mo", "y")), wire(72, ("mo", "r"), ("PF", "=digits"))]
    return [tourne_des_proprietes([rd("re", "ecrire", 10, 10), ecrit] + sans_cesse, fils)], [], variables


def elements_des_reglages():
    """Sa vue : « jauge » en cadran et en barre, un titre, un cadre ; et de quoi régler ce que le diagramme écrit."""
    return [{"id": "cadran", "kind": "gauge", "var": "jauge", "x": 300, "y": 20, "min": 0, "max": 100, "unit": "V"},
            {"id": "barre", "kind": "bar", "var": "jauge", "x": 300, "y": 230, "w": 200, "max": 20},
            {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc", "size": 18},
            {"id": "cadre", "kind": "frame", "x": 10, "y": 300, "w": 200, "h": 60, "text": "Cadre"},
            {"id": "ecrire", "kind": "switch", "var": "ecrire", "x": 20, "y": 50},
            {"id": "maxi", "kind": "field", "var": "maxi", "x": 20, "y": 110},
            {"id": "texte", "kind": "text", "var": "texte", "x": 20, "y": 170},
            {"id": "chiffres", "kind": "field", "var": "chiffres", "x": 20, "y": 230},
            {"id": "place", "kind": "field", "var": "place", "x": 180, "y": 230, "w": 110}]


@a_l_ecran
def test_un_reglage_que_le_diagramme_ecrit(poste, ecran, tmp_path):
    """Le nœud « Propriétés » (format 47 des VI) dans une fenêtre de bureau : un réglage que le diagramme écrit à un
    élément pendant que le programme tourne y arrive comme dans la page d'un navigateur, et l'élément est refait sous ce
    réglage. Tant que le diagramme n'a rien écrit, chacun garde les réglages de sa fiche. Visée par sa variable, une
    propriété règle tous les éléments qui la montrent — le maximum du cadran et celui de la barre, leur libellé, leurs
    décimales ; par son nom, un seul — le texte d'un titre, la place et la largeur d'un cadre. Un réglage que le
    diagramme retire (un entier négatif, un texte vide) rend à l'élément son réglage d'office, pas celui de sa fiche :
    le cadran perd ses décimales et reprend pour libellé le nom de sa variable ; un texte vidé se montre vide, sans le
    mot qui tient la place d'un texte jamais écrit. Un élément refait pendant qu'on y saisit garde la saisie en cours :
    rien n'y est validé ni abandonné."""
    _, exe = programme_de(poste, tmp_path, "Reglages", diagramme_des_reglages(), elements_des_reglages(), w=640, h=400, stop="stop")
    p = joue(ecran, tmp_path / "reglages", exe, """
        voir:cadran=0 V
        etat:avant
        capture:avant
        clic:ecrire
        voir:titre=Tension
        voir:cadran=0.00 V
        voir:barre=0.00
        etat:ecrit
        capture:ecrit
        clic:maxi
        taper:80
        touche:Entrée
        clic:chiffres
        taper:-1
        touche:Entrée
        clic:place
        taper:40
        attendre:150
        etat:saisie
        touche:Entrée
        clic:texte
        touche:Suppr
        touche:Entrée
        voir:titre=
        voir:cadran=0 V
        etat:retire
        capture:retire
        fermer
    """)
    assert p.code == 0, p.erreurs
    assert p.reglages == ["écrire = true", "maxi = 80", "chiffres = -1", "place = 40", 'texte = ""', "stop = true"], p.reglages
    avant, ecrit, saisie, retire = (p.etat(nom) for nom in ("avant", "ecrit", "saisie", "retire"))
    # Le champ « place », que le diagramme refait sans cesse : ce qu'on y saisit y reste, et Entrée le règle.
    assert saisie["focus"] == "place" and saisie["said"]["place"] == "40" and list(saisie["written"]["place"]) == ["digits"], (saisie["said"], saisie["written"])
    for etat in (avant, ecrit, retire):
        etat["written"].pop("place", None)
    # Rien d'autre n'est écrit : les réglages de la fiche.
    assert avant["written"] == {} and avant["said"]["titre"] == "Banc" and avant["said"]["barre"] == "0", avant["said"]
    assert avant["scales"]["cadran"]["to"] == 100 and avant["scales"]["barre"]["to"] == 20 and avant["items"]["cadre"]["rect"] == [10, 300, 200, 60]
    # Écrits : la variable règle ses deux éléments, la barre perd le maximum de sa fiche ; le titre et le cadre, le leur.
    jauge = {"max": 50, "label": "Tension", "digits": 2}
    assert ecrit["written"] == {"cadran": jauge, "barre": jauge, "titre": {"text": "Tension"}, "cadre": {"x": 120, "w": 120}}, ecrit["written"]
    assert ecrit["scales"]["cadran"]["to"] == 50 and ecrit["scales"]["cadran"]["texts"][-1] == "50" and ecrit["scales"]["barre"]["to"] == 50, ecrit["scales"]
    assert ecrit["said"]["cadran"] == "0.00 V" and ecrit["said"]["barre"] == "0.00" and ecrit["said"]["titre"] == "Tension", ecrit["said"]
    assert ecrit["items"]["cadre"]["rect"] == [120, 300, 120, 60] and ecrit["items"]["titre"]["rect"][2] > avant["items"]["titre"]["rect"][2], ecrit["items"]
    # Retirés : le réglage d'office. Le maximum, lui, n'est que changé.
    absent = {"max": 80, "label": None, "digits": None}
    assert retire["written"] == {"cadran": absent, "barre": absent, "titre": {"text": None}, "cadre": {"x": 40, "w": 40}}, retire["written"]
    assert retire["scales"]["cadran"]["to"] == 80 and retire["scales"]["barre"]["to"] == 80, retire["scales"]
    assert retire["said"]["cadran"] == "0 V" and retire["said"]["barre"] == "0" and retire["said"]["titre"] == "", retire["said"]
    assert retire["items"]["cadre"]["rect"] == [40, 300, 40, 60] and retire["items"]["titre"]["rect"][2] == 0, retire["items"]
    # Le libellé du cadran, au-dessus de lui : « jauge », puis « Tension », puis « jauge » de nouveau.
    libelle = [[image.pixel(x, y) for y in range(20, 38) for x in range(300, 420)] for image in (p.image("avant"), p.image("ecrit"), p.image("retire"))]
    assert libelle[0] == libelle[2] != libelle[1] and len(set(libelle[1])) > 1
    assert re.search(r"^tours = \d+$", p.sortie, re.M) and "jauge = 0\n" in p.sortie, p.sortie


@a_l_ecran
def test_un_element_recu_sur_un_fil(poste, ecran, tmp_path):
    """Un nœud « Propriétés » ou « Méthode » dont l'élément arrive sur un fil (format 54 des VI) agit dans une fenêtre de bureau
    comme dans une page : la fenêtre reçoit les réglages et les ordres d'une cible fixe, et n'a rien à apprendre. Une boucle
    compose deux ID et donne à chaque glissière son maximum ; le nom d'une variable vise tous les éléments qui la montrent.
    Un même VI de rappel, appelé par les deux glissières, colore celle qu'on règle, que sa source lui nomme. Un ID tapé dans
    un champ donne le clavier à l'élément qui le porte."""
    recu = {"wired": True}
    prepare = cadres("F", "for", 40, 40, 460, 200, frames=[([node("n", "num.inc", 40, 40), node("id", "format", 120, 40, format="Voie%d"), const("c", "f64", 10, 40, 120), node("m", "num.mul", 160, 120),
                                                             prop("P", 300, 40, ["=max"], recu)],
                                                            [wire(1, ("F", "i"), ("n", "x")), wire(2, ("n", "out"), ("id", "v1")), wire(3, ("id", "out"), ("P", "id")), wire(4, ("n", "out"), ("m", "x")),
                                                             wire(5, ("c", "out"), ("m", "y")), wire(6, ("m", "out"), ("P", "=max"))])])
    main = ([const("deux", "i32", 2, 0, 40), prepare, const("k", "string", "deux", 540, 40), const("t", "string", "Tension", 540, 100), prop("L", 640, 40, ["=label"], recu), node("x", "ihm.run", 800, 40)],
            [wire(10, ("deux", "out"), ("F", "n")), wire(11, ("k", "out"), ("L", "id")), wire(12, ("t", "out"), ("L", "=label"))],
            [var("a", "Voie1", "f64", "in", 0), var("b", "deux", "f64", "in", 0), var("cible", "cible", "string", "in", "")])
    colorer = ([rd("s", "source", 40, 40), const("r", "string", "red", 40, 100), prop("P", 200, 40, ["=color"], recu), wr("w", "g3", 200, 140)],
               [wire(1, ("s", "out"), ("P", "id")), wire(2, ("r", "out"), ("P", "=color")), wire(3, ("s", "out"), ("w", "in"))], [var("source", "source", "string", "in", "")])
    aller = ([rd("v", "valeur", 40, 40), methode("M", 200, 40, "focus", recu)], [wire(1, ("v", "out"), ("M", "id"))], [var("valeur", "valeur", "string", "in", "")])
    elements = [{"id": "Voie1", "kind": "slider", "var": "a", "role": "control", "x": 20, "y": 20, "w": 180, "step": 5, "on": "Colorer"},
                {"id": "Voie2", "kind": "slider", "var": "b", "role": "control", "x": 20, "y": 90, "w": 180, "step": 5, "on": "Colorer"},
                {"id": "bouton", "kind": "knob", "var": "b", "role": "control", "x": 260, "y": 30, "w": 90, "max": 40},
                {"id": "cible", "kind": "text", "var": "cible", "role": "control", "x": 20, "y": 170, "w": 180, "on": "Aller"},
                {"id": "dernier", "kind": "text", "var": "g3", "x": 220, "y": 170, "w": 180}]
    d = vue(globales(projet(tmp_path, {"Main": main, "Colorer": colorer, "Aller": aller}, nom="Recus"), GLOBALES), dessin(elements, w=420, h=260, kind="desktop", end="close"), {})
    assert verifie(d) == (0, [], [])
    p = joue(ecran, tmp_path / "recus", construit(poste, d), """
        voir:Voie1=0
        attendre:150
        etat:pret
        clic:Voie2@0.5,0.5
        voir:dernier=deux
        etat:colore
        clic:cible
        taper:Voie1
        touche:Entrée
        attendre:200
        etat:clavier
        fermer
    """)
    assert p.code == 0, p.erreurs
    pret, colore, clavier = (p.etat(nom) for nom in ("pret", "colore", "clavier"))
    assert pret["written"] == {"Voie1": {"max": 10}, "Voie2": {"max": 20, "label": "Tension"}, "bouton": {"label": "Tension"}}, pret["written"]
    assert colore["written"] == {"Voie1": {"max": 10}, "Voie2": {"max": 20, "label": "Tension", "color": "red"}, "bouton": {"label": "Tension", "color": "red"}}, colore["written"]
    assert pret["focus"] != "Voie1" and clavier["focus"] == "Voie1", (pret["focus"], clavier["focus"])
    assert p.reglages == ["deux = 10", 'cible = "Voie1"'], p.reglages


# --- les propriétés : l'état et l'apparence que le diagramme écrit -------------------------------------------------------------

def diagramme_des_etats(dossier):
    """Le VI d'essai de l'état et de l'apparence écrits. À chaque tour, des nœuds « Propriétés » écrivent : « grisé », aux
    éléments de la variable « consigne », d'après « griser » ; « invisible », au voyant, d'après « cacher » ; la couleur
    (« encre ») et la taille (« corps ») des lettres du titre, et la même couleur au fond du cadre ; « grisé », au champ
    « place », dès que le fichier « saisie.json » existe dans le dossier et tant que « rendre » est faux ; « invisible », à
    la liste « choix », dès que « depliee.json » y existe. Ces deux fichiers sont des relevés du scénario : c'est lui qui
    dit au diagramme quand griser, sans un geste dans la fenêtre, qui prendrait le clavier au champ. « écho » recopie
    « place »."""
    dedans = [
        rd("rg", "griser", 20, 20), prop("PG", 200, 20, ["=dimmed"], {"var": "consigne"}),
        rd("rc", "cacher", 20, 90), prop("PC", 200, 90, ["=invisible"], {"element": "voyant"}),
        rd("re", "encre", 20, 160), rd("rz", "corps", 20, 220), prop("PT", 200, 160, ["=color", "=size"], {"element": "titre"}),
        prop("PF", 200, 250, ["=fill"], {"element": "cadre"}),
        const("f1", "string", os.path.join(str(dossier), "saisie.json"), 20, 320), node("x1", "file.exists", 160, 320), rd("rr", "rendre", 20, 380),
        node("n1", "bool.not", 160, 380), node("a1", "bool.and", 300, 340), prop("PP", 420, 340, ["=dimmed"], {"element": "place"}),
        const("f2", "string", os.path.join(str(dossier), "depliee.json"), 20, 440), node("x2", "file.exists", 160, 440),
        prop("PL", 420, 440, ["=invisible"], {"element": "choix"}),
        rd("rp", "place", 600, 20), wr("we", "echo", 700, 20), wr("wv", "vu", 700, 90),
    ]
    fils = [wire(1, ("rg", "out"), ("PG", "=dimmed")), wire(2, ("rc", "out"), ("PC", "=invisible")), wire(3, ("re", "out"), ("PT", "=color")),
            wire(4, ("rz", "out"), ("PT", "=size")), wire(5, ("re", "out"), ("PF", "=fill")), wire(6, ("f1", "out"), ("x1", "p")), wire(7, ("x1", "file"), ("a1", "x")),
            wire(8, ("rr", "out"), ("n1", "x")), wire(9, ("n1", "out"), ("a1", "y")), wire(10, ("a1", "out"), ("PP", "=dimmed")), wire(11, ("f2", "out"), ("x2", "p")),
            wire(12, ("x2", "file"), ("PL", "=invisible")), wire(13, ("rp", "out"), ("we", "in")), wire(14, ("rg", "out"), ("wv", "in"))]
    variables = [var("griser", "griser", "bool", "in", False), var("cacher", "cacher", "bool", "in", False), var("rendre", "rendre", "bool", "in", False),
                 var("consigne", "consigne", "f64", "in", 2), var("encre", "encre", "string", "in", ""), var("corps", "corps", "i32", "in", -1),
                 var("place", "place", "i32", "in", 40), var("choix", "choix", "Couleur", "in", "v2"), var("stop", "stop", "bool", "in", False),
                 var("echo", "écho", "i32", "out", 0), var("vu", "vu", "bool", "out", False), var("tours", "tours", "i32", "out", 0)]
    return [tourne_des_proprietes(dedans, fils)], [], variables


def elements_des_etats():
    """Sa vue : de quoi commander ce que le diagramme écrit, et ce qu'il règle."""
    return [{"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc"},
            {"id": "griser", "kind": "switch", "var": "griser", "x": 20, "y": 60},
            {"id": "cacher", "kind": "switch", "var": "cacher", "x": 180, "y": 60},
            {"id": "rendre", "kind": "switch", "var": "rendre", "x": 340, "y": 60},
            {"id": "curseur", "kind": "slider", "var": "consigne", "x": 20, "y": 130, "w": 200, "min": 0, "max": 10},
            {"id": "valeur", "kind": "field", "var": "consigne", "x": 240, "y": 130, "w": 110},
            {"id": "voyant", "kind": "led", "var": "vu", "x": 400, "y": 130},
            {"id": "temoin", "kind": "check", "var": "vu", "x": 500, "y": 60},
            {"id": "encre", "kind": "text", "var": "encre", "x": 20, "y": 200, "w": 150},
            {"id": "corps", "kind": "field", "var": "corps", "x": 190, "y": 200, "w": 110},
            {"id": "place", "kind": "field", "var": "place", "x": 20, "y": 270, "w": 110},
            {"id": "echo", "kind": "field", "var": "echo", "x": 20, "y": 340, "w": 110},
            {"id": "choix", "kind": "select", "var": "choix", "x": 160, "y": 270, "w": 140},
            {"id": "cadre", "kind": "frame", "x": 340, "y": 200, "w": 270, "h": 190, "text": "Cadre"}]


@a_l_ecran
def test_l_etat_et_l_apparence_que_le_diagramme_ecrit(poste, ecran, tmp_path):
    """Le nœud « Propriétés » écrit aussi l'état et l'apparence d'un élément, et la fenêtre de bureau les suit pendant que
    le programme tourne. Grisés par leur variable, une glissière et un champ pâlissent, ne se règlent plus, et la touche
    Tab ne s'y arrête plus ; le grisé levé, ils se règlent de nouveau. Caché par son nom, un voyant ne se dessine plus et
    garde sa place. La couleur et la taille des lettres d'un texte, le fond d'un cadre : écrits, puis retirés.

    Un élément que le diagramme grise ou cache pendant un geste le finit comme s'il perdait le clavier. Un champ où l'on
    écrivait perd le clavier, et sa saisie est prise — comme dans la page ; plus rien ne l'atteint ensuite, et le grisé
    levé ne lui rend pas le clavier. Une liste dépliée se replie, sans rien choisir."""
    dossier = tmp_path / "etats"
    d = vue(projet(str(tmp_path), {"Main": diagramme_des_etats(dossier)}, types=TYPES, nom="Etats"),
            {"format": 2, "window": {"title": "Etats", "w": 640, "h": 420, "kind": "desktop", "stop": "stop"}, "items": elements_des_etats()}, {})
    exe = construit(poste, d)
    p = joue(ecran, dossier, exe, """
        voir:valeur=2
        voir:echo=40
        etat:avant
        capture:avant
        clic:griser
        voir:temoin=vrai
        attendre:150
        etat:grise
        capture:grise
        clic:curseur@0.9,0.5
        clic:valeur
        taper:7
        attendre:150
        clic:griser
        voir:temoin=faux
        attendre:150
        clic:valeur
        taper:7
        touche:Entrée
        voir:valeur=7
        clic:cacher
        attendre:150
        etat:cache
        capture:cache
        clic:cacher
        attendre:150
        clic:encre
        taper:#c02020
        touche:Entrée
        clic:corps
        taper:30
        touche:Entrée
        attendre:150
        etat:colore
        capture:colore
        clic:encre
        touche:Suppr
        touche:Entrée
        clic:corps
        taper:-1
        touche:Entrée
        attendre:150
        etat:incolore
        capture:incolore
        clic:place
        taper:45
        etat:saisie
        voir:echo=45
        attendre:100
        etat:pris
        capture:pris
        taper:7
        touche:Entrée
        clic:place
        taper:8
        touche:Entrée
        attendre:150
        clic:rendre
        attendre:200
        etat:rendu
        clic:place
        taper:12
        touche:Entrée
        voir:echo=12
        clic:choix
        touche:Bas
        attendre:100
        etat:depliee
        attendre:250
        touche:Entrée
        attendre:150
        etat:repliee
        capture:repliee
        fermer
    """)
    assert p.code == 0, p.erreurs
    # Tout ce que la fenêtre a réglé, dans l'ordre. Rien pendant que la glissière et le champ de « consigne » étaient
    # grisés ; la saisie du champ « place », prise à l'instant où le diagramme l'a grisé, et rien de ce qu'on y a tapé
    # ensuite ; rien dans la liste.
    assert p.reglages == ["griser = true", "griser = false", "consigne = 7", "cacher = true", "cacher = false", 'encre = "#c02020"', "corps = 30", 'encre = ""',
                          "corps = -1", "place = 45", "rendre = true", "place = 12", "stop = true"], p.reglages
    avant, grise, cache, colore, incolore, saisie, pris, rendu, depliee, repliee = (
        p.etat(nom) for nom in ("avant", "grise", "cache", "colore", "incolore", "saisie", "pris", "rendu", "depliee", "repliee"))
    c = themes_de_l_editeur()[0]
    papier, rouge = c["paper"], (0xc0, 0x20, 0x20)
    plat, absent = {"dimmed": True, "invisible": False, "flat": True}, {"dimmed": False, "invisible": True, "flat": False}
    # Grisés par leur variable : les deux éléments qui la montrent, et eux seuls ; la touche Tab ne s'y arrête plus.
    assert avant["looks"] == {} and grise["looks"] == {"curseur": plat, "valeur": plat}, (avant["looks"], grise["looks"])
    assert avant["written"]["valeur"] == {"dimmed": False} and grise["written"]["curseur"] == grise["written"]["valeur"] == {"dimmed": True}, grise["written"]
    assert {"curseur", "valeur"} <= set(avant["stops"]) and not {"curseur", "valeur"} & set(grise["stops"]) and "place" in grise["stops"], grise["stops"]
    assert p.image("avant").pixel(240, 164) == c["t-f64"] and proche(p.image("grise").pixel(240, 164), grisee(c["t-f64"], papier))
    # Caché par son nom : le voyant ne dessine plus rien, et garde sa place.
    boite = [int(v) for v in avant["items"]["voyant"]["rect"]]
    assert cache["looks"] == {"voyant": absent} and cache["items"]["voyant"] == avant["items"]["voyant"], (cache["looks"], cache["items"]["voyant"])
    assert compte(p.image("avant"), boite, papier) < boite[2] * boite[3] == compte(p.image("cache"), boite, papier)
    # La couleur et la taille des lettres du titre, le fond du cadre : écrits, puis retirés.
    assert colore["written"]["titre"] == {"color": "#c02020", "size": 30} and colore["written"]["cadre"] == {"fill": "#c02020"}, colore["written"]
    assert incolore["written"]["titre"] == {"color": None, "size": None} and incolore["written"]["cadre"] == {"fill": None}, incolore["written"]
    assert avant["items"]["titre"]["rect"][3] == 19.6 and colore["items"]["titre"]["rect"][3] == 42 and incolore["items"]["titre"] == avant["items"]["titre"], colore["items"]
    titre = [int(v) for v in colore["items"]["titre"]["rect"]]
    assert [compte(p.image(nom), (20, 10, titre[2] + 1, 42), rouge) > 150 for nom in ("avant", "colore", "incolore")] == [False, True, False]
    assert [p.image(nom).pixel(475, 300) for nom in ("avant", "colore", "incolore")] == [papier, rouge, papier]
    # Grisé pendant qu'on y écrit : le champ avait le clavier et « 45 » en cours ; il perd le clavier, sa saisie est prise.
    assert saisie["focus"] == "place" and (saisie["said"]["place"], saisie["said"]["echo"]) == ("45", "40") and saisie["looks"] == {}, (saisie["focus"], saisie["said"])
    assert pris["focus"] == "" and pris["looks"] == {"place": plat} and (pris["said"]["place"], pris["said"]["echo"]) == ("45", "45"), (pris["focus"], pris["looks"], pris["said"])
    assert "place" in saisie["stops"] and "place" not in pris["stops"], pris["stops"]
    assert p.image("avant").pixel(20, 304) == c["t-i32"] and proche(p.image("pris").pixel(20, 304), grisee(c["t-i32"], papier))
    # Le grisé levé : rien de ce qu'on a tapé entre-temps n'y est, et le clavier ne lui est pas revenu de lui-même.
    assert rendu["looks"] == {} and rendu["focus"] == "rendre" and rendu["said"]["place"] == "45" and "place" in rendu["stops"], (rendu["looks"], rendu["focus"], rendu["said"])
    # Cachée pendant que sa liste est dépliée : la liste se replie, rien n'est choisi, et le clavier n'est plus à personne.
    rangs = lambda etat: sorted(z for z in etat["zones"] if z.startswith("choix/"))
    assert depliee["focus"] == "choix" and rangs(depliee) == ["choix/0", "choix/1", "choix/2"], (depliee["focus"], rangs(depliee))
    assert repliee["looks"] == {"choix": absent} and rangs(repliee) == [] and repliee["focus"] == "" and repliee["said"]["choix"] == "Vert", (repliee["looks"], rangs(repliee))
    assert compte(p.image("avant"), (160, 270, 140, 130), papier) < 140 * 130 == compte(p.image("repliee"), (160, 270, 140, 130), papier)   # ni elle, ni sa liste
    assert re.search(r"^tours = \d+$", p.sortie, re.M) and "écho = 12\n" in p.sortie, p.sortie


# --- les méthodes : ce que le diagramme fait faire à un élément, à la fenêtre ---------------------------------------------------

# Un bouton de la vue par ordre : la méthode, sa cible, la ligne à montrer.
ORDRES = {"clavier": ("focus", {"var": "nom"}), "ligne": ("scroll", {"element": "journal"}, 5), "bas": ("scroll", {"var": "valeurs"}), "rang": ("scroll", {"element": "tableau"}, 3),
          "fin": ("scroll", {"element": "journal"}), "efface": ("clear", {"var": "mesure"}), "remet": ("reset", {"var": "niveau"}), "tout": ("reset", FENETRE), "ferme": ("close", FENETRE)}


def programme_des_methodes(poste, racine, nom, **fenetre):
    """Le banc des méthodes (tests/test_methodes.py) dans une fenêtre de bureau : un bouton par ordre, et ce que les ordres
    visent — un champ, un journal de trente lignes, une liste et un tableur des mêmes quarante valeurs, deux graphes
    déroulants de la même variable, l'un compté en écritures, l'autre en secondes."""
    noeuds, fils, variables, _ = banc_des_methodes(ORDRES, variables=[var("valeurs", "valeurs", "i32[]", "out", list(range(40)))], autres={"repart": repart("mesure")})
    variables = [dict(v, default="\n".join(f"ligne {k}" for k in range(30))) if v["id"] == "journal" else v for v in variables]
    elements = [{"id": "b_" + ordre, "kind": "button", "var": ordre, "x": 20, "y": 14 + 44 * k, "w": 110, "text": ordre} for k, ordre in enumerate([*ORDRES, "repart"])]
    elements += [{"id": "champ", "kind": "text", "var": "nom", "x": 150, "y": 20}, {"id": "niveau", "kind": "field", "var": "niveau", "x": 150, "y": 90, "w": 120},
                 {"id": "journal", "kind": "text", "var": "journal", "x": 150, "y": 160, "w": 180, "lines": 4},
                 {"id": "liste", "kind": "list", "var": "valeurs", "x": 150, "y": 290, "w": 150, "h": 120},
                 {"id": "tableau", "kind": "table", "var": "valeurs", "x": 350, "y": 240, "w": 220, "h": 160},
                 {"id": "courbe", "kind": "chart", "var": "mesure", "x": 350, "y": 14, "w": 270, "h": 200},
                 {"id": "temps", "kind": "chart", "var": "mesure", "xMode": "time", "x": 640, "y": 14, "w": 270, "h": 200}]
    return programme_de(poste, racine, nom, (noeuds, fils, variables), elements, w=930, h=470, stop="stop", **fenetre)[1]


@a_l_ecran
def test_ce_que_le_diagramme_fait_faire(poste, ecran, tmp_path):
    """Le nœud « Méthode » (format 52 des VI) dans une fenêtre de bureau, comme dans la page d'un navigateur
    (tests/test_ui_methodes.py). « Donner le clavier » : le champ le prend, tout son texte choisi, et ce qu'on tape le
    remplace. « Montrer une ligne » : la ligne demandée d'un texte de plusieurs lignes vient en haut, ou la dernière en bas ;
    visée par sa variable, la dernière ligne d'une liste et d'un tableur, tous deux ; par son nom, une ligne du seul tableur.
    Elle se montre une fois : la liste remontée à la molette reste où elle est. « Effacer le graphe » : la courbe perd ses
    points, et ce que le diagramme écrit ensuite la recommence, au rang 0, à l'instant de l'effacement ; écrit, effacé et écrit
    d'un seul trait, le graphe ne garde que ce qui a suivi. « Remettre à la valeur initiale » : une commande, puis toutes ; ce
    n'est pas un geste, aucun événement n'en part. « Fermer la fenêtre » : comme la croix, même quand la vue la dit inactive
    — la commande d'arrêt passe à vrai, le diagramme finit de lui-même, écrit ses sorties, et le programme rend son code."""
    exe = programme_des_methodes(poste, tmp_path, "Methodes", closable=False)
    p = joue(ecran, tmp_path / "methodes", exe, """
        voir:niveau=7
        etat:avant
        clic:b_clavier
        voir:#clavier=champ
        taper:été
        touche:Entrée
        voir:champ=été
        clic:niveau
        taper:3
        touche:Entrée
        voir:courbe~, 2 points
        touche:Ctrl+A
        taper:4
        touche:Entrée
        voir:courbe~, 3 points
        clic:b_ligne
        attendre:200
        etat:ligne
        clic:b_bas
        attendre:200
        etat:bas
        survol:liste
        molette:-3
        attendre:200
        etat:remonte
        clic:b_rang
        attendre:200
        etat:rang
        clic:b_fin
        attendre:200
        etat:fin
        clic:b_efface
        voir:courbe~, 0 point
        etat:efface
        clic:niveau
        taper:9
        touche:Entrée
        voir:courbe~, 1 point
        clic:b_remet
        voir:niveau=7
        attendre:200
        etat:remet
        clic:b_tout
        voir:champ=banc
        etat:tout
        clic:b_repart
        attendre:200
        voir:courbe~, 1 point
        etat:repart
        clic:b_ferme
    """)
    assert p.code == 0, p.erreurs
    avant, ligne, bas, remonte, rang, fin, efface, remet, tout_, reparti = (p.etat(nom) for nom in ("avant", "ligne", "bas", "remonte", "rang", "fin", "efface", "remet", "tout", "repart"))
    arme = lambda ordre: f"{ordre} = true (armé)"
    assert p.reglages == [arme("clavier"), 'nom = "été"', "niveau = 3", "niveau = 4", arme("ligne"), arme("bas"), arme("rang"), arme("fin"), arme("efface"), "niveau = 9", arme("remet"),
                          arme("tout"), arme("repart"), arme("ferme"), "stop = true"], p.reglages
    # Rien n'a défilé, puis le journal seul, de cinq lignes ; puis la liste et le tableur, jusqu'en bas ; puis le tableur seul.
    assert avant["scrolled"] == {"journal": 0, "liste": 0} and avant["tables"]["tableau"]["scroll"] == [0, 0], (avant["scrolled"], avant["tables"])
    assert ligne["scrolled"]["journal"] > 0 and ligne["scrolled"]["journal"] % 5 == 0 and ligne["scrolled"]["liste"] == 0 and ligne["tables"]["tableau"]["scroll"] == [0, 0], ligne["scrolled"]
    assert bas["scrolled"]["journal"] == ligne["scrolled"]["journal"] and bas["scrolled"]["liste"] > 0 and bas["tables"]["tableau"]["rows"][1] == 39, (bas["scrolled"], bas["tables"])
    assert 0 < remonte["scrolled"]["liste"] < bas["scrolled"]["liste"], (bas["scrolled"], remonte["scrolled"])
    assert rang["scrolled"] == remonte["scrolled"] and rang["tables"]["tableau"]["scroll"] == [0, 3 * 24], (rang["scrolled"], rang["tables"])
    assert fin["scrolled"]["journal"] >= (30 - 4) * ligne["scrolled"]["journal"] / 5 and fin["tables"] == rang["tables"], (ligne["scrolled"], fin["scrolled"])
    # Effacé : plus un point, et la dernière valeur écrite n'est pas perdue pour autant.
    assert graphe_dit(efface["said"]["courbe"]).points == 0 and efface["said"]["niveau"] == "4", efface["said"]
    # Remis : la commande seule ; la valeur que le diagramme écrit à chaque changement de « niveau » n'a pas bougé.
    assert (remet["said"]["niveau"], remet["said"]["champ"]) == ("7", "été") and graphe_dit(remet["said"]["courbe"]).points == 1, remet["said"]
    assert (tout_["said"]["niveau"], tout_["said"]["champ"]) == ("7", "banc") and graphe_dit(tout_["said"]["courbe"]).points == 1, tout_["said"]
    # Un graphe d'un seul point le montre au milieu : au rang 0 ; en secondes, à ce qui le sépare de l'effacement.
    assert [graphe_dit(e["said"]["courbe"]).vue for e in (remet, reparti)] == [[-0.5, 0.5, 8, 10], [-0.5, 0.5, 6, 8]], (remet["said"], reparti["said"])
    instant = lambda etat: sum(graphe_dit(etat["said"]["temps"]).vue[:2]) / 2
    assert 0 <= instant(reparti) < instant(remet), (remet["said"], reparti["said"])
    assert "mesure = 7\n" in p.sortie and p.duree < 20, (p.sortie, p.duree)


@pytest.fixture(scope="module")
def banc_de_la_page(poste, tmp_path_factory):
    """Le banc de la page (tests/test_ui_methodes.py) dans une fenêtre de bureau, compilé une fois : ses éléments, un bouton par
    ordre, « rang » — la ligne à montrer — et une barre de menus."""
    ordres = [*ORDRES_A_L_ECRAN, "demande", "tard", "leve", "barre"]
    elements = [*ELEMENTS_A_L_ECRAN,
                *[{"id": "b_" + ordre, "kind": "button", "var": ordre, "x": 650, "y": 10 + 44 * k, "w": 110, "text": ordre} for k, ordre in enumerate(ordres)],
                {"id": "rang", "kind": "field", "var": "rang", "x": 650, "y": 14 + 44 * len(ordres), "w": 110, "hideLabel": True},
                {"id": "menus", "kind": "menu", "x": 0, "y": 540, "w": 770, "h": 30, "menus": [{"id": menu, "title": menu, "items": [{"id": article, "title": article}]}
                                                                                              for menu, article in (("fichier", "ouvrir"), ("aide", "sommaire"))]}]
    modele = {"format": 8, "window": {"title": "Banc", "w": 770, "h": 570, "kind": "desktop", "stop": "stop"}, "items": elements}
    barre = [const("mb", "i32", 1500, 40, 40), node("ab", "time.wait", 140, 40), methode("Mb", 260, 40, "focus", {"element": "menus"})], [wire(180, ("mb", "out"), ("ab", "ms"))]
    d = vue(projet(str(tmp_path_factory.mktemp("banc")), {"Main": banc_a_l_ecran("element", {"barre": barre})}, nom="Banc"), modele, {})
    return types.SimpleNamespace(exe=construit(poste, d), vue=vue_json(d))


@a_l_ecran
def test_a_qui_le_diagramme_donne_le_clavier(banc_de_la_page, ecran, tmp_path):
    """« Donner le clavier », sur le banc de la page (tests/test_ui_methodes.py), et comme elle : d'un panneau, d'onglets, au
    premier de ce qu'ils contiennent qui le prend ; un élément d'un onglet qu'on ne montre pas, un élément grisé ne le prennent
    pas, et il reste où il est, l'onglet montré ensuite ; celui dont le diagramme lève le grisé d'un même trait le prend. Donné
    avant une question, il attend la réponse. Donné pendant qu'un menu est déroulé, il quitte la barre, et le menu se referme ;
    donné à la barre, il va à son premier titre, et le menu se referme aussi."""
    p = joue(ecran, tmp_path / "clavier", banc_de_la_page.exe, """
        voir:nom=banc
        clic:b_clavier
        voir:#clavier=nom
        clic:b_panneau
        voir:#clavier=consigne
        clic:b_onglets
        voir:#clavier=feuillets/un
        clic:b_bloque
        attendre:300
        etat:bloque
        clic:b_cache
        attendre:300
        etat:cache
        clic:feuillets/deux
        attendre:300
        etat:montre
        clic:b_cache
        voir:#clavier=loin
        clic:b_leve
        voir:#clavier=bloquee
        clic:b_demande
        voir:#boite~Continuer ?
        attendre:300
        etat:question
        touche:Entrée
        voir:#clavier=nom
        etat:reponse
        taper:vent
        touche:Entrée
        voir:nom=vent
        clic:b_tard
        clic:menus/fichier
        attendre:100
        etat:deroule
        voir:#clavier=nom
        etat:referme
        clic:b_barre
        clic:menus/aide
        attendre:100
        etat:aide
        voir:#clavier=menus/fichier
        etat:barre
        fermer
    """)
    assert p.code == 0, p.erreurs
    e = {nom: p.etat(nom) for nom in ("cache", "bloque", "montre", "question", "reponse", "deroule", "referme", "aide", "barre")}
    assert [e[nom]["focus"] for nom in ("bloque", "cache", "montre")] == ["b_bloque", "b_cache", "feuillets/deux"], [e[nom]["focus"] for nom in ("bloque", "cache", "montre")]
    assert e["question"]["focus"] != "nom" and (e["question"]["dialog"] is None, e["reponse"]["dialog"]) == (False, None), (e["question"]["focus"], e["question"]["dialog"], e["reponse"]["dialog"])
    assert (e["deroule"]["menu"]["title"], e["referme"]["menu"]) == ("menus/fichier", None), (e["deroule"]["menu"], e["referme"]["menu"])
    assert (e["aide"]["menu"]["title"], e["barre"]["menu"]) == ("menus/aide", None), (e["aide"]["menu"], e["barre"]["menu"])
    assert 'nom = "vent"' in p.reglages, p.reglages                          # tout son texte était choisi : la frappe l'a remplacé


@a_l_ecran
def test_montrer_une_ligne_hors_de_vue(banc_de_la_page, ecran, tmp_path):
    """Un texte affiché, un texte saisi, une liste, un tableur dans un onglet qu'on n'a pas encore ouvert, ou qu'on a quitté :
    ils montrent la ligne demandée dès qu'on y vient, à la même place que si on les avait sous les yeux ; de deux demandes, la
    dernière. Ils ne la montrent qu'une fois : remontés à la molette, ils restent en haut, l'onglet quitté puis repris."""
    ailleurs = {"journal": (10, 5), "notes": (200, 5), "liste": (10, 150), "tableau": (200, 150)}
    autres = {**{nom: {"in": "feuillets", "page": "deux", "x": x, "y": y, "w": 170} for nom, (x, y) in ailleurs.items()},
              "feuillets": {"x": 240, "y": 10, "w": 390, "h": 340}, "onde": {"y": 370}}
    modele = dict(banc_de_la_page.vue, items=[{**e, **autres.get(e["id"], {})} for e in banc_de_la_page.vue["items"]])
    demande = lambda rang: f"clic:rang\ntouche:Ctrl+A\ntaper:{rang}\ntouche:Entrée\nvoir:rang={rang}\nattendre:200\n"
    molette = "".join(f"survol:#fenetre@{(240 + x + 85) / 770:.3f},{(10 + 34 + y + 65) / 570:.3f}\nmolette:-40\n" for x, y in ailleurs.values())
    p = joue(ecran, tmp_path / "ailleurs", banc_de_la_page.exe, "voir:nom=banc\n" + demande(12) + demande(3) + "clic:feuillets/deux\nattendre:200\netat:montre\n"
             + molette + "attendre:200\netat:remonte\nclic:feuillets/un\nattendre:200\nclic:feuillets/deux\nattendre:200\netat:revenu\n"
             + demande(20) + "etat:vingt\n" + demande(3) + "etat:trois\nclic:feuillets/un\nattendre:200\n" + demande(20) + "clic:feuillets/deux\nattendre:200\netat:quitte\nfermer", vue=modele)
    assert p.code == 0, p.erreurs

    def places(nom):
        e = p.etat(nom)
        return {**{qui: e["scrolled"][qui] for qui in ("journal", "notes", "liste")}, "tableau": e["tables"]["tableau"]["scroll"][1]}
    vingt, trois = places("vingt"), places("trois")
    assert all(vingt[nom] > trois[nom] > 0 for nom in ailleurs), (vingt, trois)
    assert (places("montre"), places("quitte")) == (trois, vingt), (places("montre"), places("quitte"), trois, vingt)
    assert places("remonte") == places("revenu") == dict.fromkeys(ailleurs, 0), (places("remonte"), places("revenu"))


def guette(*fichiers):
    """Un VI qui, à chaque tour, supprime des fichiers du dossier où il s'exécute, et qui donne à la fenêtre, pour chacun qu'il
    y trouve, l'ordre du même nom : (fichier, méthode). Un fichier déposé, un ordre. L'essai dit ainsi au diagramme quand le
    donner, sans un geste dans la fenêtre."""
    noeuds, fils = [], []
    for k, (fichier, quoi) in enumerate(fichiers):
        y = 40 + 140 * k
        noeuds += [const(f"f{k}", "string", fichier, 20, y), node(f"d{k}", "file.delete", 160, y),
                   cadres(f"C{k}", "case", 320, y, 220, 110, frames=[([methode(f"M{k}", 40, 40, quoi, FENETRE)], []), ([], [])])]
        fils += [wire(10 + k, (f"f{k}", "out"), (f"d{k}", "p")), wire(20 + k, (f"d{k}", "out"), (f"C{k}", "sel"))]
    return [tourne_des_proprietes(noeuds, fils)], [], [var("stop", "arrêter", "bool", "in", False), var("tours", "tours", "i32", "out", 0),
                                                      var("niveau", "niveau", "i32", "in", 7)]


@a_l_ecran
def test_ce_que_le_diagramme_fait_faire_a_la_fenetre(poste, ecran, tmp_path):
    """« Mettre au premier plan » : la fenêtre du programme passe devant celle qui la couvrait, et se rouvre si elle était
    réduite. Un ordre suffit chaque fois. L'ordre n'est donné qu'une fois la fenêtre couverte, ou réduite."""
    exe = programme_de(poste, tmp_path, "Devant", guette(("devant", "front"), ("fermer", "close")),
                       [{"id": "niveau", "kind": "field", "var": "niveau", "x": 20, "y": 20, "w": 120}], stop="stop")[1]
    dessous = Lance(ecran, tmp_path / "dessous", exe, "voir:niveau=7\netat:pret")
    dessous.etat("pret")
    ici = dessous.fenetre("Devant")
    dessus = Lance(ecran, tmp_path / "dessus", exe, "voir:niveau=7\netat:pret")
    try:
        dessus.etat("pret")
        dessous.devant(lambda f: f != ici, "la seconde fenêtre devrait être devant")
        (tmp_path / "dessous" / "devant").touch()
        dessous.devant(lambda f: f == ici, "couverte, elle devait passer devant")
        dessous.x("windowminimize", ici)
        dessous.devant(lambda f: f != ici, "la fenêtre devrait être réduite")
        assert ici not in dessous.visibles("Devant")
        (tmp_path / "dessous" / "devant").touch()
        dessous.devant(lambda f: f == ici, "réduite, elle devait se rouvrir")
        assert ici in dessous.visibles("Devant")
        (tmp_path / "dessous" / "fermer").touch()
        assert dessous.finit().code == 0
    finally:
        dessous.tue()
        dessus.tue()


@a_l_ecran
def test_un_champ_montre_ce_que_le_programme_y_met(poste, ecran, tmp_path):
    """Un champ montre la valeur que le programme lui donne, même s'il a le clavier, comme dans la page d'un navigateur
    (tests/test_ui_methodes.py) : elle n'attend que la fin de ce qu'on y tape. Tout son texte était choisi : le nouveau l'est
    aussi, la frappe le remplace ; sinon le curseur va à sa fin. Ce qu'on tape reste, et vaut une fois validé ; de même d'un pas
    au clavier, il suit alors de nouveau le programme, sans que le clavier l'ait quitté. Une frappe reprise, puis le champ
    quitté : rien n'est réglé, et la valeur venue entre-temps se montre. Un champ pris à chaque frappe garde ce qu'on y tape
    comme on le tape, « 1. » compris. Chaque remise à la valeur initiale vient une seconde après son bouton : le temps de rendre
    le clavier au champ."""
    ordres = {"niveau_remis": ("reset", {"var": "niveau"}), "nom_remis": ("reset", {"var": "nom"}), "rien": ("scroll", {"var": "journal"})}
    noeuds, fils, variables, _ = banc_des_methodes(ordres, variables=[var("pas", "pas", "f64", "in", 0)], attentes={"niveau_remis": 1000, "nom_remis": 1000})
    elements = [{"id": "b_" + ordre, "kind": "button", "var": ordre, "x": 20, "y": 14 + 44 * k, "w": 140, "text": ordre} for k, ordre in enumerate(ordres)]
    elements += [{"id": "niveau", "kind": "field", "var": "niveau", "x": 200, "y": 20, "w": 120}, {"id": "nom", "kind": "text", "var": "nom", "x": 200, "y": 90},
                 {"id": "journal", "kind": "text", "var": "journal", "x": 380, "y": 20, "w": 120, "lines": 3},
                 {"id": "pas", "kind": "field", "var": "pas", "when": "input", "x": 200, "y": 160, "w": 120}]
    exe = programme_de(poste, tmp_path, "Suivre", (noeuds, fils, variables), elements, w=520, h=230, stop="stop")[1]
    p = joue(ecran, tmp_path / "suivre", exe, """
        voir:niveau=7
        clic:niveau
        taper:30
        touche:Entrée
        clic:b_niveau_remis
        clic:niveau
        voir:#clavier=niveau
        etat:choisi
        voir:niveau=7
        etat:suivi
        taper:5
        voir:niveau=5
        touche:Entrée
        clic:b_niveau_remis
        clic:niveau
        touche:Fin
        voir:niveau=7
        taper:1
        touche:Entrée
        clic:b_niveau_remis
        clic:niveau
        taper:12
        attendre:1300
        etat:tape
        touche:Entrée
        touche:Entrée
        clic:b_niveau_remis
        clic:niveau
        taper:30
        touche:Entrée
        voir:niveau=7
        clic:b_niveau_remis
        clic:niveau
        touche:Haut
        voir:niveau=8
        voir:niveau=7
        clic:pas
        taper:1.
        attendre:200
        etat:point
        taper:5
        touche:Entrée
        clic:nom
        taper:vent
        touche:Entrée
        voir:nom=vent
        clic:b_nom_remis
        clic:nom
        touche:Fin
        taper:x
        touche:Retour
        attendre:1300
        etat:reprise
        clic:b_rien
        voir:nom=banc
        clic:nom
        touche:Fin
        taper:s
        touche:Échap
        voir:nom=banc
        fermer
    """)
    assert p.code == 0, p.erreurs
    choisi, suivi, tape, reprise, point = (p.etat(nom) for nom in ("choisi", "suivi", "tape", "reprise", "point"))
    assert (choisi["said"]["niveau"], suivi["said"]["niveau"]) == ("30", "7") and choisi["focus"] == suivi["focus"] == "niveau", (choisi["said"], suivi["said"])
    assert (tape["said"]["niveau"], tape["focus"]) == ("12", "niveau") and (reprise["said"]["nom"], reprise["focus"]) == ("vent", "nom"), (tape["said"], reprise["said"])
    assert (point["said"]["pas"], point["focus"]) == ("1.", "pas"), point["said"]
    arme = lambda ordre: f"{ordre} = true (armé)"
    remis = arme("niveau_remis")
    assert p.reglages == ["niveau = 30", remis, "niveau = 5", remis, "niveau = 71", remis, "niveau = 12", remis, "niveau = 30", remis, "niveau = 8", "pas = 1", "pas = 1.5",
                          'nom = "vent"', arme("nom_remis"), arme("rien"), "stop = true"], p.reglages


# --- la fenêtre : sa taille, ses options, son thème, de vrais événements ---------------------------------------------------------

@a_l_ecran
def test_la_taille_de_la_fenetre(tout, ecran, tmp_path):
    """« fit » : « scale » — la vue prend l'échelle de la fenêtre, ses proportions gardées, et s'y centre : ce qu'on y
    clique se règle à la nouvelle échelle. « fixed » — elle garde sa taille : au centre d'une fenêtre plus grande ; une
    fenêtre plus petite en montre une partie, et défile, à la molette ; ce qui est hors de la fenêtre ne se clique pas,
    et la vue suit le clavier jusqu'à l'élément qu'il atteint."""
    p = joue(ecran, tmp_path / "echelle", tout.exe, """
        voir:v_entier=7
        etat:depart
        taille:1350x900
        voir:#taille=1350x900
        attendre:200
        etat:grande
        clic:marche
        voir:v_marche=en marche
        taille:600x600
        voir:#taille=600x600
        attendre:200
        etat:carree
        clic:entier/plus
        voir:v_entier=12
        fermer
    """)
    assert p.code == 0 and p.reglages == ["marche = true", "entier = 12", "arrêter = true"], p.erreurs
    depart, grande, carree = p.etat("depart"), p.etat("grande"), p.etat("carree")
    assert (depart["scale"], depart["origin"], depart["zones"]["arreter"]) == (1, [0, 0], [760, 556, 880, 591])
    # À une fois et demie : le bouton « Arrêter » du modèle (760, 556, 120 × 35) est là où on le clique, au pixel près.
    assert (grande["scale"], grande["origin"]) == (1.5, [0, 0]) and grande["zones"]["arreter"] == pytest.approx([1140, 834, 1320, 886.5], abs=1)
    assert grande["items"]["arreter"]["rect"] == [760, 556, 120, 35]
    # 600 × 600 pour une vue de 900 × 600 : aux deux tiers, cent pixels libres au-dessus et autant au-dessous.
    assert (carree["scale"], carree["origin"]) == (0.67, [0, 100]) and carree["zones"]["arreter"] == pytest.approx([760 / 1.5, 100 + 556 / 1.5, 880 / 1.5, 100 + 591 / 1.5], abs=1)

    p = joue(ecran, tmp_path / "taille", tout.exe, """
        voir:v_entier=7
        taille:1100x700
        voir:#taille=1100x700
        attendre:200
        etat:grande
        clic:marche
        voir:v_marche=en marche
        taille:500x400
        voir:#taille=500x400
        attendre:200
        etat:petite
        clic:arreter
        attendre:300
        voir:#fin=0
        survol:#fenetre@0.5,0.5
        molette:30
        attendre:200
        etat:descendue
        touche:Maj+Tab
        voir:#clavier=pct
        attendre:200
        etat:suivie
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        voir:#clavier=arreter
        attendre:200
        etat:atteint
        touche:Espace
        voir:#fin=1
        fermer
    """, vue=dict(tout.vue, fit="fixed"))
    assert p.code == 0 and p.reglages == ["marche = true", "arrêter = true (armé)"], p.erreurs
    grande, petite, descendue, suivie, atteint = (p.etat(nom) for nom in ("grande", "petite", "descendue", "suivie", "atteint"))
    assert (grande["scale"], grande["origin"], grande["zones"]["arreter"]) == (1, [100, 50], [860, 606, 980, 641])
    assert (petite["scale"], petite["origin"]) == (1, [0, 0]) and petite["zones"]["arreter"][0] > 500      # hors de la fenêtre : le clic n'y arrive pas
    # La molette descend jusqu'au bas de la vue : 600 pixels dans une fenêtre de 400, moins sa barre de défilement.
    assert descendue["origin"][0] == 0 and -215 < descendue["origin"][1] <= -200
    # Maj+Tab mène au dernier arrêt, la glissière « taux », à droite : la vue défile jusqu'à elle ; puis jusqu'au bouton.
    x0, y0, x1, y1 = suivie["zones"]["pct"]
    assert suivie["origin"][0] < 0 and 0 <= x0 < x1 <= 500 and 0 <= y0 < y1 <= 400
    x0, y0, x1, y1 = atteint["zones"]["arreter"]
    assert 0 <= x0 < x1 <= 500 and 0 <= y0 < y1 <= 400


@a_l_ecran
def test_les_options_de_la_fenetre(tout, ecran, tmp_path):
    """Ce que la vue demande à sa fenêtre, et que le système lui accorde : son titre ; une taille fixe (« resizable » :
    false), que le gestionnaire de fenêtres refuse alors de changer ; le premier plan (« top ») ; le départ agrandie ou
    en plein écran (« start »), où la vue prend l'échelle de l'écran — même à taille fixe. La croix inactive est essayée
    avec la fermeture ; « movable » : false ne vaut que sous Windows (tests/test_windows.py)."""
    court = "voir:v_entier=7\nattendre:300\netat:a\nfermer"

    def fenetre(nom, **reglages):
        etat = joue(ecran, tmp_path / nom, tout.exe, court, vue=dict(tout.vue, **reglages)).etat("a")
        return etat["window"], etat

    w, etat = fenetre("office")
    assert (w["w"], w["h"], w["pixels"], w["resizable"], w["top"], w["fullscreen"], w["maximized"]) == (900, 600, [900, 600], True, False, False, False) and etat["title"] == "Tout"
    w, _ = fenetre("fixe", resizable=False, top=True)
    assert (w["w"], w["h"], w["resizable"], w["top"]) == (900, 600, False, True)
    # Agrandie : toute la largeur de l'écran de 1280 × 800, sa hauteur moins la barre de titre ; la vue à l'échelle.
    w, etat = fenetre("agrandie", start="maximized")
    assert w["maximized"] is True and w["w"] == 1280 and 700 < w["h"] < 800 and etat["scale"] == round(w["h"] / 600, 2) and etat["origin"][0] == (1280 - round(900 * w["h"] / 600)) // 2
    # Agrandie et de taille fixe : sous Windows, elle reste agrandie (tests/test_windows.py). Le gestionnaire de fenêtres
    # de cet écran ne garde pas agrandie une fenêtre qui ne change pas de taille : il lui rend la sienne.
    w, etat = fenetre("agrandie_fixe", start="maximized", resizable=False)
    assert w["resizable"] is False and (w["maximized"] is True or (w["w"], w["h"]) == (900, 600)), w
    w, etat = fenetre("plein", start="fullscreen")
    assert (w["fullscreen"], w["w"], w["h"], etat["scale"], etat["origin"]) == (True, 1280, 800, 1.33, [40, 0])
    w, etat = fenetre("plein_fixe", start="fullscreen", resizable=False, top=True)
    assert (w["fullscreen"], w["w"], w["h"], w["resizable"], etat["scale"]) == (True, 1280, 800, False, 1.33)
    # Un titre vide : le nom du programme.
    assert joue(ecran, tmp_path / "titre", tout.exe, court, vue=dict(tout.vue, title="")).etat("a")["title"] == "Tout"


@avec_xdotool
def test_de_vrais_evenements(tout, ecran, tmp_path):
    """Les autres essais jouent leurs gestes par l'entrée de Dear ImGui. Ici, la souris et le clavier sont ceux du
    système (xdotool) : un clic, une frappe, Entrée, Tab arrivent à la fenêtre par SDL ; le gestionnaire de fenêtres
    change sa taille, et la vue suit ; Alt+F4, qui demande de la fermer, met la commande d'arrêt à vrai. Une fenêtre de
    taille fixe garde sa taille quoi qu'on lui demande."""
    lance = Lance(ecran, tmp_path / "vrai", tout.exe, """
        voir:v_entier=7
        attendre:300
        etat:pret
        voir:v_marche=en marche
        etat:clique
        voir:v_octet=0b0010_1010
        etat:tape
        voir:#clavier=simple
        etat:tab
        voir:#taille=700x500
        attendre:200
        etat:taille
        attendre:30000
    """)
    try:
        pret = lance.etat("pret")
        fenetre = lance.fenetre("Tout")
        lance.clic(fenetre, pret, "marche")
        lance.etat("clique")
        lance.clic(fenetre, pret, "octet")
        lance.x("type", "--delay", "30", "0x2A")
        lance.x("key", "Return")
        lance.etat("tape")
        lance.x("key", "Tab")
        lance.x("key", "Tab")
        tab = lance.etat("tab")
        lance.x("windowsize", fenetre, "700", "500")
        taille = lance.etat("taille")
        lance.x("key", "alt+F4")
        p = lance.finit(30)
    finally:
        lance.tue()
    assert p.code == 0 and p.reglages == ["marche = true", "octet = 42", "arrêter = true"] and "écho octet = 42\n" in p.sortie, p.erreurs
    assert (tab["focus"], tab["focusVisible"]) == ("simple", True)
    assert (taille["window"]["w"], taille["window"]["h"], taille["scale"], taille["origin"]) == (700, 500, 0.78, [0, 16])

    lance = Lance(ecran, tmp_path / "fixe", tout.exe, "voir:v_entier=7\nattendre:300\netat:pret\nattendre:1500\netat:apres\nattendre:30000", vue=dict(tout.vue, resizable=False))
    try:
        lance.etat("pret")
        fenetre = lance.fenetre("Tout")
        lance.x("windowsize", fenetre, "700", "500")
        apres = lance.etat("apres")
        lance.x("windowactivate", fenetre)
        lance.x("key", "alt+F4")
        p = lance.finit(30)
    finally:
        lance.tue()
    assert p.code == 0 and p.reglages == ["arrêter = true"] and (apres["window"]["w"], apres["window"]["h"]) == (900, 600), apres["window"]


def sans_attente():
    """Un diagramme qui écrit « tours » à chaque tour de sa boucle, sans rien attendre, jusqu'à ce qu'on l'arrête."""
    interieur = [rd("ra", "arreter", 40, 40), node("inc", "num.inc", 40, 120), wr("wt", "tours", 220, 120)]
    fils = [wire(1, ("ra", "out"), ("L", "stop")), wire(2, ("L", "i"), ("inc", "x")), wire(3, ("inc", "out"), ("wt", "in"))]
    boucle_ = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 420, "h": 220, "tunnels": [], "frames": [{"nodes": interieur, "wires": fils}]}
    return [boucle_], [], [var("arreter", "arrêter", "bool", "in", False), var("tours", "tours", "i32", "out", 0)]


@a_l_ecran
def test_la_fenetre_redessinee_pendant_que_le_diagramme_ecrit(poste, ecran, tmp_path):
    """Tant qu'on tire une fenêtre par sa barre de titre ou par son bord, Windows garde la main : SDL la fait redessiner
    hors de sa boucle, depuis ceux qui regardent ses événements, sous son verrou — « exposer » le joue. Un diagramme qui
    écrit une valeur à ce moment-là réveille la fenêtre en tenant le verrou de cette valeur : s'il attend pour cela le
    verrou de SDL, pendant que le dessin attend celui de la valeur, les deux fils s'attendent et le programme se fige. Vu
    sous Wine, une fois sur dix, la fenêtre tirée à la vraie souris (tests/test_windows.py). Ici le diagramme écrit sans
    rien attendre, et la fenêtre est redessinée quarante fois de cette façon : elle suit la valeur, et s'arrête par son
    bouton."""
    _, exe = programme_de(poste, tmp_path, "Presse", sans_attente(), [
        {"id": "tours", "kind": "field", "var": "tours", "x": 20, "y": 20, "w": 160},
        {"id": "arreter", "kind": "button", "var": "arreter", "x": 20, "y": 100, "w": 120, "text": "Arrêter"}])
    p = joue(ecran, tmp_path / "joue", exe, "attendre:300\netat:avant\n" + "exposer\n" * 40 + "etat:apres\nclic:arreter\nvoir:#fin=1\nfermer", delai=30)
    avant, apres = p.etat("avant"), p.etat("apres")
    assert p.code == 0 and p.reglages == ["arrêter = true (armé)"], p.erreurs
    assert apres["frames"] >= avant["frames"] + 40 and int(apres["said"]["tours"]) > int(avant["said"]["tours"]) > 0, (avant["frames"], apres["frames"], avant["said"], apres["said"])


@a_l_ecran
def test_le_theme_et_l_echelle_de_l_ecran(tout, ecran, tmp_path):
    """Une vue claire d'office, sombre si elle le demande (« theme » : « dark »), ou comme le système (« system » : clair
    ici, où il ne dit rien) : le fond et l'encre sont ceux de la palette de l'éditeur. Sur un écran à grande densité
    (ici FILAIRE_BUREAU_ECHELLE), la fenêtre s'ouvre plus grande d'autant, dans ce que l'écran lui laisse, la vue à la
    même échelle, et ce qu'on y clique se règle."""
    clair, sombre = ({nom: couleur_css(valeur)[:3] for nom, valeur in palette.items() if re.fullmatch(r"#[0-9a-f]{3,6}", valeur.strip(), re.I)} for palette in palettes_de_l_editeur())
    court = "voir:v_entier=7\nattendre:200\netat:a\ncapture:a\nfermer"

    def image(nom, env=None, **reglages):
        p = joue(ecran, tmp_path / nom, tout.exe, court, vue=dict(tout.vue, **reglages), env=env)
        return p.image("a"), p.etat("a")

    for nom, palette, env, reglages in (("clair", clair, None, {}), ("sombre", sombre, None, {"theme": "dark"}), ("systeme", clair, None, {"theme": "system"}),
                                        ("dit_clair", clair, {"FILAIRE_BUREAU_THEME": "light"}, {"theme": "dark"}), ("dit_sombre", sombre, {"FILAIRE_BUREAU_THEME": "dark"}, {})):
        vue_, etat = image(nom, env, **reglages)
        assert vue_.pixel(4, 4) == palette["paper"], nom
        # Le trait du cadre « Booléens », à l'encre du thème ; l'onglet de l'écran montré, plein de la même encre.
        assert vue_.pixel(20, 300) == palette["ink"] and vue_.pixel(150, 52) == palette["ink"], nom
        x, y, largeur, hauteur = (int(v) for v in etat["items"]["v_marche"]["rect"])
        assert sum(vue_.pixel(i, j) == palette["led-off"] for j in range(y, y + hauteur) for i in range(x, x + largeur)) > 60, nom

    p = joue(ecran, tmp_path / "dense", tout.exe, """
        voir:v_entier=7
        attendre:200
        etat:a
        capture:a
        clic:marche
        voir:v_marche=en marche
        fermer
    """, env={"FILAIRE_BUREAU_ECHELLE": "1.25"})
    etat, vue_ = p.etat("a"), p.image("a")
    assert p.code == 0 and p.reglages == ["marche = true", "arrêter = true"], p.erreurs
    # À 1,25, la vue demanderait 1125 × 750 : l'écran de 800 pixels de haut en laisse 740 à la fenêtre (48 pixels de la
    # vue pour sa barre de titre et la barre des tâches), qui garde ses proportions.
    k = 740 / 600
    assert (etat["window"]["w"], etat["window"]["h"], etat["scale"], etat["origin"]) == (1110, 740, 1.23, [0, 0]) and (vue_.l, vue_.h) == (1110, 740)
    assert etat["items"]["arreter"]["rect"] == [760, 556, 120, 35] and etat["zones"]["arreter"] == pytest.approx([760 * k, 556 * k, 880 * k, 591 * k], abs=1)


@a_l_ecran
def test_la_fenetre_passe_sur_un_ecran_d_une_autre_echelle(tout, ecran, tmp_path):
    """D'un écran à 150 % à un autre à 100 %, la fenêtre garde sa taille apparente : ses pixels suivent l'échelle, et avec
    eux ce qu'elle montre — une vue à l'échelle de sa fenêtre, une vue à sa taille, la ligne d'état. Une fenêtre de taille
    fixe aussi ; agrandie, elle garde la taille de l'écran. Aller et revenir rend la fenêtre du départ. « ecran » joue ce
    passage : sous Windows par les messages de Windows (tests/test_windows.py), ici en changeant l'échelle que la fenêtre
    connaît. Vu le 30 décembre sur le PC de l'utilisateur, dont les deux écrans n'ont pas la même échelle : la fenêtre
    gardait ses pixels, et seules les boîtes de dialogue prenaient l'échelle du second."""
    def passe(nom, scenario, echelle=None, **reglages):
        return joue(ecran, tmp_path / nom, tout.exe, scenario, vue=dict(tout.vue, **reglages), env={"FILAIRE_BUREAU_ECHELLE": echelle} if echelle else None)

    def taille(etat):
        return etat["window"]["w"], etat["window"]["h"], etat["scale"], etat["screenScale"], etat["origin"]

    aller_retour = "voir:v_entier=7\nattendre:200\netat:a\necran:0.75\nattendre:200\netat:b\nclic:marche\nvoir:v_marche=en marche\necran:1.25\nattendre:200\netat:c\necran:1\nattendre:200\netat:d\nfermer"
    for nom, reglages in (("echelle", {}), ("taille", {"fit": "fixed"}), ("fixe", {"resizable": False}), ("fixe_taille", {"resizable": False, "fit": "fixed"})):
        p = passe(nom, aller_retour, **reglages)
        assert p.reglages == ["marche = true", "arrêter = true"], p.erreurs
        a, b, c, d = (p.etat(x) for x in "abcd")
        assert [taille(x) for x in (a, b, c, d)] == [(900, 600, 1, 1, [0, 0]), (675, 450, 0.75, 0.75, [0, 0]), (1125, 750, 1.25, 1.25, [0, 0]), (900, 600, 1, 1, [0, 0])], nom
        for etat in (b, c, d):
            k = etat["scale"]
            assert etat["items"] == a["items"] and etat["zones"]["arreter"] == pytest.approx([760 * k, 556 * k, 880 * k, 591 * k], abs=1), nom

    # La fenêtre étirée par l'utilisateur garde la forme qu'il lui a donnée. La ligne d'état suit l'échelle de l'écran, et
    # non celle de la vue ; agrandie, la fenêtre reste agrandie.
    p = passe("etiree", "voir:v_entier=7\ntaille:600x600\nvoir:#taille=600x600\nclic:arreter\nvoir:#fin=1\nattendre:200\netat:a\necran:1.25\nattendre:200\netat:b\nfermer")
    a, b = p.etat("a"), p.etat("b")
    assert taille(a) == (600, 600, 0.67, 1, [0, 100]) and taille(b) == (750, 750, 0.83, 1.25, [0, 125])
    hauteurs = [z[3] - z[1] for z in (a["zones"]["etat"], b["zones"]["etat"])]
    assert hauteurs[1] == pytest.approx(hauteurs[0] * 1.25, abs=1.5) and hauteurs[0] > 15, hauteurs
    p = passe("agrandie", "voir:v_entier=7\nattendre:200\netat:a\necran:1.25\nattendre:200\netat:b\nfermer", start="maximized")
    a, b = p.etat("a"), p.etat("b")
    assert a["window"]["maximized"] is True and b["window"] == a["window"] and (b["scale"], b["screenScale"]) == (a["scale"], 1.25)

    # Agrandie, envoyée sur l'autre écran, puis rendue à sa taille : celle qu'elle avait, à l'échelle de l'écran où elle est.
    p = passe("rendue", "voir:v_entier=7\nattendre:300\netat:a\nagrandir\nattendre:300\netat:b\necran:1.25\nattendre:200\netat:c\nrendre\nattendre:900\netat:d\nagrandir\nattendre:300\nrendre\nattendre:900\netat:e\necran:1\nattendre:200\netat:f\nfermer")
    a, b, c, d, e, f_ = (p.etat(x) for x in "abcdef")
    assert b["window"]["maximized"] is True and b["window"]["w"] > 1000 and c["window"] == b["window"] and c["screenScale"] == 1.25
    assert [taille(x) for x in (a, d, e, f_)] == [(900, 600, 1, 1, [0, 0]), (1125, 750, 1.25, 1.25, [0, 0]), (1125, 750, 1.25, 1.25, [0, 0]), (900, 600, 1, 1, [0, 0])]

    # Ouverte agrandie, elle n'a encore jamais eu sa taille : c'est celle de la vue. Tirée ensuite par son bord, elle garde celle
    # qu'on lui donne.
    p = passe("ouverte", "voir:v_entier=7\nattendre:300\necran:1.25\nattendre:200\netat:a\nrendre\nattendre:900\netat:b\ntaille:900x600\nattendre:900\netat:c\nfermer", start="maximized")
    a, b, c = (p.etat(x) for x in "abc")
    assert a["window"]["maximized"] is True and taille(b) == (1125, 750, 1.25, 1.25, [0, 0]) and (c["window"]["w"], c["window"]["h"]) == (900, 600)

    # Une vue à sa taille, dont l'échelle ne fait pas un compte rond de pixels : la fenêtre l'a à un pixel près, et ne
    # défile pas pour si peu.
    for echelle in ("1.25", "1.5", "1.75"):
        p = passe("rond" + echelle, "attendre:500\netat:a\necran:1\nattendre:200\netat:b\necran:" + echelle + "\nattendre:200\netat:c\necran:1.25\nattendre:200\netat:d\nfermer", echelle, fit="fixed", w=333, h=221)
        for nom, k in (("a", float(echelle)), ("b", 1), ("c", float(echelle)), ("d", 1.25)):
            etat = p.etat(nom)
            assert (etat["window"]["w"], etat["window"]["h"]) == pytest.approx((333 * k, 221 * k), abs=1) and etat["scale"] == etat["screenScale"] == k and etat["origin"] == [0, 0], (echelle, nom, etat["window"])
            assert etat["bars"] == [False, False], (echelle, nom, etat["window"])


# --- l'icône de la fenêtre -------------------------------------------------------------------------------------------------

def quartiers(cote):
    """Une image carrée qu'on reconnaît dans tous les sens : rouge en haut à gauche, verte en haut à droite, bleue en bas à
    gauche, transparente en bas à droite. (x, y) → (rouge, vert, bleu, alpha)."""
    def pixel(x, y):
        gauche, haut = x < cote // 2, y < cote // 2
        return (255, 0, 0, 255) if gauche and haut else (0, 255, 0, 255) if haut else (0, 0, 255, 255) if gauche else (0, 0, 0, 0)
    return pixel


def bitmap_d_icone(cote, pixel, bits=32):
    """Une image d'un fichier .ico, en bitmap : son en-tête de 40 octets (la hauteur y compte double), ses lignes de bas en
    haut, puis son masque d'un bit par pixel (1 : transparent). À 32 bits, un pixel est bleu, vert, rouge, alpha ; à 24,
    sans alpha ; à 8, 4 ou 1 bit, le rang de sa couleur dans la palette qui suit l'en-tête."""
    palette = sorted({pixel(x, y)[:3] for y in range(cote) for x in range(cote)}) if bits <= 8 else []
    assert len(palette) <= 2 ** bits

    def ligne(y):
        points = [pixel(x, y) for x in range(cote)]
        if bits > 8:
            return b"".join(bytes([bleu, vert, rouge, alpha][:bits // 8]) for rouge, vert, bleu, alpha in points)
        rangs, par_octet = [palette.index(point[:3]) for point in points], 8 // bits
        return bytes(sum(rang << (8 - bits * (i + 1)) for i, rang in enumerate(rangs[k:k + par_octet])) for k in range(0, cote, par_octet))

    def cale(octets):
        return octets + b"\0" * (-len(octets) % 4)

    lignes = b"".join(cale(ligne(y)) for y in reversed(range(cote)))
    masque = b"".join(cale(bytes(sum((pixel(x, y)[3] == 0) << (7 - x % 8) for x in range(k, min(k + 8, cote))) for k in range(0, cote, 8))) for y in reversed(range(cote)))
    couleurs = b"".join(bytes([bleu, vert, rouge, 0]) for rouge, vert, bleu in palette)
    return struct.pack("<IiiHHIIiiII", 40, cote, 2 * cote, 1, bits, 0, len(lignes) + len(masque), 0, 0, len(palette), 0) + couleurs + lignes + masque


def png_de(cote, pixel):
    """La même image en PNG (rouge, vert, bleu, alpha ; huit bits par composante)."""
    def bloc(nom, corps):
        return struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))
    lignes = b"".join(b"\0" + b"".join(bytes(pixel(x, y)) for x in range(cote)) for y in range(cote))
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", cote, cote, 8, 6, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(lignes)) + bloc(b"IEND", b"")


def fichier_ico(*images):
    """Un fichier .ico : son en-tête, une entrée de seize octets par image, puis les images. images : (côté, bits, octets)."""
    place, table, corps = 6 + 16 * len(images), b"", b""
    for cote, bits, octets in images:
        table += struct.pack("<BBBBHHII", cote % 256, cote % 256, 0, 0, 1, bits, len(octets), place + len(corps))
        corps += octets
    return struct.pack("<HHH", 0, 1, len(images)) + table + corps


def icone_recue(lance, fenetre):
    """L'icône que le système a reçue de la fenêtre (sa propriété _NET_WM_ICON) : (largeur, hauteur, pixels), un pixel
    étant (rouge, vert, bleu, alpha) ; None si la fenêtre n'en a pas donné."""
    r = subprocess.run(["xprop", "-id", fenetre, "-notype", "-f", "_NET_WM_ICON", "32c", " $0+\\n", "_NET_WM_ICON"],
                       env=dict(os.environ, **lance.ecran), capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    nombres = [int(n) for n in re.findall(r"-?\d+", r.stdout.split("_NET_WM_ICON", 1)[-1])]
    if len(nombres) < 2:
        return None
    largeur, hauteur = nombres[:2]
    return largeur, hauteur, [((n >> 16) & 255, (n >> 8) & 255, n & 255, (n >> 24) & 255) for n in nombres[2:2 + largeur * hauteur]]


avec_xprop = pytest.mark.skipif(not SDL or not all(shutil.which(x) for x in ("xvfb-run", "openbox", "xdotool", "xprop")),
                                reason="il faut SDL3 compilée pour ce poste (bash tools/construire-sdl.sh), xvfb-run, openbox, xdotool et xprop (x11-utils)")


@avec_xprop
def test_l_icone_de_la_fenetre(poste, ecran, tmp_path):
    """L'icône de la vue (favicon.ico) est celle de la fenêtre : le système la reçoit telle qu'elle est dessinée — ses
    lignes dans le bon sens, ses couleurs à leur place, sa transparence. D'un fichier à plusieurs images, la fenêtre prend
    la plus grande qu'elle sait lire : un bitmap de 32 bits (son canal alpha), de 24 bits ou à palette (son masque), un
    PNG. Un PNG nommé favicon.ico est pris aussi, comme le fait un navigateur. Un fichier qui ne se lit pas ne donne pas
    d'icône, et n'empêche rien. Les autres fichiers sont essayés sans recompiler (FILAIRE_BUREAU_ICONE)."""
    def attendue(cote, image=quartiers):
        return cote, cote, [image(cote)(x, y) for y in range(cote) for x in range(cote)]

    def moities(cote):
        return lambda x, y: (255, 255, 255, 255) if y < cote // 2 else (0, 0, 0, 255) if x < cote // 2 else (0, 0, 0, 0)

    def bitmap(cote, bits, image=quartiers):
        return cote, bits, bitmap_d_icone(cote, image(cote), bits)

    deux = fichier_ico(bitmap(16, 32), bitmap(32, 32))
    _, exe = programme_de(poste, tmp_path, "Icone", boucle(), [{"id": "t", "kind": "label", "x": 20, "y": 20, "text": "Icône"}], {"favicon.ico": deux})

    def fenetre_avec(nom, octets=None):
        env = {}
        if octets is not None:
            env["FILAIRE_BUREAU_ICONE"] = str(tmp_path / (nom + ".ico"))
            with open(env["FILAIRE_BUREAU_ICONE"], "wb") as f:
                f.write(octets)
        lance = Lance(ecran, tmp_path / nom, exe, "voir:t=Icône\nattendre:200\netat:a\nattendre:30000", env=env)
        try:
            etat = lance.etat("a")
            fenetre = lance.fenetre("Icone")
            recue = icone_recue(lance, fenetre)
            lance.x("windowactivate", fenetre)
            lance.x("key", "alt+F4")
            assert lance.finit(30).code == 0
        finally:
            lance.tue()
        return etat["window"]["icon"], recue

    # Celle du programme : deux bitmaps de 32 bits, le plus grand est pris.
    assert fenetre_avec("deux") == ([32, 32], attendue(32))
    # 24 bits, puis une palette de 256, de 16, de 2 couleurs : le masque dit ce qui est transparent.
    assert fenetre_avec("vingt_quatre", fichier_ico(bitmap(16, 24))) == ([16, 16], attendue(16))
    assert fenetre_avec("palette_8", fichier_ico(bitmap(20, 8))) == ([20, 20], attendue(20))
    assert fenetre_avec("palette_4", fichier_ico(bitmap(18, 4))) == ([18, 18], attendue(18))
    assert fenetre_avec("palette_1", fichier_ico(bitmap(17, 1, moities))) == ([17, 17], attendue(17, moities))
    # Un PNG dans le fichier .ico ; la plus grande image, compressée (BI_RLE8), ne se lit pas : la suivante est prise.
    illisible = bytearray(bitmap_d_icone(64, quartiers(64), 8))
    illisible[16:20] = struct.pack("<I", 1)
    assert fenetre_avec("png_dedans", fichier_ico((64, 8, bytes(illisible)), (48, 32, png_de(48, quartiers(48))), bitmap(16, 32))) == ([48, 48], attendue(48))
    # Un PNG sous le nom d'une icône.
    assert fenetre_avec("png_nu", png_de(24, quartiers(24))) == ([24, 24], attendue(24))
    # Rien qui se lise : la fenêtre s'ouvre, sans icône à elle (le gestionnaire de fenêtres lui prête alors la sienne).
    for nom, octets in (("tronque", b"\0\0\1\0"), ("illisible", fichier_ico((64, 8, bytes(illisible))))):
        dit, recue = fenetre_avec(nom, octets)
        assert dit == [0, 0] and recue not in [attendue(cote) for cote in (16, 32, 48, 64)], nom


# --- depuis l'éditeur ------------------------------------------------------------------------------------------------------

@a_l_ecran
def test_executer_depuis_l_editeur(poste, ecran, tmp_path, monkeypatch):
    """« Exécuter », dans l'éditeur : l'outil compile le programme à fenêtre de bureau et le lance ; sa fenêtre s'ouvre à
    l'écran, les options qu'on lui passe règlent ses entrées (--gain=3), ce qu'il écrit à sa fin arrive dans la console de
    l'éditeur, avec son code. « Arrêter » tue le programme : sa fenêtre s'en va avec lui."""
    espace = tmp_path / "espace"
    d = compteur(str(espace), bureau(MODELE), FICHIERS, nom="Edite")
    for cle, valeur in {**poste.env, **ecran, "FILAIRE_BUREAU_SCRIPT": "@" + str(tmp_path / "scenario.txt")}.items():
        monkeypatch.setenv(cle, valeur)

    def scenario(texte):
        with open(tmp_path / "scenario.txt", "w", encoding="utf-8") as f:
            f.write(textwrap.dedent(texte))

    def releve(nom, delai=60):
        chemin, limite = os.path.join(d, nom + ".json"), time.time() + delai
        while not os.path.exists(chemin) and time.time() < limite:
            time.sleep(0.05)
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)

    def fenetres():
        """Les fenêtres du programme que l'écran montre (le titre est cherché sans son accent, que xdotool lit mal)."""
        return subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^Compteur dessin"], env=dict(os.environ), capture_output=True, text=True, timeout=30).stdout.split()

    with Server(workspace=str(espace)) as srv:
        scenario("""
            voir:gain=3
            voir:produit~6
            etat:tourne.json
            clic:arret
            voir:#fin=1
            fermer
        """)
        code, res = srv.post("/api/build", {"project": "Edite", "run": True, "args": ["--gain=3"]})
        assert code == 200 and res["ok"], res
        st, entrees = srv.wait_job(timeout=300)
        sortie = "".join(e["t"] for e in entrees if e["k"] == "out")
        assert st["ok"] and st["exitCode"] == 0 and st["phase"] == "done", entrees
        tours = int(re.search(r"^tours = (\d+)$", sortie, re.M).group(1))
        assert f"produit = {3 * (tours - 1)}\n" in sortie and f"total = {100 + tours}\n" in sortie, sortie
        tourne = releve("tourne")
        assert (tourne["title"], tourne["ended"], tourne["window"]["w"], tourne["window"]["h"]) == ("Compteur dessiné", False, 500, 380)

        scenario("""
            voir:gain=2
            etat:ouvert.json
            attendre:60000
        """)
        assert srv.post("/api/build", {"project": "Edite", "run": True})[1]["ok"]
        releve("ouvert")
        debut = time.time()
        assert len(fenetres()) == 1 and srv.post("/api/job/stop", {})[0] == 200
        st, entrees = srv.wait_job(timeout=10)
        assert st["ok"] is False and time.time() - debut < 5
        limite = time.time() + 5
        while time.time() < limite and fenetres():
            time.sleep(0.1)
        assert fenetres() == [], "la fenêtre du programme arrêté est restée à l'écran"


# --- ce que le designer apprend ---------------------------------------------------------------------------------------------

def formes_du_designer():
    """Ce que le designer pose — la table des éléments (resources/ihm.elements.json) —, ce que l'outil dit que la fenêtre de
    bureau dessine (src/view.cpp, kDesktopKinds), et ce que son runtime dessine en effet
    (resources/desktop_transport.cpp)."""
    table = json.loads(lit(ROOT, "resources", "ihm.elements.json"))
    coeur, runtime = lit(ROOT, "src", "view.cpp"), lit(ROOT, "resources", "desktop_transport.cpp")
    dites = re.findall(r'"([\w-]+)"', re.search(r"kDesktopKinds\[\] = \{(.*?)\};", coeur, re.S).group(1))
    dessinees = re.findall(r'"([\w-]+)"', re.search(r"bool isFormKind\(.*?kForms\[\] = \{(.*?)\};", runtime, re.S).group(1))
    dessinees += re.findall(r'kind == "([\w-]+)"', re.search(r"bool isDecorKind\(.*?\n\}", runtime, re.S).group(0))
    return table, dites, dessinees


def test_les_formes_que_la_fenetre_de_bureau_dessine():
    """Trois listes s'accordent : la table des éléments du designer, ce que l'outil dit que la fenêtre de bureau dessine, et
    ce que son runtime dessine en effet. Aujourd'hui la fenêtre dessine tout ce que le designer pose, sauf le bloc de HTML —
    les huit formes du 28 décembre, le tableur et l'arbre du lendemain y compris. Une forme que le designer apprendra et
    que le runtime ne dessine pas encore n'est pas une faute : il suffit qu'elle manque à kDesktopKinds (src/view.cpp) et
    qu'elle nomme dans la table une forme que la fenêtre dessine (« fallback ») — la fenêtre la montre alors à sa place, et
    l'outil le dit (test_une_forme_que_le_designer_apprend_avant_la_fenetre). Pour apprendre une forme à la fenêtre de
    bureau : docs/architecture.md, « La fenêtre de bureau »."""
    table, dites, dessinees = formes_du_designer()
    formes, decors = list(table["forms"]), list(table["decors"])
    assert len(formes) >= 22 and len(decors) >= 6 and len(set(dites)) == len(dites)
    # Ce que l'outil annonce est ce que le runtime dessine — le bloc de HTML à part, qu'il laisse vide et que l'outil dit.
    assert sorted(dites) == sorted(set(dessinees) - {"html"}), "kDesktopKinds (src/view.cpp) et isFormKind / isDecorKind (resources/desktop_transport.cpp) ne disent pas la même chose"
    assert set(dites) <= set(formes + decors), "kDesktopKinds nomme une forme que le designer n'a pas"
    assert set(decors) - set(dites) == {"html"}, "un décor que la fenêtre de bureau ne dessine pas n'a rien pour le remplacer"
    assert {"rocker", "toggle", "lit", "knob", "gauge", "tank", "thermo", "big", "table", "tree"} <= set(dites)
    # Chaque forme qui manque à la fenêtre de bureau en nomme une qu'elle dessine.
    for forme in sorted(set(formes) - set(dites)):
        assert table["forms"][forme].get("fallback") in dites, f"« {forme} » ne nomme pas une forme que la fenêtre de bureau dessine (« fallback », resources/ihm.elements.json)"


def test_une_forme_que_le_designer_apprend_avant_la_fenetre(tmp_path):
    """Le designer apprendra des formes avant la fenêtre de bureau, comme il l'a fait le 28 décembre. La table est ici celle
    d'une copie des ressources de l'outil (« --dev »), qui a quatre formes de plus : un compteur, que remplace un cadran ; une
    horloge, que remplace ce compteur — et donc, de proche en proche, un cadran ; un poussoir, que remplace un bouton ; une
    molette, que rien ne remplace. Dans une vue de bureau, la vérification dit pour chacune ce que la fenêtre montre à sa
    place, sous le nom que la palette lui donne, et vue.json le porte à la fenêtre (« fallback »), avec les réglages
    d'office qui ne sont pas ceux de la remplaçante : le poussoir commute à l'appui, quand un bouton s'armerait. La fenêtre
    du navigateur dessine tout : rien ne s'y dit, rien ne s'y ajoute."""
    autre = tmp_path / "autre-filaire"
    shutil.copytree(os.path.join(ROOT, "resources"), autre / "resources")
    os.symlink(os.path.join(ROOT, "web"), autre / "web")
    table = json.loads(lit(ROOT, "resources", "ihm.elements.json"))
    table["forms"].update({
        "compteur": {"name": "Compteur", "a": "un compteur", "since": 4, "fallback": "gauge", "size": [200, 172], "keys": list(table["forms"]["gauge"]["keys"])},
        "horloge": {"name": "Horloge", "a": "une horloge", "since": 4, "fallback": "compteur", "size": [200, 172], "keys": ["label", "hideLabel"]},
        "poussoir": {"name": "Poussoir", "a": "un poussoir", "since": 4, "fallback": "button", "size": [150, 0], "keys": ["text", "action"]},
        "molette": {"name": "Molette", "a": "une molette", "since": 4, "size": [150, 0], "keys": ["label", "hideLabel", "min", "max"]}})
    table["fits"]["number"]["indicator"] += [["compteur", "Compteur"], ["horloge", "Horloge"]]
    table["fits"]["number"]["control"].append(["molette", "Molette"])
    table["fits"]["bool"]["control"].append(["poussoir", "Poussoir"])
    (autre / "resources" / "ihm.elements.json").write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")

    def avec_la_table(commande, d):
        r = subprocess.run([BINARY, commande, "--dev", str(autre), d], capture_output=True, text=True, timeout=120)
        return r.returncode, [x[len("avertissement : "):] for x in (r.stdout + r.stderr).splitlines() if x.startswith("avertissement : ")], r.stdout + r.stderr

    elements = [{"id": "c", "kind": "compteur", "var": "produit", "x": 10, "y": 10, "max": 50}, {"id": "h", "kind": "horloge", "var": "tours", "x": 230, "y": 10},
                {"id": "p", "kind": "poussoir", "var": "arreter", "x": 450, "y": 10, "text": "Fin"}, {"id": "m", "kind": "molette", "var": "gain", "x": 450, "y": 80},
                {"id": "g", "kind": "gauge", "var": "produit", "x": 10, "y": 200}]
    d = dessine(tmp_path, elements, format=4, window={"w": 700, "h": 400, "kind": "desktop"})
    code, avertissements, sortie = avec_la_table("check", d)
    assert code == 0 and "erreur : " not in sortie, sortie
    debut = "la fenêtre de bureau ne dessine pas encore cette forme. Elle montre à sa place "
    assert avertissements == [f"{VUE} : « c », un compteur : {debut}un cadran.", f"{VUE} : « h », une horloge : {debut}un cadran.", f"{VUE} : « p », un poussoir : {debut}un bouton.",
                              f"{VUE} : « m », une molette : {debut}la forme d'office de sa variable ; sans variable, un cadre vide."], avertissements
    assert avec_la_table("gen", d)[0] == 0
    portes = {x["id"]: x for x in vue_json(d)["items"]}
    assert {i: (x["kind"], x.get("fallback")) for i, x in portes.items()} == {"c": ("compteur", "gauge"), "h": ("horloge", "gauge"), "p": ("poussoir", "button"), "m": ("molette", None),
                                                                             "g": ("gauge", None)}
    assert portes["p"]["action"] == "switch-press" and portes["c"]["max"] == 50 and "action" not in portes["c"]
    # La fenêtre du navigateur : ni avertissement, ni rien de plus dans vue.json.
    web = dessine(tmp_path, elements, nom="Web", format=4, window={"w": 700, "h": 400})
    code, avertissements, sortie = avec_la_table("check", web)
    assert code == 0 and not any("fenêtre de bureau" in x for x in avertissements) and avec_la_table("gen", web)[0] == 0, sortie
    assert all("fallback" not in x and "action" not in x for x in vue_json(web)["items"])


@a_l_ecran
def test_une_forme_que_la_fenetre_ne_connait_pas(tout, ecran, tmp_path):
    """Une vue dont un élément a une forme que ce runtime ne connaît pas — le designer l'a apprise après lui — s'ouvre
    quand même. Liée à une variable, la forme inconnue prend celle qu'elle nomme pour la remplacer (« fallback ») si
    elle convient à sa variable, sinon la forme d'office de son type : un champ pour un nombre qu'on règle, un afficheur
    pour un nombre qu'on lit, un bouton ou un voyant pour un booléen — et elle se règle. Liée à rien, elle prend encore
    le dessin de celle qui la remplace ; si elle n'en nomme pas, ou décor inconnu, elle garde sa place : un cadre en
    tirets, qui dit ce qu'elle est. Des réglages inconnus sont ignorés. (L'outil écrit « fallback » pour chaque forme
    que cette fenêtre ne dessine pas : test_une_forme_que_le_designer_apprend_avant_la_fenetre ; ici, la vue est écrite
    à la main, pour ce qu'il n'écrit pas.)"""
    modele = json.loads(json.dumps(tout.vue))
    modele["items"] = [x for x in modele["items"] if x["id"] in ("barre", "arreter")] + [
        {"id": "molette", "kind": "roue", "var": "a_entier", "screen": "bools", "x": 40, "y": 120, "zones": [{"from": 5, "color": "amber"}], "ticks": 4, "min": 0, "max": 20},
        {"id": "aiguille", "kind": "compteur", "var": "s_entier", "screen": "bools", "x": 240, "y": 120, "mark": 12, "dir": "v"},
        {"id": "citerne", "kind": "silo", "fallback": "bar", "var": "s_entier", "screen": "bools", "x": 440, "y": 120, "max": 20},
        {"id": "sonde", "kind": "pyrometre", "fallback": "select", "var": "s_entier", "screen": "bools", "x": 640, "y": 120},
        {"id": "levier", "kind": "manette", "fallback": "switch", "var": "a_marche", "screen": "bools", "x": 40, "y": 200},
        {"id": "pousse", "kind": "culbuteur", "var": "a_top", "screen": "bools", "x": 440, "y": 200},
        {"id": "lampe", "kind": "temoin", "var": "s_marche", "screen": "bools", "x": 240, "y": 200, "shape": "square"},
        {"id": "tachy", "kind": "tachymetre", "fallback": "gauge", "var": "s_entier", "screen": "bools", "x": 640, "y": 200, "max": 20},
        {"id": "libre", "kind": "compteur", "screen": "bools", "x": 40, "y": 280, "label": "Régime"},
        {"id": "cuve", "kind": "silo", "fallback": "bar", "screen": "bools", "x": 640, "y": 400, "label": "Cuve"},
        {"id": "menus", "kind": "menubar", "screen": "bools", "x": 240, "y": 280, "w": 300, "h": 30, "items": ["Fichier", "Aide"]},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:aiguille=7
        etat:depart
        clic:molette/plus
        voir:aiguille=8
        voir:citerne=8
        voir:sonde=8
        voir:tachy=8
        clic:levier
        voir:lampe=vrai
        voir:levier=vrai
        clic:pousse
        fermer
    """, vue=modele)
    assert p.code == 0 and p.reglages == ["entier = 8", "marche = true", "impulsion = true (armé)", "arrêter = true"], p.erreurs
    etat = p.etat("depart")
    assert etat["said"]["molette"] == "7" and etat["said"]["libre"] == "? Régime" and etat["said"]["menus"] == "? menubar" and etat["said"]["lampe"] == "faux"
    assert etat["items"]["libre"]["rect"] == [40, 280, 120, 80] and etat["items"]["menus"]["rect"] == [240, 280, 300, 80]
    # Les formes prises, reconnues à leur hauteur : un champ et ses deux pas, un afficheur, une barre (15 px sous son
    # libellé, la ligne de son nombre), un afficheur encore (une liste de choix ne convient pas à un nombre), un interrupteur (22 px), un bouton.
    assert "molette/moins" in etat["zones"] and "molette/plus" in etat["zones"]
    hauteurs = {nom: etat["items"][nom]["rect"][3] for nom in ("molette", "aiguille", "citerne", "sonde", "levier", "pousse")}
    assert hauteurs == {"molette": 47.8, "aiguille": 47.8, "citerne": 34.8, "sonde": 47.8, "levier": 41.8, "pousse": 35}, hauteurs
    formes = {nom: etat["items"][nom]["form"] for nom in ("molette", "aiguille", "citerne", "sonde", "levier", "pousse", "lampe", "tachy", "libre", "menus")}
    assert formes == {"molette": "field", "aiguille": "field", "citerne": "bar", "sonde": "field", "levier": "switch", "pousse": "button", "lampe": "led", "tachy": "gauge",
                      "libre": "compteur", "menus": "menubar"}, formes
    # Une forme que la fenêtre a apprise depuis peut en remplacer une autre : un cadran, à sa taille d'office, gradué.
    assert etat["items"]["tachy"]["rect"] == [640, 200, 200, 172] and etat["scales"]["tachy"]["texts"] == ["0", "5", "10", "15", "20"]
    # Liée à rien, la forme inconnue qui nomme sa remplaçante en prend le dessin : une barre, à zéro, de sa taille d'office.
    assert etat["items"]["cuve"] == {"rect": [640, 400, 200, 34.8], "form": "bar"} and etat["said"]["cuve"] == "0"


# --- les cadrans, les niveaux, les interrupteurs ------------------------------------------------------------------------------
#
# Les huit formes du 28 décembre — un cadran, un réservoir, un thermomètre, un grand afficheur, un bouton rotatif, un
# interrupteur à bascule, un interrupteur à levier, un bouton lumineux — et ce qu'une barre et une glissière ont appris avec
# elles : debout, une couleur, des graduations, un repère, des zones de couleur, la valeur qu'on n'écrit pas. La page fait
# foi (web/js/elements.js, web/js/scale.js, web/style.css) : ce que la fenêtre calcule d'une échelle est comparé à ce que
# scale.js en calcule, sous Node ; ce qu'elle dessine, aux mesures de la feuille de style, là où un pixel est sûr.

LIBELLE = 19.8                    # la ligne du nom d'un élément et ce qui la sépare de son corps (.fe-label, .fe)
CADRAN = (200, 152, 100, 96)      # le dessin d'un cadran : sa largeur, sa hauteur, son centre (elements.js, DIAL)
BOUTON = (150, 132, 75, 70)       # celui d'un bouton rotatif (KNOB)
ENTIERES = ("s_entier", "s_octet", "a_entier", "tours")


def vue_de(tout, elements):
    """La vue du programme « Tout », récrite sans le recompiler : sa barre d'écrans, son bouton d'arrêt, et ces éléments
    sur son premier écran."""
    modele = json.loads(json.dumps(tout.vue))
    modele["items"] = [x for x in modele["items"] if x["id"] in ("barre", "arreter")] + [dict(e, screen="bools") for e in elements]
    return modele


def themes_de_l_editeur():
    """Les couleurs écrites des deux thèmes de l'éditeur, le clair puis le sombre : {nom: (rouge, vert, bleu)}."""
    return [{nom: couleur_css(valeur)[:3] for nom, valeur in palette.items() if re.fullmatch(r"#[0-9a-f]{3,6}", valeur.strip(), re.I)} for palette in palettes_de_l_editeur()]


def couleur_dite(theme, texte):
    """Ce qu'une page donne pour couleur à ce qu'un réglage nomme (« var(--err) », « #0a7 »), dans ce thème : « #rrggbb »."""
    m = re.fullmatch(r"var\(--([\w-]+)\)", texte)
    return "#%02x%02x%02x" % (theme[m.group(1)] if m else couleur_css(texte)[:3])


def melange(a, b, part):
    """color-mix(in srgb, a part, b), comme la fenêtre le calcule."""
    return tuple(int(x * part + y * (1 - part) + 0.5) for x, y in zip(a, b))


def proche(a, b, ecart=1):
    return all(abs(x - y) <= ecart for x, y in zip(a, b))


def bandes(image, de, a, x=None, y=None):
    """Les couleurs d'une ligne (y) ou d'une colonne (x) de l'image, de « de » à « a » exclu, plage par plage :
    [(couleur, longueur)]."""
    rendu = []
    for k in range(de, a):
        c = image.pixel(k, y) if x is None else image.pixel(x, k)
        if rendu and rendu[-1][0] == c:
            rendu[-1][1] += 1
        else:
            rendu.append([c, 1])
    return [(c, n) for c, n in rendu]


def compte(image, boite, couleur, ecart=0):
    """Combien de pixels de la boîte [x, y, largeur, hauteur] ont cette couleur — exactement, ou à cet écart près par
    composante : un texte fin est lissé, et peu de ses pixels ont sa couleur pleine."""
    x, y, largeur, hauteur = (int(v) for v in boite)
    return sum(proche(image.pixel(i, j), couleur, ecart) for j in range(y, y + hauteur) for i in range(x, x + largeur))


def corps(e):
    """La boîte du corps d'un élément qui porte son nom au-dessus de lui : [x, y, largeur, hauteur], en pixels de la vue."""
    return (e["x"], e["y"] + LIBELLE, e["w"], e["h"] - LIBELLE)


def centre_du_dessin(boite, dessin):
    """Le centre d'un cadran ou d'un bouton rotatif dans la boîte de son corps, et l'échelle de son dessin : il y tient à la
    plus grande échelle qui garde ses proportions, au milieu."""
    x, y, largeur, hauteur = boite
    l, h, cx, cy = dessin
    k = min(largeur / l, hauteur / h)
    return x + largeur / 2 + (cx - l / 2) * k, y + hauteur / 2 + (cy - h / 2) * k, k


def point_du_dessin(e, dessin, degres, rayon):
    """Le pixel de la fenêtre où tombe, dans le dessin d'un élément, le point à cet angle (0 vers le haut, dans le sens des
    aiguilles d'une montre) et à cette distance de son centre, comptée dans les mesures du dessin."""
    cx, cy, k = centre_du_dessin(corps(e), dessin)
    a = math.radians(degres - 90)
    return math.floor(cx + rayon * k * math.cos(a)), math.floor(cy + rayon * k * math.sin(a))


def autour(e, degres, rayon, dessin=BOUTON):
    """« identifiant@fx,fy » : où cliquer dans la zone d'un bouton rotatif pour toucher ce point de son dessin. La zone est
    la boîte de son corps, arrondie aux pixels comme la fenêtre l'arrondit."""
    x, y, largeur, hauteur = corps(e)
    x0, y0, x1, y1 = (math.floor(v + 0.5) for v in (x, y, x + largeur, y + hauteur))
    px, py = point_du_dessin(e, dessin, degres, rayon)
    return f"{e['id']}@{(px + 0.5 - x0) / (x1 - x0):.4f},{(py + 0.5 - y0) / (y1 - y0):.4f}"


def echelles_de_la_page(cas):
    """Ce que la page calcule de l'échelle de chaque élément (web/js/scale.js, web/js/elements.js), demandé à Node : ses
    bornes, ses graduations — les petits traits là où la page en trace : sur un cadran, et debout — et ce qu'elles
    écrivent, ses zones de couleur, son repère, la part que sa valeur atteint et la couleur qu'elle y prend — celle de la
    zone où elle tombe pour ce qui se remplit, celle de l'élément pour une aiguille. cas :
    {identifiant: {"style", "props", "integer", "value"}}."""
    script = """
import { rangeOf, ticksOf, tickText, zonesOf, zoneAt, partOf, numberOf, colorOf } from './web/js/scale.js';
import { scaleShown, isUpright } from './web/js/elements.js';
const out = {};
for (const [id, c] of Object.entries(JSON.parse(process.argv[1]))) {
  const range = rangeOf(c.props);
  const scaled = scaleShown(c.style, c.props) && !range.flat;
  const ticks = scaled ? ticksOf(range, Math.round(Number(c.props.ticks)) || 0, c.integer) : { major: [], minor: [], step: 0 };
  const zones = zonesOf(c.props, range);
  const mark = numberOf(c.props.mark);
  out[id] = {
    from: range.from, to: range.to, flat: range.flat, scaled, major: ticks.major,
    minor: c.style === 'gauge' || isUpright(c.style, c.props) ? ticks.minor : [],
    texts: ticks.major.map((v) => tickText(v, ticks.step)),
    zones: zones.map((z) => [z.from, z.to, z.color]),
    mark: mark !== null && !range.flat && mark >= range.from && mark <= range.to ? mark : null,
    part: partOf(range, c.value),
    color: (c.style === 'gauge' || c.style === 'knob' ? '' : zoneAt(zones, c.value)) || colorOf(c.props.color),
  };
}
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cas)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# Des échelles : (forme, variable du programme « Tout », réglages). « écho taux » vaut 40, « écho réel » 2,5, « écho entier »
# 7, « écho octet » 200 ; « taux » et « entier », qu'on règle, 40 et 7.
VALEURS = {"s_pct": 40, "s_reel": 2.5, "s_entier": 7, "s_octet": 200, "a_pct": 40, "a_entier": 7}
ECHELLES = [
    ("bar", "s_pct", {"scale": True}),
    ("bar", "s_pct", {"scale": True, "min": -50, "max": 50}),
    ("bar", "s_pct", {"scale": True, "max": 55, "ticks": 4}),
    ("bar", "s_reel", {"scale": True, "max": 1}),
    ("bar", "s_reel", {"scale": True, "min": 0.1, "max": 0.7}),
    ("bar", "s_reel", {"scale": True, "min": -0.001, "max": 0.001}),
    ("bar", "s_reel", {"scale": True, "min": -3, "max": 3, "ticks": 7}),
    ("bar", "s_pct", {"scale": True, "max": 1000000}),
    ("bar", "s_pct", {"scale": True, "min": 37, "max": 91}),
    ("bar", "s_entier", {"scale": True, "max": 3}),
    ("bar", "s_entier", {"scale": True, "max": 7}),
    ("bar", "s_entier", {"scale": True, "max": 23}),
    ("bar", "s_entier", {"scale": True, "min": 1, "max": 6}),
    ("bar", "s_entier", {"scale": True, "min": 0.5, "max": 3.5}),
    ("bar", "s_entier", {"scale": True, "min": -8, "max": 8}),
    ("bar", "s_octet", {"scale": True, "max": 255}),
    ("bar", "s_octet", {"scale": True, "max": 250}),
    ("bar", "s_pct", {"scale": True, "min": 10, "max": 10}),
    ("bar", "s_pct", {"scale": True, "min": 20, "max": 10, "zones": [{"from": 12, "color": "red"}], "mark": 15}),
    ("bar", "s_pct", {"scale": True, "min": 150}),
    ("bar", "s_pct", {"scale": True, "min": "5", "max": " 25.5 "}),
    ("bar", "s_pct", {"scale": True, "min": "", "max": "cent"}),
    ("bar", "s_pct", {"scale": True, "ticks": 50}),
    ("bar", "s_pct", {"scale": True, "ticks": 51}),
    ("bar", "s_pct", {"scale": True, "ticks": 2.4}),
    ("bar", "s_pct", {"scale": True, "ticks": 2.5}),
    ("bar", "s_pct", {"scale": True, "ticks": "3"}),
    ("bar", "s_pct", {"scale": True, "ticks": -1}),
    ("bar", "s_pct", {"ticks": 5}),
    ("bar", "s_pct", {"scale": True, "zones": [{"from": 80, "color": "red"}], "mark": 40}),
    ("bar", "s_pct", {"scale": True, "zones": [{"from": 60, "color": "blue"}, {"from": 20, "color": "#0a7"}, {"from": 20, "color": "amber"}, {"from": 200, "color": "red"},
                                               {"from": "x", "color": "red"}, {"from": 10, "color": "rose"}, 7, {"color": "green"}], "mark": "50"}),
    ("bar", "s_pct", {"scale": True, "min": 30, "zones": [{"from": -10, "color": "green"}, {"from": 35, "color": "#C00000"}], "mark": 30}),
    ("bar", "s_pct", {"scale": True, "mark": 101, "color": "amber"}),
    ("bar", "s_pct", {"scale": True, "mark": 100, "zones": [{"from": 100, "color": "red"}], "color": "#123456"}),
    ("bar", "s_pct", {"dir": "v", "scale": True, "color": "vert"}),
    ("gauge", "s_pct", {}),
    ("gauge", "s_entier", {"max": 20, "zones": [{"from": 15, "color": "amber"}, {"from": 5, "color": "green"}], "mark": 12}),
    ("gauge", "s_pct", {"scale": False, "color": "blue"}),
    ("tank", "s_reel", {"max": 10}),
    ("tank", "s_reel", {"max": 10, "scale": False, "mark": 2.5}),
    ("thermo", "s_entier", {"min": -20, "max": 40, "zones": [{"from": 0, "color": "blue"}, {"from": 30, "color": "red"}]}),
    ("knob", "a_pct", {"max": 100, "step": 10}),
    ("knob", "a_entier", {"max": 20, "ticks": 4, "color": "red"}),
]


@a_l_ecran
def test_les_echelles_sont_celles_de_la_page(tout, ecran, tmp_path):
    """L'échelle d'un élément gradué est celle que la page calcule, pour les mêmes réglages : ses bornes — celles qu'on
    règle, écrites en nombre ou en texte ; de 0 à 100 sans elles ; rien à mesurer quand le haut n'est pas au-dessus du
    bas —, le nombre de ses divisions quand on ne le dit pas (un pas rond, des graduations qui en sont des multiples, et
    entières pour une variable entière tant que l'échelle s'y prête), ses petits traits, ce que chaque graduation écrit, ses
    zones de couleur rangées et bornées, son repère s'il est dans l'échelle, la part que la valeur atteint et la couleur
    qu'elle y prend. Une quarantaine d'échelles, dans les deux thèmes : la fenêtre dit ce qu'elle a calculé, Node ce que
    scale.js calcule."""
    if not shutil.which("node"):
        pytest.skip("node n'est pas installé")
    elements = [{"id": f"e{k}", "kind": forme, "var": variable, "x": 10 + 110 * (k % 8), "y": 90 + 75 * (k // 8), "w": 100, **reglages} for k, (forme, variable, reglages) in enumerate(ECHELLES)]
    page = echelles_de_la_page({f"e{k}": {"style": forme, "props": reglages, "integer": variable in ENTIERES, "value": VALEURS[variable]} for k, (forme, variable, reglages) in enumerate(ECHELLES)})
    # Ce qu'on en sait d'avance, pour quelques-unes : la page ne s'est pas trompée de question.
    assert page["e1"]["texts"] == ["-50", "-25", "0", "25", "50"] and page["e2"]["texts"] == ["0", "13.8", "27.5", "41.3", "55"] and page["e9"]["major"] == [0, 1, 2, 3]
    assert page["e17"]["flat"] and page["e18"]["flat"] and page["e18"]["zones"] == [] and page["e19"]["to"] == 250 and (page["e20"]["from"], page["e20"]["to"]) == (5, 25.5)
    assert page["e30"]["zones"] == [[20, 60, "var(--led-amber)"], [60, 100, "var(--t-i32)"]] and page["e30"]["mark"] == 50 and not page["e28"]["scaled"] and page["e35"]["scaled"]
    for theme, env in zip(themes_de_l_editeur(), ({}, {"FILAIRE_BUREAU_THEME": "dark"})):
        p = joue(ecran, tmp_path / ("sombre" if env else "clair"), tout.exe, "voir:e0=40\nvoir:e9=7\nattendre:100\netat:echelles\nfermer", env=env, vue=vue_de(tout, elements))
        assert p.code == 0, p.erreurs
        vues = p.etat("echelles")["scales"]
        assert sorted(vues) == sorted(page)
        for k, (forme, variable, reglages) in enumerate(ECHELLES):
            attendu = dict(page[f"e{k}"])
            attendu["zones"] = [[de, a, couleur_dite(theme, c)] for de, a, c in attendu["zones"]]
            attendu["color"] = couleur_dite(theme, attendu["color"] or ("var(--t-i32)" if variable in ENTIERES else "var(--t-f64)"))
            vu = {nom: valeur for nom, valeur in vues[f"e{k}"].items() if nom != "hidden"}
            assert vu == attendu, (k, forme, variable, reglages, vu, attendu)


@a_l_ecran
def test_les_graduations_qui_se_chevauchent(tout, ecran, tmp_path):
    """De deux graduations écrites qui se chevaucheraient — il faut trois pixels entre elles —, la seconde s'efface ; la
    première et la dernière de l'échelle restent toujours, et une graduation ne reste que si elle tient aussi à distance
    de la dernière. Debout, une graduation écrite a la hauteur de ses chiffres, 10,5 px : sur 128,2 px partagés en vingt,
    il en reste une sur trois, et rien entre la quinzième et la dernière. Couchée, sa largeur est celle de son texte : une
    échelle serrée en efface, une échelle large n'en efface aucune, et une échelle qui n'en a que deux les garde."""
    elements = [
        {"id": "debout", "kind": "bar", "var": "s_pct", "x": 40, "y": 100, "dir": "v", "scale": True, "ticks": 20},
        {"id": "serree", "kind": "bar", "var": "s_pct", "x": 200, "y": 100, "w": 200, "scale": True, "ticks": 20},
        {"id": "large", "kind": "bar", "var": "s_pct", "x": 200, "y": 200, "w": 600, "scale": True, "ticks": 2},
        {"id": "deux", "kind": "bar", "var": "s_pct", "x": 200, "y": 300, "w": 30, "scale": True, "ticks": 1, "readout": False},
        {"id": "reservoir", "kind": "tank", "var": "s_pct", "x": 440, "y": 300, "h": 76, "ticks": 10},
    ]
    p = joue(ecran, tmp_path, tout.exe, "voir:debout=40\nattendre:100\netat:vu\nfermer", vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    etat = p.etat("vu")
    effacees = {nom: etat["scales"][nom]["hidden"] for nom in ("debout", "serree", "large", "deux", "reservoir")}
    assert etat["items"]["debout"]["rect"] == [40, 100, 80, 180] and len(etat["scales"]["debout"]["texts"]) == 21
    assert effacees["debout"] == [1, 2, 4, 5, 7, 8, 10, 11, 13, 14, 16, 17, 18, 19], effacees
    assert effacees["large"] == [] and effacees["deux"] == [] and etat["scales"]["deux"]["texts"] == ["0", "100"]
    assert len(effacees["serree"]) >= 10 and 0 not in effacees["serree"] and 20 not in effacees["serree"], effacees
    # Un réservoir bas : 76 px, dont 24,2 pour ses dix divisions — la cinquième n'est à 13,5 px d'aucun des deux bouts, qui
    # restent seuls.
    assert effacees["reservoir"] == list(range(1, 10)), effacees


@a_l_ecran
def test_les_cadrans_et_les_niveaux(tout, ecran, tmp_path):
    """Ce que la fenêtre dessine d'un cadran, d'un réservoir, d'un thermomètre, d'une barre debout, d'une barre graduée et
    d'un grand afficheur, là où un pixel est sûr, dans les deux thèmes. Chacun a la taille d'office de la page. Le cadran :
    son arc de la couleur de son type, sa zone de la couleur qu'elle nomme, son aiguille à l'angle de sa valeur, son moyeu,
    son repère. Le réservoir : ouvert en haut, un trait de 2 px, rempli par le bas à la part de sa valeur. Le
    thermomètre : son tube et sa boule, de la couleur qu'on lui écrit. La barre debout : remplie par le bas, de la couleur
    qu'on lui nomme, son repère en travers, qui la dépasse de 3 px. La barre graduée : remplie de la couleur de la zone où
    tombe sa valeur, son repère, un trait par division dessous, et pas de nombre à côté quand on n'en veut pas. Le grand
    afficheur : ses chiffres de la couleur qu'on lui nomme."""
    elements = [
        {"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 20, "y": 100, "max": 100, "unit": "%", "zones": [{"from": 80, "color": "amber"}], "mark": 60},
        {"id": "cuve", "kind": "tank", "var": "s_reel", "x": 240, "y": 100, "max": 10, "unit": "V"},
        {"id": "thermo", "kind": "thermo", "var": "s_entier", "x": 370, "y": 100, "max": 20, "color": "#c00000"},
        {"id": "debout", "kind": "bar", "var": "s_pct", "x": 480, "y": 100, "dir": "v", "color": "amber", "mark": 40},
        {"id": "chiffres", "kind": "big", "var": "s_entier", "x": 580, "y": 100, "unit": "tr/min", "color": "blue"},
        {"id": "graduee", "kind": "bar", "var": "s_pct", "x": 580, "y": 200, "w": 300, "scale": True, "ticks": 4, "readout": False, "zones": [{"from": 30, "color": "#0a7"}], "mark": 75},
        {"id": "petits", "kind": "big", "var": "s_reel", "x": 580, "y": 300, "w": 120, "size": 18, "digits": 2, "hideLabel": True},
    ]
    scenario = "voir:cadran=40 %\nvoir:chiffres=7 tr/min\nattendre:150\netat:vu\ncapture:vu\nfermer"
    for nom, c, env in zip(("clair", "sombre"), themes_de_l_editeur(), ({}, {"FILAIRE_BUREAU_THEME": "dark"})):
        p = joue(ecran, tmp_path / nom, tout.exe, scenario, env=env, vue=vue_de(tout, elements))
        assert p.code == 0, p.erreurs
        etat, image = p.etat("vu"), p.image("vu")
        assert etat["scale"] == 1 and etat["origin"] == [0, 0]
        # La taille de chacun : celle que la page lui donne d'office ; un grand afficheur a la hauteur de ses chiffres.
        boites = {e["id"]: etat["items"][e["id"]]["rect"] for e in elements}
        assert boites == {"cadran": [20, 100, 200, 172], "cuve": [240, 100, 110, 190], "thermo": [370, 100, 90, 200], "debout": [480, 100, 80, 180], "chiffres": [580, 100, 180, 63.8],
                          "graduee": [580, 200, 300, 50.8], "petits": [580, 300, 120, 19.8]}, boites
        assert {e["id"]: etat["items"][e["id"]]["form"] for e in elements} == {"cadran": "gauge", "cuve": "tank", "thermo": "thermo", "debout": "bar", "chiffres": "big", "graduee": "bar",
                                                                               "petits": "big"}
        dits = {e["id"]: etat["said"][e["id"]] for e in elements}
        assert dits == {"cadran": "40 %", "cuve": "2.5 V", "thermo": "7", "debout": "40", "chiffres": "7 tr/min", "graduee": "40", "petits": "2.50"}, dits

        # Le cadran. Son centre est à (120 ; 215,9), son arc à 86 px, épais de 9 : en haut, la couleur de son type ; à 96°,
        # dans sa zone ; l'aiguille pointe à -24° (40 sur 100), et rien n'est à +24° ; le moyeu est clair ; le repère, à
        # 60, est le seul trait rouge.
        cadran = dict(elements[0], w=200, h=172)
        assert image.pixel(*point_du_dessin(cadran, CADRAN, 0, 86)) == c["t-f64"] and image.pixel(*point_du_dessin(cadran, CADRAN, 96, 86)) == c["led-amber"]
        assert image.pixel(*point_du_dessin(cadran, CADRAN, -24, 14)) == c["t-f64"] and image.pixel(*point_du_dessin(cadran, CADRAN, 24, 14)) == c["paper"]
        assert image.pixel(120, 216) == c["surface"] and compte(image, boites["cadran"], c["err"]) >= 8
        # Ses chiffres, en gras, à l'encre ; son unité, petite, de la couleur de son type.
        assert compte(image, (90, 230, 60, 24), c["ink"]) > 30 and compte(image, (105, 256, 30, 14), c["t-f64"], 80) > 6 and compte(image, (105, 256, 30, 14), c["ink"], 60) == 0

        # Le réservoir : 6 px de marge, 103 px vides, 34 remplis (le quart de ses 137 px), son fond de 2 px, 6 px de marge ;
        # son bord droit, 2 px.
        assert bandes(image, 120, 271, x=330) == [(c["paper"], 6), (c["surface"], 103), (c["t-f64"], 36), (c["paper"], 6)]
        assert [image.pixel(x, 200) for x in (347, 348, 349, 350)] == [c["surface"], c["t-f64"], c["t-f64"], c["paper"]]
        assert image.pixel(330, 126) == c["surface"]                                    # ouvert en haut : pas de trait

        # Le thermomètre, de la couleur écrite : sa boule (24 px), au-dessus son tube. Le long de son axe, sous l'arrondi du
        # haut : 82 px vides, puis plein jusqu'au bas de la boule. La rangée qui les sépare, sur l'arrondi de ce qui le
        # remplit, est lissée : selon le moteur de rendu — OpenGL, ou celui de SDL, sans carte graphique —, c'est la première
        # des pleines ou la dernière des vides.
        rouge = (0xC0, 0, 0)
        boule = [(k, n) for k, (couleur, n) in enumerate(bandes(image, 370, 460, y=262)) if couleur == rouge]
        assert len(boule) == 1 and 21 <= boule[0][1] <= 24, boule
        axe = 370 + sum(n for _, n in bandes(image, 370, 460, y=262)[:boule[0][0]]) + boule[0][1] // 2
        colonne = bandes(image, 128, 273, x=axe)
        vides = colonne[0][1]
        assert colonne[0][0] == c["surface"] and vides in (81, 82) and (vides == 82 or colonne[1][1] == 1) and colonne[-1][0] == rouge, colonne
        assert all(proche(couleur, rouge, 40) for couleur, _ in colonne[83 - vides:]), colonne
        haut = [image.pixel(axe, y) for y in (124, 125, 126)]
        assert haut[0] == c["paper"] and any(proche(couleur, rouge, 130) for couleur in haut[1:]), haut   # son trait : une rangée, ou deux à moitié
        assert compte(image, boites["thermo"], rouge) > 600

        # La barre debout : 14 px de large au milieu de ses 80 ; son trait, 82 px vides, son repère (2 px), puis pleine
        # jusqu'en bas — 55 px sur 138 ; le repère la dépasse de 3 px de chaque côté.
        assert bandes(image, 120, 260, x=520) == [(c["led-amber"], 1), (c["surface"], 82), (c["err"], 2), (c["led-amber"], 55)]
        assert bandes(image, 505, 535, y=203) == [(c["paper"], 6), (c["err"], 18), (c["paper"], 6)]
        assert bandes(image, 505, 535, y=150) == [(c["paper"], 8), (c["led-amber"], 1), (c["surface"], 12), (c["led-amber"], 1), (c["paper"], 8)]

        # La barre graduée : son trait, 119 px de la couleur de sa zone, le vide, son repère, le vide, son trait ; un trait
        # par division dessous, tous les 75 px — le dernier au ras de la barre.
        vert = (0x00, 0xAA, 0x77)
        assert bandes(image, 580, 880, y=226) == [(c["t-f64"], 1), (vert, 119), (c["surface"], 104), (c["err"], 2), (c["surface"], 73), (c["t-f64"], 1)]
        assert bandes(image, 575, 885, y=237) == [(c["paper"], 5), (c["slate"], 1), (c["paper"], 74), (c["slate"], 1), (c["paper"], 74), (c["slate"], 1), (c["paper"], 74), (c["slate"], 1),
                                                  (c["paper"], 74), (c["slate"], 1), (c["paper"], 4)]
        assert [image.pixel(804, y) == c["err"] for y in (217, 218, 235, 236)] == [False, True, True, False]

        # Le grand afficheur : ses chiffres, de la couleur nommée — celle du thème.
        assert compte(image, boites["chiffres"], c["t-i32"]) > 60 and compte(image, boites["chiffres"], c["t-f64"]) == 0
        assert compte(image, boites["petits"], c["t-f64"]) > 10


def bouton_rotatif(e):
    """Un bouton rotatif à sa taille d'office, pour les mesures d'un essai."""
    return {"w": 150, "h": 150, **e}


@a_l_ecran
def test_le_bouton_rotatif(tout, ecran, tmp_path):
    """Un bouton rotatif se règle comme dans la page. Un clic sur son échelle le mène là : en haut, au milieu de ses
    bornes ; il s'arrête au pas le plus proche. Rien ne se passe dans l'ouverture du bas, trop près de son centre, ni
    hors de son dessin. On le tourne en tirant autour de son centre, et la valeur est prise à chaque pas ; on ne saute pas
    d'un bout de l'échelle à l'autre par l'ouverture. Au clavier : les flèches d'un pas, Page précédente et Page suivante
    de dix, Début et Fin aux bornes. Avec « à la validation », rien n'est pris tant qu'on le tient : la valeur part au
    relâchement, une fois — et à chaque touche. Sans pas, une variable entière va d'unité en unité, un flottant par
    deux-centièmes de l'échelle, comptés en décimal. Son corps se teinte quand on le tient ; son arc se colore jusqu'à la
    valeur, de la couleur de son type, par-dessus ses zones."""
    molette = bouton_rotatif({"id": "molette", "kind": "knob", "var": "a_pct", "x": 40, "y": 100, "max": 100, "step": 10, "unit": "%"})
    lente = bouton_rotatif({"id": "lente", "kind": "knob", "var": "a_reel", "x": 240, "y": 100, "min": 0, "max": 10, "when": "commit", "digits": 2})
    crans = {"id": "crans", "kind": "knob", "var": "a_entier", "x": 440, "y": 100, "w": 300, "h": 280, "max": 20, "zones": [{"from": 15, "color": "red"}], "mark": 10}
    elements = [molette, lente, crans,
                {"id": "v_pct", "kind": "gauge", "var": "s_pct", "x": 40, "y": 300},
                {"id": "v_reel", "kind": "field", "var": "s_reel", "x": 240, "y": 300, "digits": 2},
                {"id": "v_entier", "kind": "big", "var": "s_entier", "x": 240, "y": 380}]
    p = joue(ecran, tmp_path, tout.exe, f"""
        voir:molette=40 %
        voir:v_entier=7
        attendre:150
        etat:depart
        capture:depart
        clic:{autour(molette, 0, 46)}
        voir:v_pct=50
        clic:{autour(molette, 96, 46)}
        voir:v_pct=90
        clic:{autour(molette, 180, 46)}
        clic:{autour(molette, 0, 2)}
        clic:{autour(molette, 90, 72)}
        attendre:150
        voir:v_pct=90
        appuyer:{autour(molette, -96, 46)}
        voir:v_pct=10
        survol:{autour(molette, -48, 46)}
        voir:v_pct=30
        survol:{autour(molette, 110, 46)}
        attendre:150
        voir:v_pct=30
        survol:{autour(molette, 24, 30)}
        voir:v_pct=60
        attendre:150
        etat:tenue
        capture:tenue
        lacher
        voir:#clavier=molette
        touche:Droite
        voir:v_pct=70
        touche:Haut
        voir:v_pct=80
        touche:Gauche
        voir:v_pct=70
        touche:Bas
        voir:v_pct=60
        touche:PagePréc
        voir:v_pct=100
        touche:PageSuiv
        voir:v_pct=0
        touche:Fin
        voir:v_pct=100
        touche:Début
        voir:v_pct=0
        appuyer:{autour(lente, 0, 46)}
        voir:lente~.
        attendre:200
        etat:lente
        voir:v_reel=2.50
        lacher
        voir:v_reel=5.00
        etat:lachee
        appuyer:{autour(lente, 0, 46)}
        attendre:150
        lacher
        touche:Début
        voir:v_reel=0.00
        touche:Droite
        voir:v_reel=0.05
        touche:Droite
        voir:v_reel=0.10
        touche:Droite
        voir:v_reel=0.15
        touche:PagePréc
        voir:v_reel=0.65
        clic:{autour(crans, 48, 46)}
        voir:v_entier=14
        touche:Haut
        voir:v_entier=15
        attendre:150
        etat:zone
        touche:Fin
        voir:v_entier=20
        touche:Droite
        attendre:150
        fermer
    """, vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    depart, tenue, lente_tenue, lachee, zone = (p.etat(nom) for nom in ("depart", "tenue", "lente", "lachee", "zone"))
    # Ce qui a été réglé, dans l'ordre : chaque pas de la molette ; le bouton lent une fois, au relâchement — rien quand on
    # le relâche où il était — ; puis ses touches, et le bouton à crans.
    lu = float(lachee["said"]["v_reel"])
    assert 4.9 <= lu <= 5.1 and round(lu * 20) == pytest.approx(lu * 20), lu
    assert p.reglages == ["taux = 50", "taux = 90", "taux = 10", "taux = 30", "taux = 60", "taux = 70", "taux = 80", "taux = 70", "taux = 60", "taux = 100", "taux = 0", "taux = 100",
                          "taux = 0", f"réel = {lu:g}", "réel = 0", "réel = 0.05", "réel = 0.1", "réel = 0.15", "réel = 0.65", "entier = 14", "entier = 15", "entier = 20",
                          "arrêter = true"], p.reglages
    assert depart["said"]["molette"] == "40 %" and depart["said"]["lente"] == "2.50" and depart["said"]["crans"] == "7"
    assert depart["items"]["molette"] == {"rect": [40, 100, 150, 150], "form": "knob"} and depart["zones"]["molette"] == [40, 120, 190, 250]
    assert "molette" in depart["stops"] and "molette/plus" not in depart["zones"]
    # Tenu, le bouton lent montre où on l'a mené, et l'afficheur d'en face n'a encore rien reçu.
    assert lente_tenue["said"]["lente"] == f"{lu:.2f}" and lente_tenue["said"]["v_reel"] == "2.50" and lente_tenue["scales"]["lente"]["part"] == pytest.approx(lu / 10)
    # L'échelle du bouton à crans : sa zone, son repère ; l'arc qu'il a parcouru garde la couleur de son type, même à 15,
    # dans la zone.
    rouge, entier = ("#%02x%02x%02x" % themes_de_l_editeur()[0][nom] for nom in ("err", "t-i32"))
    assert zone["scales"]["crans"]["zones"] == [[15, 20, rouge]] and zone["scales"]["crans"]["mark"] == 10 and zone["scales"]["crans"]["color"] == entier
    assert zone["scales"]["crans"]["part"] == 0.75 and depart["scales"]["crans"]["color"] == entier and depart["scales"]["crans"]["texts"] == ["0", "5", "10", "15", "20"]
    # Son dessin : le corps, très clair, puis plus soutenu quand on le tient ; l'arc, de la couleur de son type jusqu'à la
    # valeur (40 au départ, 60 quand on le tient), gris au-delà.
    c = themes_de_l_editeur()[0]
    image, prise = p.image("depart"), p.image("tenue")
    cx, cy, _ = centre_du_dessin(corps(molette), BOUTON)
    assert proche(image.pixel(int(cx), int(cy)), melange(c["t-f64"], c["surface"], 0.09)) and proche(prise.pixel(int(cx), int(cy)), melange(c["t-f64"], c["surface"], 0.22))
    assert [image.pixel(*point_du_dessin(molette, BOUTON, a, 46)) for a in (-72, 0, 72)] == [c["t-f64"], c["line"], c["line"]]
    assert [prise.pixel(*point_du_dessin(molette, BOUTON, a, 46)) for a in (-72, 0, 72)] == [c["t-f64"], c["t-f64"], c["line"]]


@a_l_ecran
def test_la_glissiere_debout(tout, ecran, tmp_path):
    """Une glissière debout (« dir » : « v ») monte : son bas est le minimum, sa valeur est écrite dessous. Sa piste a
    28 px de large au milieu de l'élément, et toute la hauteur que sa valeur lui laisse. Un clic la mène là, au pas le plus
    proche ; on la tire, et hors de sa piste elle s'arrête à sa borne. Au clavier, elle fait ce que fait la glissière d'une
    page — mesuré dans Chromium 159 — : les flèches vers le haut et vers la droite l'augmentent d'un pas, celles vers
    le bas et vers la gauche le diminuent, Page préc. et Page suiv. d'un dixième de son étendue, Début et Fin la mènent à
    ses bornes. Sa piste est pleine sous son bouton, de la couleur de son type, et vide au-dessus. Un nombre plus large que
    l'élément passe à la ligne avant son unité, comme dans la page, et la piste lui laisse ses deux lignes."""
    debout = {"id": "debout", "kind": "slider", "var": "a_pct", "x": 40, "y": 100, "dir": "v", "max": 100, "step": 10}
    etroite = {"id": "etroite", "kind": "slider", "var": "a_reel", "x": 300, "y": 100, "w": 44, "dir": "v", "min": 0, "max": 10, "digits": 2, "unit": "volts"}
    elements = [debout, etroite, {"id": "v_pct", "kind": "field", "var": "s_pct", "x": 200, "y": 100}]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:debout=40
        attendre:150
        etat:depart
        capture:depart
        clic:debout@0.5,0.5
        voir:v_pct=50
        clic:debout@0.5,0.06
        voir:v_pct=100
        clic:debout@0.5,0.25
        voir:v_pct=80
        clic:debout@0.5,0.93
        voir:v_pct=0
        appuyer:debout@0.5,0.75
        voir:v_pct=20
        survol:debout@0.5,0.4
        voir:v_pct=60
        survol:debout@3,-0.5
        voir:v_pct=100
        lacher
        voir:#clavier=debout
        touche:Bas
        voir:v_pct=90
        touche:Gauche
        voir:v_pct=80
        touche:Haut
        voir:v_pct=90
        touche:Droite
        voir:v_pct=100
        touche:PageSuiv
        voir:v_pct=90
        touche:Début
        voir:v_pct=0
        touche:PagePréc
        voir:v_pct=10
        touche:Fin
        voir:v_pct=100
        attendre:150
        fermer
    """, vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    assert p.reglages == ["taux = 50", "taux = 100", "taux = 80", "taux = 0", "taux = 20", "taux = 60", "taux = 100", "taux = 90", "taux = 80", "taux = 90", "taux = 100", "taux = 90", "taux = 0", "taux = 10", "taux = 100", "arrêter = true"], p.reglages
    etat, image = p.etat("depart"), p.image("depart")
    assert etat["items"]["debout"] == {"rect": [40, 100, 80, 180], "form": "slider"} and etat["zones"]["debout"] == [66, 120, 94, 261]
    assert etat["said"]["debout"] == "40" and "debout" in etat["stops"]
    # À 40, son bouton est à 202 px : la piste, 8 px de large, est pleine dessous et vide au-dessus ; le bouton, 16 px, la
    # dépasse. Le reste de la piste est sombre sous une couleur claire, comme dans un navigateur.
    c = themes_de_l_editeur()[0]
    reste = (0x3B,) * 3 if c["t-f64"][1] > 0x70 else (0xEF,) * 3
    assert [image.pixel(80, y) for y in (150, 202, 240)] == [reste, c["t-f64"], c["t-f64"]]
    assert [image.pixel(86, y) for y in (150, 202, 240)] == [c["paper"], c["t-f64"], c["paper"]]
    # Sa valeur, dessous : de l'encre, au milieu de l'élément — des chiffres fins, dont aucun point n'est tout à fait noir.
    assert compte(image, (60, 264, 40, 16), c["ink"], 60) > 6 and compte(image, (40, 120, 26, 140), c["ink"], 60) == 0
    # L'étroite, 44 px : « 2.50 volts » n'y tient pas sur une ligne. Son unité est dessous, et sa piste finit 15 px plus haut.
    assert etat["said"]["etroite"] == "2.50 volts" and etat["zones"]["etroite"] == [308, 120, 336, 246], (etat["said"]["etroite"], etat["zones"]["etroite"])
    assert compte(image, (300, 250, 44, 15), c["ink"], 60) > 6 and compte(image, (300, 265, 44, 15), c["ink"], 60) > 6


@a_l_ecran
def test_les_interrupteurs_et_le_bouton_lumineux(tout, ecran, tmp_path):
    """Un interrupteur à bascule, un interrupteur à levier et un bouton lumineux se règlent d'un clic, ou au clavier par
    Espace et Entrée : ils commutent à l'appui, et un bouton lumineux aussi, là où un bouton s'armerait — sauf si on lui
    règle une autre action. La bascule a deux moitiés, « O » et « I » : celle de son état est pleine, grise ou de la
    couleur de son type. Le levier pointe vers le bas, et vers le haut quand la valeur est vraie. Le bouton lumineux porte
    son nom, sans libellé au-dessus de lui ; allumé, il reste enfoncé et clair, sa lampe de la couleur qu'on lui nomme."""
    elements = [
        {"id": "bascule", "kind": "rocker", "var": "a_marche", "x": 40, "y": 100, "onText": "en marche", "offText": "à l'arrêt"},
        {"id": "levier", "kind": "toggle", "var": "a_option", "x": 240, "y": 100},
        {"id": "lumineux", "kind": "lit", "var": "a_tenu", "x": 440, "y": 100, "text": "Pompe", "color": "amber"},
        {"id": "arme", "kind": "lit", "var": "a_top", "x": 640, "y": 100, "w": 120, "action": "latch-release"},
        {"id": "v_marche", "kind": "led", "var": "s_marche", "x": 40, "y": 200},
        {"id": "v_option", "kind": "led", "var": "s_option", "x": 240, "y": 200},
        {"id": "v_tenu", "kind": "led", "var": "s_tenu", "x": 440, "y": 200},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:bascule=à l'arrêt
        voir:levier=vrai
        voir:lumineux=Pompe (éteint)
        voir:arme=impulsion (éteint)
        attendre:150
        etat:depart
        capture:depart
        clic:bascule
        voir:v_marche=vrai
        voir:bascule=en marche
        clic:levier
        voir:v_option=faux
        voir:levier=faux
        clic:lumineux
        voir:v_tenu=vrai
        voir:lumineux=Pompe (allumé)
        attendre:150
        etat:allume
        capture:allume
        touche:Espace
        voir:v_tenu=faux
        touche:Maj+Tab
        voir:#clavier=levier
        touche:Entrée
        voir:v_option=vrai
        touche:Maj+Tab
        voir:#clavier=bascule
        touche:Espace
        voir:v_marche=faux
        clic:arme
        attendre:150
        fermer
    """, vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    assert p.reglages == ["marche = true", "option = false", "maintien = true", "maintien = false", "option = true", "marche = false", "impulsion = true (armé)", "arrêter = true"], p.reglages
    depart, allume = p.etat("depart"), p.etat("allume")
    # Leur taille : 28 et 46 px sous leur nom ; un bouton lumineux, ses 32 px, sans nom au-dessus de lui.
    assert {nom: depart["items"][nom] for nom in ("bascule", "levier", "lumineux", "arme")} == {
        "bascule": {"rect": [40, 100, 150, 47.8], "form": "rocker"}, "levier": {"rect": [240, 100, 150, 65.8], "form": "toggle"},
        "lumineux": {"rect": [440, 100, 150, 32], "form": "lit"}, "arme": {"rect": [640, 100, 120, 32], "form": "lit"}}
    assert depart["zones"]["bascule"] == [40, 120, 98, 148] and depart["zones"]["levier"] == [240, 120, 266, 166]
    assert [x for x in depart["stops"] if x in ("bascule", "levier", "lumineux", "arme")] == ["bascule", "levier", "lumineux", "arme"]
    c = themes_de_l_editeur()[0]
    avant, apres = p.image("depart"), p.image("allume")
    teinte = melange(c["t-bool"], c["surface"], 0.22)
    # La bascule : à l'arrêt, sa moitié « O » est grise, un trait la sépare de l'autre ; en marche, sa moitié « I » est pleine.
    assert [avant.pixel(x, 124) for x in (44, 68, 69, 72)] == [c["panel-2"], c["t-bool"], c["t-bool"], c["surface"]]
    assert [apres.pixel(x, 124) for x in (44, 68, 69, 72)] == [c["surface"], c["t-bool"], c["t-bool"], c["t-bool"]]
    # Le levier : vrai au départ, sa boule est en haut, de la couleur de son type, sur un boîtier teinté ; puis en bas, grise.
    assert avant.pixel(253, 129) == c["t-bool"] and proche(avant.pixel(253, 157), teinte) and avant.pixel(253, 143) == c["t-bool"]
    assert apres.pixel(253, 129) == c["surface"] and apres.pixel(253, 157) == c["slate-2"] and apres.pixel(253, 143) == c["slate-2"]
    # Le bouton lumineux : clair, son ombre dessous, sa lampe éteinte ; allumé, enfoncé de 3 px, toujours clair, sa lampe
    # orange.
    clair = melange(c["t-bool"], c["surface"], 0.09)
    assert proche(avant.pixel(444, 104), clair) and avant.pixel(444, 133) == c["t-bool"] and avant.pixel(444, 100) == c["t-bool"]
    assert apres.pixel(444, 101) == c["paper"] and proche(apres.pixel(444, 107), clair) and apres.pixel(444, 103) == c["t-bool"]
    lampe = [n for couleur, n in bandes(avant, 440, 590, y=116) if couleur == c["led-off"]]
    allumee = [n for couleur, n in bandes(apres, 440, 590, y=119) if couleur == c["led-amber"]]
    assert len(lampe) == 1 and 9 <= lampe[0] <= 12 and len(allumee) == 1 and 9 <= allumee[0] <= 12, (lampe, allumee)
    assert compte(apres, (440, 100, 150, 35), c["led-off"]) == 0 and allume["said"]["lumineux"] == "Pompe (allumé)"


# Un jeu de couleurs, réparti sur une échelle de 0 à 100 où la valeur — 40 — passe deux de ses seuils.
JEU = [{"from": 0, "color": "green"}, {"from": 20, "color": "amber"}, {"from": 30, "color": "red"}]


@a_l_ecran
def test_la_hauteur_reglee_est_celle_du_dessin(tout, ecran, tmp_path):
    """La hauteur qu'on règle à un élément est celle de ce qu'il dessine, aux mesures de la page (web/style.css, « La
    hauteur réglée »). Couchée, une barre s'épaissit : 90 px, moins son nom et les 17 px de son échelle ; debout, son
    épaisseur est ce que sa largeur a de plus que 66 px. Un bouton remplit la sienne, moins les 3 px de son ombre, et se
    clique partout ; la case d'un champ aussi, ses deux pas se la partagent. Un voyant, une case, un interrupteur
    grandissent en gardant leur forme ; la place du texte qui dit leur état borne leur largeur. Un thermomètre grossit, sa
    boule avec lui. Un grand afficheur a des chiffres plus hauts. Une glissière couchée garde son dessin."""
    elements = [
        {"id": "epaisse", "kind": "bar", "var": "s_pct", "x": 20, "y": 100, "w": 200, "h": 90, "scale": True, "readout": False},
        {"id": "nue", "kind": "bar", "var": "s_pct", "x": 240, "y": 100, "w": 200, "h": 60, "hideLabel": True, "readout": False},
        {"id": "debout", "kind": "bar", "var": "s_pct", "x": 460, "y": 100, "w": 140, "h": 180, "dir": "v", "readout": False, "hideLabel": True},
        {"id": "fin", "kind": "thermo", "var": "s_pct", "x": 620, "y": 100, "w": 90, "h": 200, "scale": False, "readout": False, "hideLabel": True},
        {"id": "gros", "kind": "thermo", "var": "s_pct", "x": 720, "y": 100, "w": 114, "h": 220, "scale": False, "readout": False, "hideLabel": True},
        {"id": "bouton", "kind": "button", "var": "a_top", "x": 20, "y": 320, "w": 150, "h": 70, "text": "Top"},
        {"id": "carre", "kind": "led", "var": "s_option", "x": 190, "y": 320, "w": 150, "h": 90, "shape": "square", "hideText": True},
        {"id": "bascule", "kind": "rocker", "var": "a_marche", "x": 360, "y": 320, "w": 150, "h": 80},
        {"id": "case", "kind": "check", "var": "a_option", "x": 530, "y": 320, "w": 60, "h": 100},
        {"id": "champ", "kind": "field", "var": "a_reel", "x": 610, "y": 320, "w": 150, "h": 80},
        {"id": "chiffres", "kind": "big", "var": "s_entier", "x": 20, "y": 430, "w": 300, "h": 110},
        {"id": "glissiere", "kind": "slider", "var": "a_pct", "x": 340, "y": 430, "w": 200, "h": 90},
        {"id": "sienne", "kind": "slider", "var": "a_pct", "x": 560, "y": 430, "w": 200},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:case=vrai
        attendre:150
        etat:depart
        capture:depart
        clic:bouton@0.5,0.9
        attendre:100
        clic:case@0.9,0.9
        voir:case=faux
        clic:champ/plus@0.5,0.05
        voir:champ=3.5
        clic:champ/moins@0.5,0.95
        voir:champ=2.5
        fermer
    """, vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    assert p.reglages[:4] == ["impulsion = true (armé)", "option = false", "réel = 3.5", "réel = 2.5"], p.reglages
    etat, image, c = p.etat("depart"), p.image("depart"), themes_de_l_editeur()[0]
    assert {e["id"]: etat["items"][e["id"]]["rect"][2:] for e in elements if "h" in e} == {e["id"]: [e["w"], e["h"]] for e in elements if "h" in e}
    # Les barres : l'épaisse, 53,2 px ; la nue, 60 ; debout, 74, au milieu de ses 140.
    assert bandes(image, 118, 180, x=30) == [(c["paper"], 2), (c["t-f64"], 53), (c["paper"], 7)]
    assert bandes(image, 95, 165, x=250) == [(c["paper"], 5), (c["t-f64"], 60), (c["paper"], 5)]
    assert bandes(image, 460, 600, y=250) == [(c["paper"], 33), (c["t-f64"], 74), (c["paper"], 33)]
    # Les thermomètres : la boule du gros a 48 px, celle de l'autre 24.
    boules = [max(n for couleur, n in bandes(image, x, x + 114, y=y) if couleur == c["t-f64"]) for x, y in ((610, 288), (720, 296))]
    assert 22 <= boules[0] <= 24 and 46 <= boules[1] <= 48, boules
    # Le bouton : 67 px, puis son ombre, qui se clique aussi ; le voyant carré, 70 px de côté.
    assert etat["zones"]["bouton"] == [20, 320, 170, 390], etat["zones"]["bouton"]
    assert [image.pixel(24, y) for y in (386, 389, 390)] == [c["t-bool"], c["t-bool"], c["paper"]]
    carre = [n for couleur, n in bandes(image, 185, 345, y=375) if couleur == c["paper"]]
    assert carre == [5, 85], bandes(image, 185, 345, y=375)
    # La bascule : 58 sur 28, à l'échelle que « vrai » et « faux » lui laissent, 32 px sur 150 ; la case : la moitié de 60.
    x0, y0, x1, y1 = etat["zones"]["bascule"]
    assert x1 - x0 == 118 and (y1 - y0) in (56, 57) and etat["zones"]["case"][2] - etat["zones"]["case"][0] == 30, etat["zones"]
    assert etat["zones"]["champ/plus"][1] <= 341 and etat["zones"]["champ/moins"][3] >= 399, etat["zones"]
    # Le grand afficheur : 7, haut de 70 px de corps au lieu de 40 — sept dixièmes en sont le chiffre.
    lignes = [y for y in range(450, 540) if any(proche(image.pixel(x, y), c["t-i32"], 40) for x in range(100, 240))]
    assert 46 <= len(lignes) <= 56, len(lignes)
    # Les deux glissières : le même dessin, au milieu de ce que la hauteur réglée lui laisse, 21 px plus bas, comme dans la
    # page. Sauf le bord du curseur, un rond lissé qui ne tombe pas au même endroit d'un pixel.
    assert all(image.pixel(340 + x, y + 21) == image.pixel(560 + x, y) for x in [*range(0, 50), *range(70, 200)] for y in range(450, 480))
    # Les autres : un bouton lumineux, son ombre comprise ; un levier, sa boule agrandie avec lui ; une case, sa coche aussi ;
    # la boîte d'un afficheur, d'une liste, d'un texte.
    autres = [
        {"id": "lumineux", "kind": "lit", "var": "a_marche", "x": 20, "y": 100, "w": 150, "h": 70},
        {"id": "levier", "kind": "toggle", "var": "a_option", "x": 190, "y": 100, "w": 90, "h": 110, "hideText": True},
        {"id": "coche", "kind": "check", "var": "a_option", "x": 300, "y": 100, "w": 90, "h": 90, "hideText": True},
        {"id": "montre", "kind": "field", "var": "s_entier", "x": 410, "y": 100, "w": 150, "h": 80},
        {"id": "liste", "kind": "select", "var": "a_couleur", "x": 580, "y": 100, "w": 150, "h": 80},
        {"id": "ecrit", "kind": "text", "var": "a_mot", "x": 750, "y": 100, "w": 140, "h": 80},
    ]
    p = joue(ecran, tmp_path, tout.exe, "voir:coche=vrai\nattendre:150\netat:vu\ncapture:vu\nfermer", vue=vue_de(tout, autres))
    assert p.code == 0, p.erreurs
    etat, image = p.etat("vu"), p.image("vu")
    zones = {k: [round(n) for n in etat["zones"][k]] for k in ("lumineux", "levier", "coche", "liste", "ecrit")}
    assert zones == {"lumineux": [20, 100, 170, 170], "levier": [190, 120, 241, 210], "coche": [300, 120, 370, 190], "liste": [580, 120, 730, 180], "ecrit": [750, 120, 890, 180]}, zones
    assert image.pixel(215, 127) == c["t-bool"] and image.pixel(330, 168) == c["t-bool"]
    assert compte(image, (410, 176, 150, 5), c["t-i32"]) > 40


@a_l_ecran
def test_ce_que_les_zones_peignent_et_le_couvercle(tout, ecran, tmp_path):
    """« Remplissage », dans les deux thèmes : la couleur de la zone où est la valeur, d'un bout à l'autre ; chaque zone à
    sa place ; ou leur dégradé, couché comme debout, et la couleur de l'élément sous la première. Un bout arrondi reste
    arrondi. La boule d'un thermomètre a la couleur du bas de son échelle. Le couvercle d'un réservoir, plat ou en dôme,
    se pose au-dessus de sa cuve, 10 et 16 px plus bas que celle d'un réservoir ouvert."""
    commun = {"var": "s_pct", "readout": False, "hideLabel": True}
    elements = [
        {"id": "valeur", "kind": "bar", "x": 20, "y": 100, "w": 202, "h": 30, "zones": JEU, **commun},
        {"id": "zones", "kind": "bar", "x": 240, "y": 100, "w": 202, "h": 30, "zones": JEU, "paint": "zones", **commun},
        {"id": "degrade", "kind": "bar", "x": 460, "y": 100, "w": 202, "h": 30, "zones": JEU[1:], "paint": "blend", **commun},
        {"id": "rond", "kind": "bar", "x": 680, "y": 100, "w": 202, "h": 30, "zones": JEU, "paint": "zones", "radius": 15, **commun},
        {"id": "debout", "kind": "bar", "x": 20, "y": 150, "w": 120, "h": 202, "dir": "v", "zones": JEU, "paint": "zones", **commun},
        {"id": "monte", "kind": "bar", "x": 160, "y": 150, "w": 120, "h": 202, "dir": "v", "zones": JEU, "paint": "blend", **commun},
        {"id": "thermo", "kind": "thermo", "x": 300, "y": 150, "w": 90, "h": 200, "scale": False, "zones": JEU, "paint": "zones", **commun},
        {"id": "ouverte", "kind": "tank", "x": 420, "y": 150, "w": 100, "h": 200, "scale": False, **commun},
        {"id": "plate", "kind": "tank", "x": 540, "y": 150, "w": 100, "h": 200, "scale": False, "lid": "flat", **commun},
        {"id": "dome", "kind": "tank", "x": 660, "y": 150, "w": 100, "h": 200, "scale": False, "lid": "dome", **commun},
    ]
    for nom, c, env in zip(("clair", "sombre"), themes_de_l_editeur(), ({}, {"FILAIRE_BUREAU_THEME": "dark"})):
        p = joue(ecran, tmp_path / nom, tout.exe, "voir:v_taux=40\nattendre:150\netat:vu\ncapture:vu\nfermer", env=env, vue=vue_de(tout, elements + [
            {"id": "v_taux", "kind": "field", "var": "s_pct", "x": 780, "y": 300, "w": 100}]))
        assert p.code == 0, p.erreurs
        image, bord, vide = p.image("vu"), (c["t-f64"], 1), c["surface"]
        # Couchées, 200 px d'échelle entre leurs traits : la valeur en remplit 80.
        assert bandes(image, 20, 222, y=115) == [bord, (c["err"], 80), (vide, 120), bord]
        assert bandes(image, 240, 442, y=115) == [bord, (c["t-bool"], 40), (c["led-amber"], 20), (c["err"], 20), (vide, 120), bord]
        # Fondue : à un quart, la moitié du chemin de la couleur de l'élément à l'orange ; puis de l'orange au rouge, qui dure.
        assert proche(image.pixel(461 + 20, 115), melange(c["t-f64"], c["led-amber"], 0.5), 4) and proche(image.pixel(461 + 50, 115), melange(c["led-amber"], c["err"], 0.5), 6)
        assert image.pixel(461 + 70, 115) == c["err"] and bandes(image, 461 + 80, 662, y=115) == [(vide, 120), bord]
        # Arrondie : son coin est au papier, ses zones sont à la même place que sans arrondi.
        assert image.pixel(681, 101) == c["paper"] and [image.pixel(681 + x, 115) for x in (6, 30, 50, 70, 90)] == [c["t-bool"], c["t-bool"], c["led-amber"], c["err"], vide]
        # Debout : la même échelle, du bas vers le haut.
        assert bandes(image, 150, 352, x=80) == [bord, (vide, 120), (c["err"], 20), (c["led-amber"], 20), (c["t-bool"], 40), bord]
        assert proche(image.pixel(220, 351 - 20), melange(c["t-bool"], c["led-amber"], 0.5), 4) and image.pixel(220, 351 - 75) == c["err"]
        assert image.pixel(345, 338) == c["t-bool"], image.pixel(345, 338)                                    # la boule : le vert du bas
        # Les cuves : le bas ne bouge pas, le haut descend sous le couvercle, que rien ne remplit.
        plein = c["t-f64"]
        for x, haut in ((420, 0), (540, 10), (660, 16)):
            colonne = bandes(image, 150 + haut, 350, x=x + 20)
            niveau = round((200 - haut - 2) * 0.4)
            assert colonne[0][0] == vide and colonne[-1] == (plein, colonne[-1][1]) and abs(colonne[-1][1] - 2 - niveau) <= 1 and len(colonne) == 2, (x, colonne)
        assert bandes(image, 150, 160, x=560) == [(c["paper"], 5), (plein, 5)] and bandes(image, 150, 160, x=590) == [(plein, 2), (c["paper"], 3), (plein, 5)]
        assert image.pixel(710, 150) == plein and [image.pixel(710, y) for y in (154, 160, 165)] == [vide, vide, plein] and image.pixel(662, 152) == c["paper"]


@a_l_ecran
def test_un_programme_a_cadrans(poste, ecran, tmp_path):
    """Un programme que l'outil compile, et dont la vue de bureau a les formes du 28 décembre et les réglages qu'une barre
    et une glissière ont appris avec elles : la vérification n'en dit plus rien, vue.json ne nomme plus de remplaçante, et
    la fenêtre les dessine — un bouton rotatif, un cadran, un réservoir, un thermomètre, un grand afficheur, une bascule, un
    levier, un bouton lumineux, qui commute à l'appui ; une barre debout, graduée, colorée, à repère ; une glissière
    debout. Ce que le designer a appris en même temps à des formes plus anciennes y est aussi : un voyant carré, un voyant
    de la couleur qu'on lui écrit, un texte d'une des quatre couleurs qui ont un nom, que chaque thème teint à sa façon."""
    molette = bouton_rotatif({"id": "molette", "kind": "knob", "var": "a_pct", "x": 20, "y": 50, "min": 0, "max": 100, "step": 10})
    elements = [
        {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Cadrans et niveaux", "size": 20, "color": "blue"},
        molette,
        {"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 190, "y": 50, "max": 100, "zones": [{"from": 80, "color": "red"}]},
        {"id": "cuve", "kind": "tank", "var": "s_reel", "x": 410, "y": 50, "min": 0, "max": 10},
        {"id": "thermo", "kind": "thermo", "var": "s_entier", "x": 540, "y": 50, "max": 20},
        {"id": "niveau", "kind": "bar", "var": "tours", "x": 650, "y": 50, "dir": "v", "color": "amber", "readout": False, "scale": True, "ticks": 5, "max": 100000,
         "zones": [{"from": 80000, "color": "red"}], "mark": 50000},
        {"id": "debout", "kind": "slider", "var": "a_reel", "x": 750, "y": 50, "dir": "v", "min": 0, "max": 10},
        {"id": "chiffres", "kind": "big", "var": "s_entier", "x": 20, "y": 260, "w": 160},
        {"id": "bascule", "kind": "rocker", "var": "a_marche", "x": 200, "y": 260},
        {"id": "levier", "kind": "toggle", "var": "a_tenu", "x": 370, "y": 260},
        {"id": "lumineux", "kind": "lit", "var": "a_option", "x": 540, "y": 270, "text": "Option"},
        {"id": "carre", "kind": "led", "var": "s_marche", "x": 20, "y": 340, "shape": "square", "color": "#c00000"},
        {"id": "seuil", "kind": "bar", "var": "s_pct", "x": 200, "y": 340, "mark": 8},
        {"id": "rond", "kind": "led", "var": "s_marche", "x": 430, "y": 340, "color": "#0a7"},
        {"id": "arreter", "kind": "button", "var": "arreter", "x": 700, "y": 340, "w": 120, "text": "Arrêter"},
    ]
    modele = {"format": 4, "window": {"title": "Cadrans", "w": 860, "h": 400, "stop": "arreter", "kind": "desktop"}, "items": elements}
    d = vue(projet(str(tmp_path), {"Main": diagramme_de_tout()}, types=TYPES, nom="Cadrans"), modele, {})
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    assert all("fallback" not in x and "action" not in x for x in vue_json(d)["items"])
    # La même vue dans la fenêtre du navigateur : rien ne s'y dit non plus.
    assert verifie(vue(projet(str(tmp_path / "web"), {"Main": diagramme_de_tout()}, types=TYPES, nom="CadransWeb"), {**modele, "window": {"w": 860, "h": 400}}, {})) == (0, [], [])
    script = f"""
        voir:chiffres=7
        voir:cadran=40
        voir:cuve=2.5
        voir:carre=faux
        voir:lumineux=Option (allumé)
        attendre:150
        etat:depart
        capture:depart
        clic:bascule
        voir:carre=vrai
        voir:rond=vrai
        attendre:150
        capture:marche
        clic:lumineux
        voir:lumineux=Option (éteint)
        clic:levier
        voir:levier=vrai
        clic:{autour(molette, 0, 46)}
        voir:cadran=50
        clic:debout@0.5,0.06
        voir:cuve=10
        fermer
    """
    p = joue(ecran, tmp_path / "clair", exe, script)
    assert p.code == 0 and p.reglages == ["marche = true", "option = false", "maintien = true", "taux = 50", "réel = 10", "arrêter = true"], (p.reglages, p.erreurs)
    etat, depart, marche = p.etat("depart"), p.image("depart"), p.image("marche")
    assert {nom: x["form"] for nom, x in etat["items"].items()} == {"titre": "label", "molette": "knob", "cadran": "gauge", "cuve": "tank", "thermo": "thermo", "niveau": "bar",
                                                                    "debout": "slider", "chiffres": "big", "bascule": "rocker", "levier": "toggle", "lumineux": "lit", "carre": "led",
                                                                    "seuil": "bar", "rond": "led", "arreter": "button"}
    assert etat["scales"]["niveau"]["texts"] == ["0", "20000", "40000", "60000", "80000", "100000"] and etat["scales"]["niveau"]["mark"] == 50000 and etat["scales"]["seuil"]["mark"] == 8
    assert sorted(etat["scales"]) == ["cadran", "cuve", "molette", "niveau", "seuil", "thermo"]
    clair, sombre = themes_de_l_editeur()
    # Le voyant carré : vingt pixels de côté, un trait d'encre, un anneau de trois pixels du fond, et douze pixels de côté
    # éteints, puis de la couleur écrite. Le voyant rond, à la sienne : « #0a7 » se lit « #00aa77 ».
    carre = etat["items"]["carre"]["rect"]
    assert compte(depart, carre, clair["led-off"]) == 144 and compte(marche, carre, clair["led-off"]) == 0
    x, y, largeur, hauteur = (int(v) for v in carre)
    rouges = [(i, j) for j in range(y, y + hauteur) for i in range(x, x + largeur) if marche.pixel(i, j) == (0xC0, 0, 0)]
    gauche, haut = min(i for i, _ in rouges), min(j for _, j in rouges)
    assert len(rouges) == 144 and (max(i for i, _ in rouges), max(j for _, j in rouges)) == (gauche + 11, haut + 11)
    coins = [(gauche - 4, haut - 4), (gauche + 15, haut - 4), (gauche - 4, haut + 15), (gauche + 15, haut + 15)]
    assert [marche.pixel(i, j) for i, j in coins] == [clair["ink"]] * 4 and marche.pixel(gauche - 2, haut - 2) == clair["surface"]
    rond = etat["items"]["rond"]["rect"]
    assert compte(depart, rond, clair["led-off"]) > 60 and compte(marche, rond, (0x00, 0xAA, 0x77)) > 60 and compte(marche, rond, clair["led-off"]) == 0
    # Le titre : le bleu du thème, clair puis sombre.
    titre = etat["items"]["titre"]["rect"]
    assert compte(depart, titre, clair["t-i32"]) > 40 and compte(depart, titre, clair["ink"]) == 0
    nuit = joue(ecran, tmp_path / "sombre", exe, "voir:chiffres=7\nattendre:150\netat:depart\ncapture:depart\nfermer", env={"FILAIRE_BUREAU_THEME": "dark"})
    assert nuit.code == 0 and compte(nuit.image("depart"), titre, sombre["t-i32"]) > 40 and compte(nuit.image("depart"), titre, clair["t-i32"]) == 0


TABLEAU = os.path.join(ROOT, "examples", "DemoTableauDeBord")


def tableau_de_bureau(dossier):
    """DemoTableauDeBord, copié dans ce dossier, sa fenêtre réglée « de bureau » — rien d'autre n'y change. Rend le projet."""
    d = os.path.join(str(dossier), "DemoTableauDeBord")
    shutil.copytree(TABLEAU, d)
    modele = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
    modele["window"]["kind"] = "desktop"
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), "w", encoding="utf-8") as f:
        json.dump(modele, f, ensure_ascii=False, indent=2)
    return d


@a_l_ecran
def test_le_tableau_de_bord_dans_une_fenetre_de_bureau(poste, ecran, tmp_path):
    """DemoTableauDeBord, l'exemple des cadrans, dont on règle la fenêtre « de bureau » sans rien y changer d'autre. Le
    projet se vérifie sans une remarque et se compile ; sa fenêtre, sombre comme la vue le demande, dessine chacune de ses
    formes : le cadran, les grands afficheurs, la barre à seuil, le réservoir, le bouton rotatif, le bouton lumineux, la
    bascule, le voyant carré. Le programme y vit comme dans un navigateur : le régime rejoint la consigne ; à fond — Fin,
    au clavier, sur le bouton rotatif —, la température passe le seuil et le voyant s'allume ; le ventilateur la fait
    retomber ; le moteur coupé ralentit ; « Faire le plein » remplit le réservoir ; « Arrêter » finit la boucle, et la
    fenêtre se ferme avec le programme."""
    d = tableau_de_bureau(tmp_path)
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    v = vue_json(d)
    assert (v["title"], v["w"], v["h"], v["theme"], v["stop"], v["desktop"], v["drawn"], v["own"]) == ("Tableau de bord", 1000, 520, "dark", "v5", True, True, [])
    assert all("fallback" not in x for x in v["items"])
    p = joue(ecran, tmp_path / "joue", exe, """
        voir:regime=30.0 RPS
        voir:surchauffe=non
        attendre:150
        etat:croisiere
        capture:croisiere
        touche:Tab
        voir:#clavier=consigne
        touche:Fin
        voir:consigne=55.0 RPS
        voir:surchauffe=oui
        etat:chaud
        clic:ventilateur
        voir:ventilateur=tourne
        voir:surchauffe=non
        clic:marche
        voir:marche=Marche (éteint)
        voir:regime=0.0 RPS
        etat:coupe
        clic:plein
        voir:niveau=100 %
        clic:arreter
    """)
    assert p.code == 0 and p.manques == [], p.erreurs
    assert p.reglages == ["consigne = 55", "ventilateur = true", "marche = false", "plein = true (armé)", "arrêter = true (armé)"], p.reglages
    croisiere, chaud, coupe = (p.etat(nom) for nom in ("croisiere", "chaud", "coupe"))
    assert (croisiere["title"], croisiere["window"]["w"], croisiere["window"]["h"], croisiere["scale"]) == ("Tableau de bord", 1000, 520, 1)
    assert {nom: x["form"] for nom, x in croisiere["items"].items()} == {
        "titre": "label", "carte1": "frame", "regime": "gauge", "carte2": "frame", "vitesse": "big", "carte3": "frame", "temperature": "big", "seuil": "bar", "carte4": "frame",
        "niveau": "tank", "carte5": "frame", "consigne": "knob", "marche": "lit", "plein": "button", "ventilateur": "rocker", "surchauffe": "led", "arreter": "button"}
    # Chacun à la place et à la taille que la vue lui donne : un libellé caché ne prend pas de place.
    assert [croisiere["items"][nom]["rect"] for nom in ("regime", "niveau", "consigne", "seuil")] == [[40, 80, 240, 230], [840, 80, 110, 230], [40, 360, 150, 130], [550, 240, 230, 31]]
    dit = croisiere["said"]
    nombre = lambda texte, unite: float(re.fullmatch(r"(-?[\d.]+)" + re.escape(unite), texte).group(1))
    assert (dit["consigne"], dit["marche"], dit["ventilateur"], dit["surchauffe"]) == ("30.0 RPS", "Marche (allumé)", "à l'arrêt", "non")
    assert abs(nombre(dit["vitesse"], " m/s") - 30 * 0.478) <= 0.11 and 20 < nombre(dit["temperature"], " °C") < 95 and 90 < nombre(dit["niveau"], " %") <= 100
    # Les échelles : la zone rouge du cadran, le seuil de la barre et ses deux graduations, les deux zones du réservoir.
    _, sombre = themes_de_l_editeur()
    rouge, bleu, vert, orange = ("#%02x%02x%02x" % sombre[nom] for nom in ("err", "t-i32", "t-bool", "led-amber"))
    echelles = croisiere["scales"]
    assert sorted(echelles) == ["consigne", "niveau", "regime", "seuil"]
    assert (echelles["regime"]["from"], echelles["regime"]["to"], echelles["regime"]["zones"], echelles["regime"]["color"]) == (0, 55, [[45, 55, rouge]], vert)
    assert (echelles["seuil"]["texts"], echelles["seuil"]["mark"], echelles["seuil"]["zones"], echelles["seuil"]["color"]) == (["0", "120"], 95, [[95, 120, rouge]], orange)
    assert (echelles["niveau"]["zones"], echelles["niveau"]["color"]) == ([[0, 20, rouge], [20, 100, bleu]], bleu)
    assert echelles["regime"]["part"] == pytest.approx(30 / 55, abs=0.002) and echelles["consigne"]["part"] == pytest.approx(30 / 55)
    # À fond : la température a passé le seuil, la barre a pris la couleur de sa zone.
    assert nombre(chaud["said"]["temperature"], " °C") > 95 and chaud["scales"]["seuil"]["color"] == rouge and chaud["said"]["consigne"] == "55.0 RPS"
    assert coupe["said"]["marche"] == "Marche (éteint)" and nombre(coupe["said"]["niveau"], " %") < 100
    # La vue est sombre : son fond, le cadran de la couleur qu'on lui nomme — le vert du thème sombre —, et pas un pixel
    # des couleurs du thème clair là où elles diffèrent.
    image = p.image("croisiere")
    clair = themes_de_l_editeur()[0]
    assert image.pixel(5, 5) == sombre["paper"] and clair["paper"] != sombre["paper"]
    assert compte(image, (40, 80, 240, 230), sombre["t-bool"]) > 400 and compte(image, (40, 80, 240, 230), sombre["err"]) > 100
    assert compte(image, (0, 0, 1000, 520), clair["paper"]) == 0


# Les polices que la fenêtre cherche sous Linux, dans l'ordre (resources/desktop_transport.cpp) : la demi-grasse des libellés,
# puis la grasse des grands nombres.
DEMI_GRASSES = ["/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
GRASSES = ["/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]


@a_l_ecran
def test_les_grands_nombres_sont_en_gras(tout, ecran, tmp_path):
    """Le nombre d'un grand afficheur et celui d'un cadran sont en gras dans la page (font-weight : 700), plus gras que les
    libellés (600) : la fenêtre charge pour eux la police grasse du poste, à côté de la demi-grasse. Sans elle — ou quand
    un essai impose la demi-grasse —, la demi-grasse en tient lieu : les libellés ne changent pas d'un point, les grands
    nombres maigrissent."""
    elements = [{"id": "grand", "kind": "big", "var": "s_pct", "x": 40, "y": 100, "w": 200},
                {"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 300, "y": 100, "max": 100}]
    scenario = "voir:grand=40\nattendre:150\netat:vu\ncapture:vu\nfermer"
    demi = next((p for p in DEMI_GRASSES if os.path.exists(p)), None)
    grasse = next((p for p in GRASSES if os.path.exists(p)), None)
    libre = joue(ecran, tmp_path / "libre", tout.exe, scenario, vue=vue_de(tout, elements))
    assert libre.code == 0, libre.erreurs
    faces = libre.etat("vu")["faces"]
    assert faces["bold"] == os.path.basename(demi or "") and faces["heavy"] == os.path.basename(grasse or demi or ""), faces
    if not demi or not grasse or demi == grasse:
        pytest.skip("ce poste n'a pas une police grasse et une demi-grasse à distinguer")
    imposee = joue(ecran, tmp_path / "imposee", tout.exe, scenario, vue=vue_de(tout, elements), env={"FILAIRE_BUREAU_POLICE_GRAS": demi})
    assert imposee.code == 0, imposee.erreurs
    assert imposee.etat("vu")["faces"] == dict(faces, heavy=faces["bold"]), imposee.etat("vu")["faces"]
    papier = themes_de_l_editeur()[0]["paper"]
    grasses, maigres = libre.image("vu"), imposee.image("vu")

    def points(image, boite):
        return [(x, y, image.pixel(x, y)) for x in range(boite[0], boite[0] + boite[2]) for y in range(boite[1], boite[1] + boite[3]) if image.pixel(x, y) != papier]

    def encre(image, boite):
        """Ce que les lettres ôtent de clarté au papier : un point à moitié couvert y compte pour moitié."""
        return sum(sum(papier) - sum(couleur) for _, _, couleur in points(image, boite)) / sum(papier)

    # Les deux libellés, demi-gras des deux côtés : les mêmes points. Le nombre du grand afficheur, sous son libellé, et celui
    # du cadran, sous son centre : plus d'encre en gras. De l'encre, pas des points : sans carte graphique, les lettres
    # tombent un demi-point ailleurs, et le compte des points touchés n'y dit plus rien.
    for libelle in ((40, 100, 200, 17), (300, 100, 200, 17)):
        assert points(grasses, libelle) == points(maigres, libelle) and len(points(grasses, libelle)) > 20, libelle
    for nombre in ((40, 120, 200, 44), (370, 228, 60, 28)):
        assert encre(grasses, nombre) > 1.08 * encre(maigres, nombre) > 100, (nombre, encre(grasses, nombre), encre(maigres, nombre))


@a_l_ecran
def test_un_texte_coupe_sans_police_du_systeme(tout, ecran, tmp_path):
    """Un texte trop long pour sa place est coupé, trois points à la fin : le caractère « … » — ou trois points, là où la
    police ne l'a pas. C'est le cas de la police incluse de Dear ImGui, que la fenêtre prend sur un poste qui n'a aucune de
    celles qu'elle cherche (« aucune », dans les variables d'environnement qui nomment une police, pour l'essayer ici) :
    « … » s'y dessinerait « ? ». La vue s'y joue comme ailleurs."""
    sans = {"FILAIRE_BUREAU_POLICE": "aucune", "FILAIRE_BUREAU_POLICE_GRAS": "aucune", "FILAIRE_BUREAU_POLICE_FIXE": "aucune"}
    scenario = "voir:v_entier=7\nclic:marche\nvoir:v_marche=en marche\nattendre:100\netat:vu\nfermer"
    avec = joue(ecran, tmp_path / "avec", tout.exe, scenario)
    seule = joue(ecran, tmp_path / "sans", tout.exe, scenario, env=sans)
    assert avec.code == 0 and seule.code == 0, (avec.erreurs, seule.erreurs)
    # Ce que montrent les deux fenêtres est le même, sauf le compte des tours du diagramme, qui dépend de l'instant.
    dits = [{cle: dit for cle, dit in p.etat("vu")["said"].items() if cle != "tours"} for p in (avec, seule)]
    assert seule.etat("vu")["dots"] == "..." and dits[0] == dits[1] and len(dits[0]) > 30 and seule.reglages == avec.reglages == ["marche = true", "arrêter = true"]
    assert seule.etat("vu")["faces"] == {"regular": "", "bold": "", "heavy": "", "mono": ""}, seule.etat("vu")["faces"]
    if avec.etat("vu")["dots"] != "…":
        pytest.skip("ce poste n'a aucune des polices que la fenêtre cherche : elle y prend déjà la police incluse")


# ----------------------------------------------------------------------------------------------------------------------
# L'état et l'apparence réglés d'un élément : ce que le designer règle (grisé, invisible, lettres, fond, bordure), dessiné
# par la fenêtre de bureau comme par la page
# ----------------------------------------------------------------------------------------------------------------------

APPARENCE = ["design", "font", "size", "bold", "italic", "ink", "labelInk", "fill", "border", "borderWidth", "radius"]


def test_les_reglages_d_apparence_que_la_fenetre_lit():
    """La page pose les réglages d'apparence d'un élément sur sa boîte, et sa feuille de style ne touche que les parties
    que sa forme a. La fenêtre de bureau n'a pas de feuille de style : son runtime porte la liste de ce que chaque forme et
    chaque décor prennent (kLookKeys, resources/desktop_transport.cpp), et ne lit rien d'autre. Cette liste est celle de
    la table des éléments (resources/ihm.elements.json, « keys ») : qui donne un réglage d'apparence à une forme le lui
    donne des deux côtés. Une forme que la fenêtre ne dessine pas encore (elle manque à kDesktopKinds, src/view.cpp) n'y
    est pas : elle est montrée par celle qui la remplace, avec ce que celle-là prend. Les bornes, les seuils et les
    couleurs que le runtime recopie sont ceux de la page."""
    table = json.loads(lit(ROOT, "resources", "ihm.elements.json"))
    runtime, feuille, echelle = lit(ROOT, "resources", "desktop_transport.cpp"), lit(ROOT, "web", "style.css"), lit(ROOT, "web", "js", "scale.js")
    lues = dict(re.findall(r'\{"([\w-]+)", "([\w ]+)"\}', re.search(r"\} kLookKeys\[\] = \{(.*?)\n\};", runtime, re.S).group(1)))
    dessinees = re.findall(r'"([\w-]+)"', re.search(r"kDesktopKinds\[\] = \{(.*?)\};", lit(ROOT, "src", "view.cpp"), re.S).group(1))
    dites = {nom: " ".join(k for k in forme["keys"] if k in APPARENCE) for sorte in ("forms", "decors") for nom, forme in table[sorte].items() if nom in dessinees}
    assert lues == {nom: cles for nom, cles in dites.items() if cles}, "kLookKeys (resources/desktop_transport.cpp) et « keys » (resources/ihm.elements.json) ne disent pas la même chose"
    assert len(lues) == 39 and "html" not in lues and {"dimmed", "invisible"} <= set(table["common"])
    # Les bornes des nombres.
    for cle in ("size", "borderWidth", "radius"):
        assert f'wholeSaid(props, "{cle}", {table["keys"][cle]["min"]}, {table["keys"][cle]["max"]}, ' in runtime, cle
    # Le grisé : son opacité. Un fond clair ou sombre : le seuil de sa clarté. La moitié éteinte d'une bascule à fond réglé.
    assert ".fl-dimmed > .fe, .fl-dimmed > .fd { opacity: 0.45; filter: grayscale(1); }" in feuille and "constexpr float kDimmed = 0.45f;" in runtime
    assert "lightOf(fill) > 0.19 ? 'fl-on-light' : 'fl-on-dark'" in echelle and "lightOf(look.fill) > 0.19 ? 1 : 2" in runtime
    assert "background: color-mix(in srgb, var(--ink) 14%, var(--surface));" in feuille and "mix(on.ink, g.c->surface, 0.14f)" in runtime
    # L'encre qui se lit sur un fond réglé : celle du thème clair sur un fond clair, celle du thème sombre sur un fond
    # sombre — dans les deux thèmes —, et leurs grilles ; sur une couleur nommée, la grille du thème.
    clair, sombre = palettes_de_l_editeur()
    for palette in (clair, sombre):
        assert [palette[v] for v in ("ink-on-light", "ink-2-on-light", "slate-on-light")] == [clair[v] for v in ("ink", "ink-2", "slate")]
        assert [palette[v] for v in ("ink-on-dark", "ink-2-on-dark", "slate-on-dark")] == [sombre[v] for v in ("ink", "ink-2", "slate")]
        assert (palette["grid-on-light"], palette["grid-on-dark"]) == (clair["grid-on-light"], clair["grid-on-dark"])

    def ecrite(couleur):
        m = re.fullmatch(r"rgba\((\d+), (\d+), (\d+), ([\d.]+)\)", couleur.strip())
        return "rgb(0x%02x%02x%02x, %d)" % (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(float(m.group(4)) * 255 + 0.5))

    assert f"dark ? {ecrite(clair['grid-on-dark'])} : {ecrite(clair['grid-on-light'])};" in runtime
    assert f"body.dark ? {ecrite(sombre['grid-on-color'])} : {ecrite(clair['grid-on-color'])};" in runtime


def nomme(theme, nom):
    """La couleur qu'un réglage nomme (« green », « red », « amber », « blue »), dans ce thème : celle d'un type, de l'erreur,
    d'un voyant — les mêmes que la page (web/js/scale.js, COLORS)."""
    return theme[{"green": "t-bool", "red": "err", "amber": "led-amber", "blue": "t-i32"}[nom]]


@a_l_ecran
def test_l_apparence_d_un_element(tout, ecran, tmp_path):
    """Ce qu'on règle à un élément dans le designer — la taille de ses lettres, le gras, l'italique, leur couleur, celle de
    son libellé, son fond, sa bordure (couleur, épaisseur), l'arrondi de ses coins — se voit dans la fenêtre de bureau
    comme dans la page. Sa boîte grandit avec ses lettres et son trait : un champ est haut de max(28, 1,3 × taille + 6 +
    2 × épaisseur), une touche de max(32, 1,8 × taille + 2 × épaisseur). Sur un fond réglé, sans couleur de lettres, ce
    qui s'y écrit prend l'encre qui s'y lit : la sombre sur un fond clair, la claire sur un fond sombre, celle des couleurs
    sur une couleur nommée. Un bouton enfoncé garde la couleur de son type, et son nom celle qui s'écrit sur les couleurs.
    Ce qui est mal écrit est sans effet : l'élément se dessine comme s'il ne réglait rien."""
    regle = {"fill": "#fff3b0", "border": "red", "borderWidth": 3, "radius": 10, "size": 20, "bold": True, "italic": True, "ink": "#c00000", "labelInk": "blue"}
    elements = [
        {"id": "nu", "kind": "field", "var": "s_entier", "x": 40, "y": 100, "w": 150},
        {"id": "regle", "kind": "field", "var": "s_entier", "x": 240, "y": 100, "w": 150, **regle},
        {"id": "sombre", "kind": "field", "var": "s_entier", "x": 440, "y": 100, "w": 150, "fill": "#203040", "size": 20, "bold": True},
        {"id": "teinte", "kind": "field", "var": "s_entier", "x": 640, "y": 100, "w": 150, "fill": "green", "borderWidth": 0, "size": 20, "bold": True},
        {"id": "mal", "kind": "field", "var": "s_entier", "x": 40, "y": 200, "w": 150, "fill": "jaune", "border": "#12", "borderWidth": 21, "radius": 101, "size": 5, "bold": "oui",
         "italic": 1, "ink": "rgb(1, 2, 3)", "labelInk": "", "font": 3, "dimmed": "true", "invisible": 1},
        {"id": "touche", "kind": "button", "var": "a_top", "x": 240, "y": 200, "w": 150, "fill": "#fff3b0", "border": "blue", "radius": 12, "size": 20},
        {"id": "trace", "kind": "graph", "var": "s_serie", "x": 440, "y": 200, "w": 300, "h": 180, "fill": "#203040", "border": "amber", "borderWidth": 4, "radius": 12},
    ]
    p = joue(ecran, tmp_path, tout.exe, "voir:regle=7\nvoir:trace~Graphe\nattendre:200\netat:vu\ncapture:vu\nappuyer:touche\nattendre:150\ncapture:tenue\nlacher\nfermer",
             vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    vu, image = p.etat("vu"), p.image("vu")
    clair, sombre = themes_de_l_editeur()
    # Leurs boîtes : le champ réglé a grandi de dix pixels (1,3 × 20 + 6 + 2 × 3 = 38, au lieu de 28), la touche de huit
    # (1,8 × 20 + 2 × 2 = 40, au lieu de 32, et les 3 px de son ombre).
    assert {nom: vu["items"][nom]["rect"] for nom in ("nu", "regle", "mal", "touche")} == {"nu": [40, 100, 150, 47.8], "regle": [240, 100, 150, 57.8], "mal": [40, 200, 150, 47.8],
                                                                                    "touche": [240, 200, 150, 43]}
    # Ce qui est mal écrit est sans effet : le même dessin, pixel pour pixel.
    assert all(image.pixel(40 + i, 100 + j) == image.pixel(40 + i, 200 + j) for i in range(150) for j in range(48)) and "mal" not in vu["looks"]
    # Le champ réglé : son trait rouge de 3 px, son fond, ses coins arrondis (le coin de sa boîte est au fond de la fenêtre),
    # ses lettres de la couleur réglée, son libellé bleu.
    papier, fond, rouge = clair["paper"], (0xff, 0xf3, 0xb0), nomme(clair, "red")
    assert [image.pixel(x, 139) for x in (239, 240, 242, 243, 246)] == [papier, rouge, rouge, fond, fond] and image.pixel(315, 120) == rouge and image.pixel(315, 123) == fond
    assert image.pixel(240, 120) == papier and image.pixel(389, 157) == papier and image.pixel(389, 139) == rouge
    assert compte(image, (250, 123, 100, 32), (0xc0, 0, 0), 30) > 20 and compte(image, (40, 120, 150, 28), (0xc0, 0, 0), 30) == 0
    assert compte(image, (240, 100, 150, 17), nomme(clair, "blue"), 40) > 10 and compte(image, (40, 100, 150, 17), nomme(clair, "blue"), 40) == 0
    # Sur un fond sombre, l'encre claire du thème sombre ; sur une couleur nommée, celle qui s'écrit sur les couleurs — et
    # pas de trait, quand son épaisseur est nulle.
    assert image.pixel(445, 134) == (0x20, 0x30, 0x40) and compte(image, (440, 120, 150, 34), sombre["ink"], 30) > 20 and sombre["ink"] != clair["ink"]
    assert image.pixel(640, 134) == image.pixel(645, 134) == nomme(clair, "green") and compte(image, (640, 120, 150, 32), clair["on-color"], 30) > 20
    # La touche : son fond, son trait bleu, ses coins arrondis, son ombre de la couleur de son trait.
    assert image.pixel(240, 200) == papier and image.pixel(240, 220) == nomme(clair, "blue") and image.pixel(246, 220) == fond and image.pixel(315, 241) == nomme(clair, "blue")
    # Relâchée, son nom est écrit dans l'encre qui se lit sur son fond. Enfoncée, elle descend de 3 px, prend la couleur
    # de son type, et son nom celle qui s'écrit sur les couleurs, comme une touche sans fond réglé : ni le fond ni son
    # encre ne la suivent là.
    tenue = p.image("tenue")
    assert compte(image, (250, 206, 130, 28), clair["ink"], 30) > 20 and compte(image, (250, 206, 130, 28), clair["on-color"], 30) == 0
    assert tenue.pixel(260, 238) == nomme(clair, "green") and tenue.pixel(260, 201) == papier
    assert compte(tenue, (250, 209, 130, 28), clair["on-color"], 30) > 20 and compte(tenue, (250, 209, 130, 28), clair["ink"], 30) == 0
    # Le graphe : son fond, son trait orange de 4 px, ses coins arrondis.
    assert [image.pixel(x, 300) for x in (438, 440, 442, 444, 448)] == [papier, nomme(clair, "amber"), nomme(clair, "amber"), (0x20, 0x30, 0x40), (0x20, 0x30, 0x40)]
    assert image.pixel(440, 220) == papier
    # Dans le thème sombre : une couleur nommée est celle du thème, et ce qui s'écrit dessus aussi ; un fond clair écrit
    # garde l'encre sombre du thème clair.
    nuit = [{"id": "pale", "kind": "field", "var": "s_entier", "x": 40, "y": 100, "w": 150, "fill": "#fff3b0", "size": 20, "bold": True},
            {"id": "teinte", "kind": "field", "var": "s_entier", "x": 240, "y": 100, "w": 150, "fill": "green", "borderWidth": 0, "size": 20, "bold": True}]
    p = joue(ecran, tmp_path / "sombre", tout.exe, "voir:pale=7\nattendre:200\ncapture:vu\nfermer", vue=dict(vue_de(tout, nuit), theme="dark"))
    assert p.code == 0, p.erreurs
    image = p.image("vu")
    assert image.pixel(30, 134) == sombre["paper"] and image.pixel(45, 134) == fond and compte(image, (41, 121, 148, 32), clair["ink"], 30) > 20
    assert image.pixel(240, 134) == image.pixel(245, 134) == nomme(sombre, "green") != nomme(clair, "green") and compte(image, (240, 120, 150, 32), sombre["on-color"], 30) > 20


def sans_couleur(couleur):
    """Une couleur sans couleur, comme la donne « filter: grayscale(1) » : le gris de sa clarté."""
    gris = int(0.2126 * couleur[0] + 0.7152 * couleur[1] + 0.0722 * couleur[2] + 0.5)
    return (gris, gris, gris)


def grisee(couleur, dessous):
    """Ce qu'on voit d'une couleur d'un élément grisé posé sur un fond uni : sans couleur, à 45 % d'opacité."""
    return melange(sans_couleur(couleur), dessous, 0.45)


@a_l_ecran
def test_un_element_grise_un_element_invisible(tout, ecran, tmp_path):
    """Un élément grisé (« dimmed ») est pâli et sans couleur — 45 % d'opacité, comme dans la page —, et rien ne l'atteint :
    ni un clic, ni la touche Tab. Sa valeur reste tenue à jour. Posé sur le fond de la fenêtre ou dans un cadre au fond
    réglé, ses couleurs sont calculées à plat sur ce fond, exactes ; posé sur autre chose — une image, un autre élément —,
    il est pâli par l'opacité. Une image grisée est sans couleur elle aussi. Un élément invisible (« invisible ») ne
    dessine rien, garde sa place, et rien ne l'atteint non plus ; sa variable est lue quand même."""
    elements = [
        {"id": "regle", "kind": "field", "var": "a_entier", "x": 40, "y": 100, "w": 150},
        {"id": "echo", "kind": "field", "var": "s_entier", "x": 240, "y": 100, "w": 150, "dimmed": True},
        {"id": "grise", "kind": "switch", "var": "a_marche", "x": 440, "y": 100, "dimmed": True},
        {"id": "cache", "kind": "switch", "var": "a_option", "x": 640, "y": 100, "invisible": True},
        {"id": "v_marche", "kind": "led", "var": "s_marche", "x": 440, "y": 200},
        {"id": "v_option", "kind": "led", "var": "s_option", "x": 640, "y": 200},
        {"id": "logo", "kind": "image", "src": "logo.png", "x": 40, "y": 200, "w": 40, "h": 40, "dimmed": True},
        {"id": "net", "kind": "image", "src": "logo.png", "x": 40, "y": 300, "w": 120, "h": 60},
        {"id": "dessus", "kind": "field", "var": "s_entier", "x": 50, "y": 300, "w": 100, "dimmed": True},
        {"id": "fond", "kind": "frame", "x": 230, "y": 280, "w": 200, "h": 100, "fill": "#fff3b0"},
        {"id": "pose", "kind": "field", "var": "s_entier", "x": 250, "y": 300, "w": 150, "dimmed": True},
        {"id": "ailleurs", "kind": "goto", "to": "textes", "x": 640, "y": 300, "dimmed": True},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:regle=7
        voir:echo=7
        attendre:200
        etat:depart
        capture:depart
        clic:grise
        attendre:150
        clic:cache
        attendre:150
        clic:ailleurs
        attendre:150
        voir:#ecran=bools
        clic:regle
        taper:9
        touche:Entrée
        voir:echo=9
        voir:pose=9
        attendre:200
        etat:apres
        fermer
    """, vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    # Les trois clics n'ont rien réglé : ni l'interrupteur grisé, ni l'interrupteur invisible, ni le bouton d'écran grisé.
    assert p.reglages == ["entier = 9", "arrêter = true"], p.reglages
    depart, apres, image = p.etat("depart"), p.etat("apres"), p.image("depart")
    c = themes_de_l_editeur()[0]
    papier = c["paper"]
    # Ce que la fenêtre en dit : grisé à plat sur le fond de la fenêtre et sur celui d'un cadre, par l'opacité sur une image ;
    # une image grisée l'est toujours par l'opacité.
    assert depart["looks"] == {"echo": {"dimmed": True, "invisible": False, "flat": True}, "grise": {"dimmed": True, "invisible": False, "flat": True},
                               "cache": {"dimmed": False, "invisible": True, "flat": False}, "logo": {"dimmed": True, "invisible": False, "flat": False},
                               "dessus": {"dimmed": True, "invisible": False, "flat": False}, "pose": {"dimmed": True, "invisible": False, "flat": True},
                               "ailleurs": {"dimmed": True, "invisible": False, "flat": True}}, depart["looks"]
    # Ni clic, ni clavier : la touche Tab ne s'arrête qu'à ce qui n'est ni grisé ni invisible.
    assert [x for x in depart["stops"] if x.split("/")[0] in ("regle", "echo", "grise", "cache", "ailleurs")] == ["regle"], depart["stops"]
    assert {"grise", "cache", "ailleurs"} <= set(depart["zones"])   # leur place est connue : les trois clics du scénario y sont tombés
    # Leur valeur est tenue à jour, et l'invisible garde sa place.
    assert (depart["said"]["echo"], apres["said"]["echo"], apres["said"]["pose"], apres["said"]["grise"], apres["said"]["cache"]) == ("7", "9", "9", "faux", "vrai")
    assert depart["items"]["cache"] == {"rect": [640, 100, 150, 41.8], "form": "switch"} and compte(image, (640, 100, 150, 42), papier) == 150 * 42
    # Le champ grisé, sur le fond de la fenêtre : son trait et son fond sans couleur, pâlis — exactement ce qu'une page montre.
    assert proche(image.pixel(240, 134), grisee(c["t-i32"], papier)) and proche(image.pixel(245, 124), grisee(c["surface"], papier))
    assert image.pixel(240, 134) != image.pixel(40, 134) == melange(c["t-i32"], c["surface"], 1.0)
    # Dans le cadre au fond réglé : pâli sur ce fond-là.
    jaune = (0xff, 0xf3, 0xb0)
    assert image.pixel(235, 290) == jaune and proche(image.pixel(250, 334), grisee(c["t-i32"], jaune)) and proche(image.pixel(255, 324), grisee(c["surface"], jaune))
    # L'image grisée : le gris de son rouge, à 45 % sur le fond de la fenêtre ; l'autre garde sa couleur.
    assert proche(image.pixel(60, 220), grisee((255, 0, 0), papier), 2) and image.pixel(100, 355) == (255, 0, 0)
    # Le champ grisé posé sur une image (elle garde ses proportions : un carré de 60 px au milieu de sa boîte) : pâli par
    # l'opacité, l'image se voit au travers.
    r, v, b = image.pixel(120, 334)
    assert r > v + 40 and r > b + 40, (r, v, b)


@a_l_ecran
def test_l_apparence_des_decors(tout, ecran, tmp_path):
    """Les décors d'une vue se règlent aussi. Un texte à qui on règle un fond ou une bordure a une boîte : 3 px au-dessus
    et au-dessous de ses lignes, 8 px de chaque côté, et son trait ; sur un fond réglé il prend l'encre qui s'y lit, sauf
    s'il règle la sienne (« color »). Un cadre prend un fond, un trait, des coins arrondis, et les lettres de son titre —
    qui reste à cheval sur son bord, sur le fond de la fenêtre, plus haut quand ses lettres grandissent. Une image prend
    une bordure, en dedans de sa boîte, et des coins arrondis. Un bouton d'écran et les onglets de la barre d'écrans
    prennent un fond, un trait, des coins arrondis, des lettres ; sur un fond réglé, leur trait prend comme leurs lettres
    l'encre qui s'y lit ; l'onglet de l'écran montré garde son fond d'encre, et prend la couleur du trait."""
    elements = [
        {"id": "simple", "kind": "label", "text": "Un texte", "x": 40, "y": 100},
        {"id": "texte", "kind": "label", "text": "Un texte", "x": 240, "y": 100, "fill": "#fff3b0", "border": "red", "borderWidth": 2, "radius": 8},
        {"id": "sombre", "kind": "label", "text": "Un texte", "x": 440, "y": 100, "fill": "#203040", "size": 20},
        {"id": "sienne", "kind": "label", "text": "Un texte", "x": 640, "y": 100, "fill": "#203040", "size": 20, "color": "amber"},
        {"id": "cadre", "kind": "frame", "text": "Cadre", "x": 40, "y": 180, "w": 150, "h": 70, "fill": "#fff3b0", "border": "blue", "borderWidth": 3, "radius": 12, "ink": "red", "size": 20},
        {"id": "logo", "kind": "image", "src": "logo.png", "x": 240, "y": 180, "w": 60, "h": 60, "border": "blue", "borderWidth": 4, "radius": 30},
        {"id": "saut", "kind": "goto", "to": "textes", "x": 440, "y": 180, "fill": "green", "radius": 15},
        {"id": "epais", "kind": "goto", "to": "textes", "x": 640, "y": 180, "w": 150, "h": 40, "border": "red", "borderWidth": 4, "ink": "blue", "size": 16},
        {"id": "onglets", "kind": "nav", "x": 40, "y": 300, "w": 600, "fill": "#fff3b0", "border": "red", "borderWidth": 3, "radius": 10},
    ]
    p = joue(ecran, tmp_path, tout.exe, "voir:texte=Un texte\nvoir:saut=Textes et choix\nattendre:200\netat:vu\ncapture:vu\nclic:epais\nvoir:#ecran=textes\nfermer", vue=vue_de(tout, elements))
    assert p.code == 0, p.erreurs
    vu, image = p.etat("vu"), p.image("vu")
    clair, sombre = themes_de_l_editeur()
    papier, jaune, nuit = clair["paper"], (0xff, 0xf3, 0xb0), (0x20, 0x30, 0x40)
    rouge, bleu, vert, orange = (nomme(clair, nom) for nom in ("red", "blue", "green", "amber"))
    boite = {nom: vu["items"][nom]["rect"] for nom in vu["items"]}
    # Le texte : sa ligne de 19,6 px (14 px × 1,4) ; avec un fond et un trait de 2 px, 10 px de plus en hauteur, 20 en largeur.
    assert boite["simple"][3] == 19.6 and boite["texte"][3] == 29.6 and boite["texte"][2] == pytest.approx(boite["simple"][2] + 20, abs=0.02)
    assert boite["sombre"][3] == 34 and boite["sombre"][2] == boite["sienne"][2] > 16
    assert [image.pixel(x, 114) for x in (239, 240, 241, 242, 246)] == [papier, rouge, rouge, jaune, jaune] and image.pixel(240, 100) == papier
    assert compte(image, (240, 100, 100, 30), clair["ink"], 30) > 20
    # Sur un fond sombre, sans trait : l'encre claire ; celle qu'il se règle passe devant.
    large = int(boite["sombre"][2])
    assert image.pixel(440, 117) == image.pixel(441, 101) == nuit and compte(image, (440, 100, large, 34), sombre["ink"], 30) > 20 and compte(image, (440, 100, large, 34), orange, 30) == 0
    assert compte(image, (640, 100, large, 34), orange, 30) > 20 and compte(image, (640, 100, large, 34), sombre["ink"], 30) == 0
    # Le cadre : son trait bleu de 3 px, son fond, ses coins ; son titre rouge de 20 px, sur le fond de la fenêtre, à
    # 0,72 × 20 px au-dessus de son bord.
    assert [image.pixel(x, 215) for x in (39, 40, 42, 43, 60)] == [papier, bleu, bleu, jaune, jaune] and image.pixel(40, 180) == papier and image.pixel(115, 249) == bleu
    assert image.pixel(52, 170) == papier and image.pixel(52, 190) == papier and image.pixel(52, 195) == jaune and image.pixel(48, 181) == bleu
    assert compte(image, (50, 166, 100, 28), rouge, 30) > 30 and vu["said"]["cadre"] == "Cadre"
    # L'image : son trait bleu de 4 px en dedans de sa boîte, ronde.
    assert [image.pixel(x, 210) for x in (238, 240, 242, 244, 270)] == [papier, bleu, bleu, (255, 0, 0), (255, 0, 0)] and image.pixel(242, 182) == papier and image.pixel(270, 237) == bleu
    # Le bouton d'écran sur une couleur nommée : ses lettres et son trait prennent ce qui s'écrit sur les couleurs.
    assert boite["saut"][3] == 30 and image.pixel(440, 195) == clair["on-color"] and image.pixel(446, 195) == vert and image.pixel(440, 180) == papier
    assert compte(image, (440, 180, int(boite["saut"][2]), 30), clair["on-color"], 30) > 40
    # L'autre : son trait rouge de 4 px, ses lettres bleues de 16 px ; il mène toujours à son écran.
    assert [image.pixel(x, 200) for x in (639, 640, 643, 644)] == [papier, rouge, rouge, clair["surface"]] and compte(image, (644, 184, 142, 32), bleu, 30) > 30
    # La barre d'écrans : l'onglet montré garde son fond d'encre et prend le trait rouge ; les autres, le fond réglé.
    montre, autre = vu["zones"]["onglets/bools"], vu["zones"]["onglets/textes"]
    assert boite["onglets"] == [40, 300, 600, 30] and (montre[0], montre[1], montre[3]) == (40, 300, 330) and autre[0] > montre[2]
    assert [image.pixel(x, 315) for x in (39, 40, 42, 43, 46)] == [papier, rouge, rouge, clair["ink"], clair["ink"]] and image.pixel(40, 300) == papier
    assert [image.pixel(autre[0] + k, 315) for k in (0, 2, 3, 6)] == [rouge, rouge, jaune, jaune]


GRANDES = {"size": 22}
EPAISSES = {"size": 20, "borderWidth": 4}
# Des éléments sans hauteur réglée, et celle que la page leur donne (mesurée sous Chromium le 29 décembre) : sous son
# libellé (19,8 px) quand il en a un, le corps suit la ligne de ses lettres et l'épaisseur de son trait.
TAILLES = [
    ("field", "a_entier", {}, 47.8),              # la case d'une commande : 28 px
    ("field", "a_entier", GRANDES, 58.4),         # 1,3 × 22 + 6 + 2 × 2
    ("field", "s_entier", EPAISSES, 59.8),        # 1,3 × 20 + 6 + 2 × 4
    ("text", "a_mot", GRANDES, 58.4),
    ("text", "s_mot", EPAISSES, 59.8),
    ("select", "s_couleur", EPAISSES, 59.8),      # un choix affiché : une case, comme un texte
    ("button", "a_top", {}, 35),                  # ses 32 px, et les 3 px de son ombre
    ("button", "a_top", GRANDES, 46.6),           # 1,8 × 22 + 2 × 2, et son ombre
    ("lit", "a_tenu", EPAISSES, 44),              # 1,8 × 20 + 2 × 4, sans ombre
    ("switch", "a_marche", GRANDES, 50.6),        # la ligne de son état, 1,4 × 22, plus haute que lui
    ("check", "a_option", GRANDES, 50.6),
    ("rocker", "a_marche", GRANDES, 50.6),
    ("led", "s_option", GRANDES, 50.6),
    ("big", "s_reel", GRANDES, 44),               # 1,1 × 22
    ("big", "s_reel", {"size": 30, "borderWidth": 3, "fill": "#fff3b0"}, 62.8),   # 1,1 × 30, et 2 px de marge et son trait, dessus et dessous
    ("label", None, {"text": "Un texte", **GRANDES}, 30.8),                       # 1,4 × 22
    ("label", None, {"text": "Un texte", "size": 20, "borderWidth": 4, "fill": "#fff3b0"}, 42),   # 1,4 × 20 + 2 × (3 + 4)
    ("goto", None, {"to": "textes", **GRANDES}, 32.8),                            # 1,4 × 22 + 2 × 1
    ("goto", None, {"to": "textes", **EPAISSES}, 36),                             # 1,4 × 20 + 2 × 4
]
# Ceux dont la hauteur suit la ligne normale de leur police à chasse fixe — ici DejaVu Sans Mono, 25 px pour des lettres de
# 22 px, 24 pour 20 : une liste déroulante (cette ligne et deux pixels à elle, entre ses marges et son trait), la valeur
# écrite à côté d'une barre.
FIXE = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
TAILLES_FIXES = [("select", "a_couleur", GRANDES, 56.8), ("slider", "a_pct", GRANDES, 47.8), ("bar", "s_pct", GRANDES, 44.8), ("bar", "s_pct", EPAISSES, 43.8)]


@a_l_ecran
def test_la_taille_d_un_element_suit_ses_lettres(tout, ecran, tmp_path):
    """Un élément dont on ne règle pas la hauteur prend celle de son dessin. Quand on lui règle des lettres plus grandes ou
    un trait plus épais, sa boîte grandit comme dans la page : la case d'un champ, une touche, la ligne de l'état d'un
    interrupteur, un grand afficheur, un texte, un bouton d'écran. Les hauteurs attendues sont celles que la page donne à
    ces mêmes éléments ; la fenêtre les donne au dixième de pixel."""
    def pose(tailles):
        return [{"id": f"e{k}", "kind": sorte, "x": 20 + 220 * (k % 4), "y": 90 + 75 * (k // 4), **({"var": var} if var else {}), **reglages} for k, (sorte, var, reglages, _) in enumerate(tailles)]

    def hauteurs(passe, tailles):
        return {f"e{k}": passe.etat("vu")["items"][f"e{k}"]["rect"][3] for k in range(len(tailles))}

    scenario = "voir:e0=7\nattendre:150\netat:vu\nfermer"
    p = joue(ecran, tmp_path / "lettres", tout.exe, scenario, vue=vue_de(tout, pose(TAILLES)))
    assert p.code == 0, p.erreurs
    assert hauteurs(p, TAILLES) == {f"e{k}": haut for k, (_, _, _, haut) in enumerate(TAILLES)}
    if not os.path.exists(FIXE):
        pytest.skip("ce poste n'a pas DejaVu Sans Mono : les hauteurs qui suivent la ligne de la police à chasse fixe ne sont pas comparées")
    p = joue(ecran, tmp_path / "fixe", tout.exe, "voir:e1=40\nattendre:150\netat:vu\nfermer", vue=vue_de(tout, pose(TAILLES_FIXES)), env={"FILAIRE_BUREAU_POLICE_FIXE": FIXE})
    assert p.code == 0, p.erreurs
    assert hauteurs(p, TAILLES_FIXES) == {f"e{k}": haut for k, (_, _, _, haut) in enumerate(TAILLES_FIXES)}


REGULIERES = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/opentype/inter/Inter-Regular.otf"]


def police_refaite(source, cible, autres):
    """Une copie d'un fichier de police dont certaines tables changent : autres dit, pour chacune, ce que devient son contenu.
    Les sommes de contrôle ne sont pas refaites : ni la fenêtre ni Dear ImGui ne les lisent."""
    with open(source, "rb") as f:
        d = f.read()
    nombre, = struct.unpack_from(">H", d, 4)
    entrees, corps, debut = b"", b"", 12 + 16 * nombre
    for k in range(nombre):
        nom, somme, ou, longueur = struct.unpack_from(">4sIII", d, 12 + 16 * k)
        donnees = d[ou:ou + longueur]
        if nom.decode() in autres:
            donnees = autres[nom.decode()](donnees)
        entrees += struct.pack(">4sIII", nom, somme, debut + len(corps), len(donnees))
        corps += donnees + b"\0" * (-len(donnees) % 4)
    with open(cible, "wb") as f:
        f.write(d[:12] + entrees + corps)


def police_renommee(source, cible, famille, graisse=None):
    """Une copie d'un fichier de police sous un autre nom de famille : sa table « name » récrite — la famille (nom 1) et
    le style « Regular » (nom 2), pour Windows, en UTF-16 —, sa graisse changée dans sa table « OS/2 » si on en dit une."""
    noms = [(1, famille.encode("utf-16-be")), (2, "Regular".encode("utf-16-be"))]
    table, place = struct.pack(">HHH", 0, len(noms), 6 + 12 * len(noms)), 0
    for numero, texte in noms:
        table += struct.pack(">HHHHHH", 3, 1, 0x409, numero, len(texte), place)
        place += len(texte)
    table += b"".join(texte for _, texte in noms)
    autres = {"name": lambda _: table}
    if graisse:
        autres["OS/2"] = lambda d: d[:4] + struct.pack(">H", graisse) + d[6:]
    police_refaite(source, cible, autres)


def police_aux_signes(source, cible, signes):
    """Une copie d'un fichier de police qui n'a que ces caractères. signes : celui dont chacun prend le dessin."""
    def cmap(d):
        tables = [struct.unpack_from(">HHI", d, 4 + 8 * k) for k in range(struct.unpack_from(">H", d, 2)[0])]
        ou = next(o for plateforme, codage, o in tables if (plateforme, codage) == (3, 10))
        groupes = [struct.unpack_from(">III", d, ou + 16 + 12 * k) for k in range(struct.unpack_from(">I", d, ou + 12)[0])]
        lignes = b"".join(struct.pack(">III", ord(c), ord(c), next(g + ord(x) - a for a, b, g in groupes if a <= ord(x) <= b)) for c, x in sorted(signes.items()))
        return struct.pack(">HHHHI", 0, 1, 3, 10, 12) + struct.pack(">HHIII", 12, 0, 16 + len(lignes), 0, len(signes)) + lignes

    police_refaite(source, cible, {"cmap": cmap})


def polices_d_essai(dossier):
    """Deux familles qui n'existent sur aucun poste, dans ce dossier : « Essai Seule », d'une seule face, et « Essai
    Complète », une face normale et une grasse. Faux sur un poste qui n'a aucune police à copier."""
    source = next((p for p in REGULIERES if os.path.exists(p)), None)
    if not source:
        return False
    os.makedirs(dossier, exist_ok=True)
    police_renommee(source, os.path.join(dossier, "seule.ttf"), "Essai Seule")
    police_renommee(source, os.path.join(dossier, "maigre.ttf"), "Essai Complète")
    police_renommee(source, os.path.join(dossier, "grasse.ttf"), "Essai Complète", graisse=700)
    return True


@a_l_ecran
def test_la_police_qu_un_element_nomme(tout, ecran, tmp_path):
    """Un élément peut nommer sa police (« font ») : « sans », celle de la fenêtre ; « mono », sa police à chasse fixe ;
    « serif » ; ou des noms de polices du PC, séparés par des virgules — la première que le poste a, comme dans une page.
    La fenêtre la cherche dans les dossiers de polices du poste, par le nom de famille que chaque fichier porte, sans
    regarder la casse, et prend la face qui va à la graisse et à la pente demandées ; faute de face penchée ou grasse,
    elle penche ou épaissit celle qu'elle a, comme le fait une page. Une police que le poste n'a pas laisse à l'élément
    celle de la fenêtre ; ce qui ne peut pas être un nom est sans effet. Dans un champ de saisie aussi, tant qu'on n'y
    écrit pas, la police est penchée ou épaissie faute de mieux. FILAIRE_BUREAU_POLICES nomme un dossier de plus, lu
    d'abord : ici deux familles qui n'existent nulle part ailleurs, copies renommées d'une police du poste, dans un
    dossier au nom accentué."""
    polices = str(tmp_path / "polices d'été")
    if not polices_d_essai(polices):
        pytest.skip("ce poste n'a aucune des polices dont l'essai fait ses copies")
    elements = [
        {"id": "seule", "kind": "label", "text": "Texte", "x": 40, "y": 100, "size": 24, "font": "Essai Seule", "bold": False},
        {"id": "penchee", "kind": "label", "text": "Texte", "x": 240, "y": 100, "size": 24, "font": "essai seule", "bold": False, "italic": True},
        {"id": "epaissie", "kind": "label", "text": "Texte", "x": 440, "y": 100, "size": 24, "font": "Inconnue de tous, 'Essai Seule', serif"},
        {"id": "refusee", "kind": "label", "text": "Texte", "x": 640, "y": 100, "size": 24, "font": "url(x)"},
        {"id": "complete", "kind": "field", "var": "s_entier", "x": 40, "y": 180, "w": 150, "font": "Essai Complète", "bold": True},
        {"id": "absente", "kind": "field", "var": "s_entier", "x": 240, "y": 180, "w": 150, "font": "Inconnue de tous"},
        {"id": "fixe", "kind": "label", "text": "Texte", "x": 440, "y": 180, "font": "mono", "bold": False},
        {"id": "sienne", "kind": "field", "var": "s_entier", "x": 640, "y": 180, "w": 150, "font": "sans"},
        {"id": "empattee", "kind": "label", "text": "Texte", "x": 40, "y": 260, "font": "serif", "bold": False},
        {"id": "saisie", "kind": "field", "var": "a_entier", "x": 240, "y": 260, "w": 150, "size": 24, "font": "Essai Seule"},
        {"id": "saisie_penchee", "kind": "field", "var": "a_entier", "x": 440, "y": 260, "w": 150, "size": 24, "font": "Essai Seule", "italic": True},
        {"id": "saisie_grasse", "kind": "field", "var": "a_entier", "x": 640, "y": 260, "w": 150, "size": 24, "font": "Essai Seule", "bold": True},
    ]
    p = joue(ecran, tmp_path / "joue", tout.exe, """
        voir:complete=7
        attendre:200
        etat:vu
        capture:vu
        clic:saisie_penchee
        taper:12
        touche:Entrée
        voir:complete=12
        voir:saisie_grasse=12
        fermer
    """, vue=vue_de(tout, elements), env={"FILAIRE_BUREAU_POLICES": polices})
    assert p.code == 0 and p.reglages == ["entier = 12", "arrêter = true"], (p.erreurs, p.reglages)
    vu, image = p.etat("vu"), p.image("vu")
    faces = vu["faces"]

    def polices_de(nom):
        return tuple(vu["looks"][nom][k] for k in ("sans", "mono", "title"))

    # La famille d'une seule face : elle, puis penchée faute d'italique, épaissie faute de gras — un texte est gras d'office.
    assert polices_de("seule") == ("seule.ttf", "seule.ttf", "seule.ttf")
    assert polices_de("penchee") == ("seule.ttf (penchée)",) * 3
    assert polices_de("epaissie") == ("seule.ttf", "seule.ttf", "seule.ttf (épaissie)")
    # La famille de deux faces : le gras demandé prend sa face grasse.
    assert polices_de("complete") == ("grasse.ttf",) * 3
    # Une police que le poste n'a pas, « sans », « mono » : celles de la fenêtre ; ce qui n'est pas un nom n'est pas lu.
    assert polices_de("absente") == (faces["regular"], faces["regular"], faces["bold"]) == polices_de("sienne")
    assert polices_de("fixe") == (faces["mono"],) * 3 and "refusee" not in vu["looks"]
    assert all(polices_de("empattee")) and len(set(polices_de("empattee"))) == 1
    # Ce qui est dessiné : la même police droite et penchée ne posent pas leur encre aux mêmes points ; épaissie, elle en
    # pose davantage.
    papier = themes_de_l_editeur()[0]["paper"]

    def encre(nom):
        x, y, largeur, hauteur = (int(v) for v in vu["items"][nom]["rect"])
        return {(i, j) for i in range(largeur + 12) for j in range(hauteur) if image.pixel(x + i, y + j) != papier}

    droite, penchee, epaissie = encre("seule"), encre("penchee"), encre("epaissie")
    assert len(droite) > 150 and droite != penchee and 0.8 * len(droite) < len(penchee) < 1.25 * len(droite) and len(epaissie) > 1.1 * len(droite), (len(droite), len(penchee), len(epaissie))
    # Penchées, les lettres avancent d'autant plus qu'elles montent : leur haut est plus décalé que leur bas.
    def milieu(points, de, a):
        colonnes = [i for i, j in points if de <= j < a]
        return sum(colonnes) / len(colonnes)

    assert milieu(penchee, 6, 14) - milieu(droite, 6, 14) > milieu(penchee, 20, 27) - milieu(droite, 20, 27) + 1, [milieu(e, a, b) for e in (droite, penchee) for a, b in ((6, 14), (20, 27))]
    # Dans un champ de saisie aussi, tant qu'on n'y écrit pas : le même chiffre, droit, penché, épaissi. C'est Dear ImGui
    # qui tient la saisie, et il écrirait ces lettres telles qu'est leur fichier : la fenêtre les écrit elle-même.
    def chiffre(nom):
        x, y, largeur, hauteur = (int(v) for v in vu["items"][nom]["rect"])
        fond = image.pixel(x + 100, y + 40)   # la case, loin de son chiffre
        return {(i, j) for i in range(4, 100) for j in range(24, hauteur - 4) if image.pixel(x + i, y + j) != fond}

    droit, penche, gras = chiffre("saisie"), chiffre("saisie_penchee"), chiffre("saisie_grasse")
    assert len(droit) > 40 and droit != penche and 0.8 * len(droit) < len(penche) < 1.25 * len(droit) and len(gras) > 1.1 * len(droit), (len(droit), len(penche), len(gras))
    assert polices_de("saisie_penchee")[1] == "seule.ttf (penchée)" and polices_de("saisie_grasse")[1] == "seule.ttf (épaissie)"


def police_mesuree(source, cible, hhea, windows, typographiques=None):
    """Une copie d'un fichier de police, aux mêmes lettres, qui annonce d'autres mesures, en unités de son cadratin :
    l'ascendante, la descendante et l'interligne de sa table « hhea » ; dans sa table « OS/2 », l'ascendante et la descendante
    de Windows (usWinAscent, usWinDescent), et, si on en dit, les mesures typographiques, qu'elle demande alors de prendre."""
    with open(source, "rb") as f:
        d = bytearray(f.read())
    nombre, = struct.unpack_from(">H", d, 4)
    tables = {d[12 + 16 * k:16 + 16 * k].decode(): struct.unpack_from(">I", d, 20 + 16 * k)[0] for k in range(nombre)}
    struct.pack_into(">hhh", d, tables["hhea"] + 4, *hhea)
    demande, = struct.unpack_from(">H", d, tables["OS/2"] + 62)
    struct.pack_into(">H", d, tables["OS/2"] + 62, demande | 0x80 if typographiques else demande & ~0x80)
    if typographiques:
        struct.pack_into(">hhh", d, tables["OS/2"] + 68, *typographiques)
    struct.pack_into(">HH", d, tables["OS/2"] + 74, *windows)
    with open(cible, "wb") as f:
        f.write(d)


@a_l_ecran
def test_les_mesures_d_une_police_sous_windows(tout, ecran, tmp_path):
    """Une police annonce la hauteur de ses lignes à deux endroits. Dear ImGui lit la table « hhea » ; une page, sous Windows,
    la table « OS/2 ». Segoe UI y dit deux fois la même chose, Consolas non — 1 fois son corps d'un côté, 1,17 de l'autre — :
    vus sur un vrai Windows (30 décembre), les nombres étaient deux pixels trop haut dans leurs cases, et les lignes d'une
    liste trop serrées. Ici, trois copies d'une police du poste aux mêmes lettres : l'étalon, qui dit partout les mesures de
    Windows ; une qui les dit comme Consolas ; une qui les donne pour ses mesures typographiques et demande qu'on les prenne,
    comme toute page le fait, où qu'elle soit. La fenêtre en dessine la même image, au point près, à deux échelles : champs,
    glissière, barre, liste, textes de plusieurs lignes, tableur. Lue comme sous Linux, la deuxième les pose plus haut."""
    if not os.path.exists(FIXE):
        pytest.skip("ce poste n'a pas DejaVu Sans Mono, dont l'essai fait ses copies")
    os.makedirs(tmp_path, exist_ok=True)
    polices = {nom: str(tmp_path / f"{nom}.ttf") for nom in ("etalon", "consolas", "typographique")}
    police_mesuree(FIXE, polices["etalon"], (1884, -514, 0), (1884, 514))
    police_mesuree(FIXE, polices["consolas"], (1521, -527, 350), (1884, 514))
    police_mesuree(FIXE, polices["typographique"], (1521, -527, 350), (2100, 700), (1884, -514, 0))
    elements = [
        {"id": "entier", "kind": "field", "var": "a_entier", "x": 20, "y": 90, "w": 150},
        {"id": "v_entier", "kind": "field", "var": "s_entier", "x": 190, "y": 90, "w": 150},
        {"id": "grand", "kind": "field", "var": "a_entier", "x": 360, "y": 90, "w": 150, "size": 22},
        {"id": "reel", "kind": "slider", "var": "a_reel", "x": 530, "y": 90, "w": 150, "max": 10},
        {"id": "v_reel", "kind": "bar", "var": "s_reel", "x": 700, "y": 90, "w": 180, "max": 10, "scale": True},
        {"id": "debout", "kind": "tank", "var": "s_reel", "x": 770, "y": 160, "w": 110, "h": 180, "max": 10},
        {"id": "notes", "kind": "text", "var": "a_notes", "x": 20, "y": 160, "w": 150, "lines": 3},
        {"id": "v_notes", "kind": "text", "var": "s_notes", "x": 190, "y": 160, "w": 150, "lines": 3},
        {"id": "serie", "kind": "list", "var": "s_serie", "x": 360, "y": 160, "w": 150, "h": 150, "digits": 2},
        {"id": "points", "kind": "table", "var": "s_pts", "x": 530, "y": 160, "w": 220, "h": 150},
        {"id": "couleur", "kind": "select", "var": "a_couleur", "x": 20, "y": 330, "w": 150, "size": 18},
        {"id": "dico", "kind": "table", "var": "a_dico", "x": 190, "y": 330, "w": 320, "h": 150},
        {"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 530, "y": 350, "w": 200, "h": 172},
    ]
    vue_ = vue_de(tout, elements)
    scenario = "voir:v_entier=7\nvoir:v_reel~2.5\nvoir:cadran~40\nattendre:200\netat:un\ncapture:un\ntaille:1107x738\nattendre:200\ncapture:deux\nfermer"

    def images(nom, police, env=None):
        p = joue(ecran, tmp_path / nom, tout.exe, scenario, vue=vue_, env={"FILAIRE_BUREAU_POLICE_FIXE": polices[police], **(env or {})})
        assert p.code == 0 and p.etat("un")["faces"]["mono"] == police + ".ttf", p.erreurs
        return p.etat("un"), p.image("un"), p.image("deux")

    etat, un, deux = images("etalon", "etalon")
    for nom, police, env in (("consolas", "consolas", {"FILAIRE_BUREAU_MESURES": "windows"}), ("typographique", "typographique", None)):
        autre, *vues = images(nom, police, env)
        assert autre["items"] == etat["items"], nom
        for attendue, vue__ in zip((un, deux), vues):
            ecarts = [(k % un.l, k // un.l) for k in range(attendue.l * attendue.h) if attendue.pixel(k % attendue.l, k // attendue.l) != vue__.pixel(k % attendue.l, k // attendue.l)]
            assert ecarts == [], (nom, len(ecarts), ecarts[:6])
    # Lue comme sous Linux, celle de Consolas pose son « 7 » plus haut, dans la même case.
    _, haut, _ = images("comme_linux", "consolas", {"FILAIRE_BUREAU_MESURES": "hhea"})

    def lignes_d_encre(image):
        x, y, largeur, hauteur = (int(v) for v in etat["items"]["v_entier"]["rect"])
        fond = image.pixel(x + largeur // 2, y + 24)
        return [j for j in range(y + 22, y + hauteur - 3) if any(image.pixel(i, j) != fond for i in range(x + 4, x + 40))]

    assert lignes_d_encre(un)[0] - lignes_d_encre(haut)[0] in (1, 2), (lignes_d_encre(un), lignes_d_encre(haut))


@a_l_ecran
def test_une_police_nommee_aux_mesures_de_windows(tout, ecran, tmp_path):
    """Un élément qui nommait Calibri, Candara, Consolas, Constantia ou Corbel arrêtait la fenêtre à son ouverture, sous Windows
    — vu le 30 décembre, sur le PC de l'utilisateur. Leurs lettres se décalent dans leur ligne (test précédent), et la police de
    la fenêtre, qui leur prête les caractères qu'elles n'ont pas, se décale avec elles : Dear ImGui veut savoir pour quelle
    taille ce décalage est dit, et arrête le programme quand on ne le dit pas. Ici, deux copies d'une police du poste, sous un
    autre nom : l'étalon, qui dit partout les mêmes mesures, et une qui les dit comme Consolas. Elles font la même image, au
    point près, à deux échelles : textes droits, penchés, épaissis, champ, lignes, liste, tableur, et un signe — « ※ » — que
    seule la police de la fenêtre a."""
    if not os.path.exists(FIXE) or not os.path.exists(REGULIERES[0]):
        pytest.skip("ce poste n'a pas les polices DejaVu, dont l'essai fait ses copies")
    dossier = tmp_path / "polices"
    os.makedirs(dossier, exist_ok=True)
    for nom, hhea in (("etalon", (1884, -514, 0)), ("consolas", (1521, -527, 350))):
        police_mesuree(FIXE, str(tmp_path / "mesuree.ttf"), hhea, (1884, 514))
        police_renommee(str(tmp_path / "mesuree.ttf"), str(dossier / f"{nom}.ttf"), "Essai " + nom.capitalize())

    def images(nom):
        elements = [dict(e, font="Essai " + nom.capitalize()) for e in (
            {"id": "droit", "kind": "label", "text": "※ Relevé 7", "x": 20, "y": 90, "size": 24, "bold": False},
            {"id": "penche", "kind": "label", "text": "※ Relevé 7", "x": 240, "y": 90, "size": 24, "bold": False, "italic": True},
            {"id": "epaissi", "kind": "label", "text": "※ Relevé 7", "x": 460, "y": 90, "size": 24},
            {"id": "signe", "kind": "label", "text": "※", "x": 700, "y": 90, "size": 24, "bold": False},
            {"id": "inconnu", "kind": "label", "text": "?", "x": 760, "y": 90, "size": 24, "bold": False},
            {"id": "v_entier", "kind": "field", "var": "s_entier", "x": 20, "y": 150, "w": 150, "size": 22},
            {"id": "a_entier", "kind": "field", "var": "a_entier", "x": 190, "y": 150, "w": 150},
            {"id": "notes", "kind": "text", "var": "s_notes", "x": 360, "y": 150, "w": 150, "lines": 3},
            {"id": "serie", "kind": "list", "var": "s_serie", "x": 530, "y": 150, "w": 150, "h": 150, "digits": 2},
            {"id": "points", "kind": "table", "var": "s_pts", "x": 20, "y": 330, "w": 320, "h": 150},
        )]
        # Le pointeur du scénario, dans un coin : celui de l'écran, laissé où un autre essai l'a mis, éclairerait un des boutons
        # de pas dans une image et pas dans l'autre.
        p = joue(ecran, tmp_path / nom, tout.exe, "voir:v_entier=7\nsurvol:#fenetre@0.99,0.99\nattendre:200\netat:un\ncapture:un\ntaille:1107x738\nattendre:200\ncapture:deux\nfermer", vue=vue_de(tout, elements),
                 env={"FILAIRE_BUREAU_POLICES": str(dossier), "FILAIRE_BUREAU_POLICE": REGULIERES[0], "FILAIRE_BUREAU_MESURES": "windows"})
        assert p.code == 0, p.erreurs
        etat = p.etat("un")
        assert {etat["looks"][e["id"]]["sans"].split(" ")[0] for e in elements} == {nom + ".ttf"}, etat["looks"]
        return etat, p.image("un"), p.image("deux")

    etat, *attendues = images("etalon")
    autre, *vues = images("consolas")
    assert autre["items"] == etat["items"]
    for attendue, vue in zip(attendues, vues):
        ecarts = [(k % vue.l, k // vue.l) for k in range(vue.l * vue.h) if attendue.pixel(k % vue.l, k // vue.l) != vue.pixel(k % vue.l, k // vue.l)]
        assert ecarts == [], (len(ecarts), ecarts[:6])

    # Le signe vient bien de l'autre police, et n'est pas celui qui tient la place d'un caractère inconnu.
    def encre(nom):
        x, y, largeur, hauteur = (int(v) for v in etat["items"][nom]["rect"])
        papier = vues[0].pixel(x + 40, y + hauteur + 4)
        return {(i, j) for i in range(24) for j in range(hauteur) if vues[0].pixel(x + i, y + j) != papier}

    assert len(encre("signe")) > 30 and encre("signe") != encre("inconnu"), (len(encre("signe")), len(encre("inconnu")))


@a_l_ecran
def test_un_signe_que_la_police_des_nombres_n_a_pas(tout, ecran, tmp_path):
    """« ℓ/min », une unité : la police à chasse fixe de ce poste, DejaVu Sans Mono, n'a pas « ℓ », et celle de la fenêtre l'a.
    Sous Windows, Cascadia Mono n'a ni le « ⁻ » de « s⁻¹ », ni l'espace fine insécable de « 1 234 » : sur le PC de l'utilisateur,
    le 30 décembre, ils s'affichaient « � ». Une page prend un tel signe dans une autre police ; la fenêtre aussi, partout où elle
    écrit dans celle-là : le nombre d'un réservoir et celui d'un bouton rotatif, un champ d'une ligne, un texte de plusieurs lignes,
    une case de tableur qu'on écrit, un élément qui la demande (« mono », droit et penché) ou qui la nomme. L'étalon est un signe
    qu'aucune des deux n'a : là où « ℓ » manquerait, l'image serait la même."""
    if not os.path.exists(FIXE) or not os.path.exists(REGULIERES[0]):
        pytest.skip("ce poste n'a pas les polices DejaVu, dont l'essai se sert")

    def image(nom, signe):
        elements = [
            {"id": "cuve", "kind": "tank", "var": "s_entier", "x": 20, "y": 90, "w": 120, "h": 200, "unit": signe + "/min"},
            {"id": "bouton", "kind": "knob", "var": "a_pct", "x": 160, "y": 90, "w": 150, "h": 170, "min": 0, "max": 100, "unit": signe},
            {"id": "mot", "kind": "text", "var": "a_mot", "x": 340, "y": 90, "w": 160},
            {"id": "notes", "kind": "text", "var": "a_notes", "x": 340, "y": 160, "w": 160, "lines": 3},
            {"id": "mots", "kind": "table", "var": "a_mots", "x": 530, "y": 90, "w": 200, "h": 170},
            {"id": "droit", "kind": "label", "text": signe + " droit", "x": 20, "y": 320, "size": 22, "font": "mono", "bold": False},
            {"id": "penche", "kind": "label", "text": signe + " penché", "x": 200, "y": 320, "size": 22, "font": "mono", "bold": False, "italic": True},
            {"id": "nomme", "kind": "text", "var": "s_mot", "x": 340, "y": 300, "w": 160, "lines": 3, "font": "DejaVu Sans Mono"},
            {"id": "libelle", "kind": "label", "text": signe, "x": 560, "y": 320, "size": 22, "bold": False},
        ]
        p = joue(ecran, tmp_path / nom, tout.exe, f"""
            voir:nomme=été
            clic:mot
            touche:Ctrl+A
            taper:{signe}
            touche:Entrée
            clic:notes
            touche:Ctrl+A
            taper:{signe}
            touche:Tab
            double:mots/1/0
            touche:Ctrl+A
            taper:{signe}
            attendre:300
            etat:a
            capture:a
            fermer
        """, vue=vue_de(tout, elements), env={"FILAIRE_BUREAU_POLICE": REGULIERES[0]})
        assert p.code == 0, p.erreurs
        return p.etat("a"), p.image("a"), [e["id"] for e in elements]

    (etat, avec, noms), (etalon, sans, _) = image("signe", "ℓ"), image("etalon", "漢")
    assert etat["said"]["nomme"] == "ℓ" and etalon["said"]["nomme"] == "漢" and etat["faces"]["mono"] == "DejaVuSansMono.ttf", (etat["said"], etat["faces"])

    def pareils(nom):
        x, y, largeur, hauteur = (int(v) for v in etat["items"][nom]["rect"])
        return all(avec.pixel(i, j) == sans.pixel(i, j) for j in range(y, y + hauteur) for i in range(x, x + largeur))

    assert [nom for nom in noms if pareils(nom)] == []


@a_l_ecran
def test_un_emoji(tout, ecran, tmp_path):
    """« 😀 » ne tient pas sur seize bits, la taille d'office d'un caractère de Dear ImGui : tapé ou collé dans un champ, il y
    devenait « � », dans la valeur même que reçoit le diagramme, et un libellé ne le dessinait pas, dans une police qui l'a. Tapé
    dans un champ, copié de là dans un texte de plusieurs lignes, tapé dans une case de tableur : il arrive entier. Dessiné si la
    police du poste l'a — DejaVu Sans a « 😀 », pas « 🌡 », qui a l'aspect d'un signe absent et garde sa valeur."""
    if not os.path.exists(REGULIERES[0]):
        pytest.skip("ce poste n'a pas les polices DejaVu, dont l'essai se sert")
    signes = {"present": "😀", "inconnu": "🌡", "absent": "漢"}
    elements = [
        {"id": "mot", "kind": "text", "var": "a_mot", "x": 20, "y": 90, "w": 200},
        {"id": "lu", "kind": "text", "var": "s_mot", "x": 240, "y": 90, "w": 200},
        {"id": "notes", "kind": "text", "var": "a_notes", "x": 20, "y": 160, "w": 200, "lines": 3},
        {"id": "lues", "kind": "text", "var": "s_notes", "x": 240, "y": 160, "w": 200, "lines": 3},
        {"id": "mots", "kind": "table", "var": "a_mots", "x": 460, "y": 90, "w": 200, "h": 170},
    ] + [{"id": nom, "kind": "label", "text": signe, "x": 20 + 100 * k, "y": 320, "size": 30, "bold": False} for k, (nom, signe) in enumerate(signes.items())]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:lu=été
        clic:mot
        touche:Ctrl+A
        taper:été 😀 🌡
        touche:Entrée
        voir:lu=été 😀 🌡
        touche:Ctrl+A
        touche:Ctrl+C
        clic:notes
        touche:Ctrl+A
        touche:Ctrl+V
        touche:Tab
        voir:lues=été 😀 🌡
        double:mots/1/0
        touche:Ctrl+A
        taper:😀
        touche:Entrée
        attendre:300
        etat:a
        capture:a
        fermer
    """, vue=vue_de(tout, elements), env={"FILAIRE_BUREAU_POLICE": REGULIERES[0]})
    assert p.code == 0 and 'mots = ["un","😀","trois"]' in p.erreurs, p.erreurs
    image, papier = p.image("a"), p.image("a").pixel(4, 300)
    encre = {nom: {(i, j) for i in range(60) for j in range(50) if image.pixel(20 + 100 * k + i, 320 + j) != papier} for k, nom in enumerate(signes)}
    assert len(encre["absent"]) > 40 and encre["inconnu"] == encre["absent"] and encre["present"] != encre["absent"], {n: len(x) for n, x in encre.items()}


@a_l_ecran
def test_ce_qui_ne_se_dessine_pas(tout, ecran, tmp_path):
    """« ⚠️ », comme le clavier d'émojis de Windows l'écrit, est un triangle suivi d'un caractère invisible ; un texte copié d'une
    page peut porter un joint, une marque de sens, une césure facultative. Une page n'en montre rien, même dans une police qui les
    dessine ; la fenêtre mettait « � » à leur place, ou les dessinait — vu sur le PC de l'utilisateur, le 30 décembre. Et une
    espace que sa police n'a pas ne se prend pas dans une autre, aux lettres plus larges : la fine insécable de « 1 234 » vaut
    la moitié de l'espace de la police, celle des chiffres leur largeur, les autres la part du corps que dit Unicode. La teinte
    d'un émoji, qu'une page mêle à l'émoji, ne s'y voit pas non plus : la fenêtre n'a pas ses couleurs.

    Les deux polices d'ici n'ont que l'ASCII et trois de ces caractères, qu'elles dessinent, comme Segoe UI les siens. Un texte
    qui porte tout cela et le même sans rien font la même image, au point près et à deux tons : libellé, bouton, champ, texte de
    plusieurs lignes, case de tableur. La valeur, elle, garde ce qu'on y a tapé. Les largeurs sont celles qu'une page de
    Chromium donne à ces mêmes polices."""
    if not os.path.exists(FIXE) or not os.path.exists(REGULIERES[0]):
        pytest.skip("ce poste n'a pas les polices DejaVu, dont l'essai fait ses copies")
    signes = {**{chr(c): chr(c) for c in range(32, 127)}, "\u200d": "+", "\u200e": "|", "\u00ad": "-"}
    police_aux_signes(REGULIERES[0], str(tmp_path / "nue.ttf"), signes)
    police_aux_signes(FIXE, str(tmp_path / "nue_fixe.ttf"), signes)
    porte = "!\ufe0f a\u200bb\u200dc\u2060d\ufeffe\u00adf\u200eg\U0001f3fdh"
    # Deux façons de faire la même largeur : deux fines et une espace, cinq cinquièmes et un cadratin… ; en chasse fixe, celle
    # d'un chiffre ou d'un point.
    espaces = [("\u202f" * 2, " "), ("\u2009" * 5, "\u2003"), ("\u200a" * 8, "\u2002"), ("\u2006" * 3, "\u2005" * 2), ("\u2004" * 3, "\u3000"), ("\u205f" * 9, "\u2001" * 2),
               ("\u2007\u2008", "  ")]

    def image(nom, texte, cote):
        elements = [
            {"id": "libelle", "kind": "label", "text": texte, "x": 20, "y": 90, "size": 22, "bold": False},
            {"id": "gras", "kind": "label", "text": texte, "x": 240, "y": 90, "size": 22},
            {"id": "chiffres", "kind": "label", "text": texte, "x": 460, "y": 90, "size": 22, "font": "mono", "bold": False},
            {"id": "bouton", "kind": "button", "var": "a_marche", "text": texte, "x": 680, "y": 90, "w": 180},
            {"id": "mot", "kind": "text", "var": "a_mot", "x": 20, "y": 150, "w": 200},
            {"id": "notes", "kind": "text", "var": "a_notes", "x": 240, "y": 150, "w": 200, "lines": 3},
            {"id": "mots", "kind": "table", "var": "a_mots", "x": 460, "y": 150, "w": 200, "h": 170},
        ] + [{"id": f"espace{k}", "kind": "label", "text": "1" + paire[cote] + "2", "x": 20 + 120 * k, "y": 360, "size": 30, "font": "mono" if k == 6 else "sans", "bold": False} for k, paire in enumerate(espaces)]
        elements += [{"id": "accoles", "kind": "label", "text": "12", "x": 20, "y": 420, "size": 30, "bold": False}, {"id": "cadratin", "kind": "label", "text": "1\u20032", "x": 160, "y": 420, "size": 30, "bold": False}]
        p = joue(ecran, tmp_path / nom, tout.exe, f"""
            attendre:300
            clic:mot
            touche:Ctrl+A
            taper:{texte}
            touche:Entrée
            clic:notes
            touche:Ctrl+A
            taper:{texte}
            touche:Tab
            double:mots/1/0
            touche:Ctrl+A
            taper:{texte}
            touche:Entrée
            attendre:300
            etat:a
            capture:a
            fermer
        """, vue=vue_de(tout, elements), env={"FILAIRE_BUREAU_POLICE": str(tmp_path / "nue.ttf"), "FILAIRE_BUREAU_POLICE_GRAS": str(tmp_path / "nue.ttf"), "FILAIRE_BUREAU_POLICE_FIXE": str(tmp_path / "nue_fixe.ttf")})
        assert p.code == 0, p.erreurs
        return p.etat("a"), p.image("a")

    (etat, avec), (nu, sans) = image("avec", porte, 0), image("sans", "! abcdefgh", 1)
    assert etat["said"]["mot"] == porte and etat["said"]["notes"] == porte and nu["said"]["mot"] == "! abcdefgh" and etat["faces"]["mono"] == "nue_fixe.ttf", (etat["said"], etat["faces"])
    points = [(x, y, avec.pixel(x, y), sans.pixel(x, y)) for y in range(avec.h) for x in range(avec.l)]
    ecarts = [p for p in points if max(abs(a - b) for a, b in zip(p[2], p[3])) > 2]
    assert ecarts == [], (len(ecarts), ecarts[:6])
    papier = avec.pixel(4, 410)
    fin = {x: max(i for i in range(100) if any(avec.pixel(x + i, j) != papier for j in range(420, 460))) for x in (20, 160)}
    assert abs(fin[160] - fin[20] - 30) <= 1, fin   # un cadratin : le corps, trente points


# ----------------------------------------------------------------------------------------------------------------------
# Un panneau, des onglets : ce qu'ils contiennent, coupé à leur bord, et l'onglet qu'on voit, comme dans la page
# ----------------------------------------------------------------------------------------------------------------------

def mesures_de_la_page():
    """Les réglages d'un conteneur de 300 × 200 que l'essai de la page mesure, et l'intérieur qu'il y attend (MESURES,
    tests/test_ui_vue_conteneurs.py) : lus dans sa source, car cette suite-là demande un navigateur."""
    arbre = ast.parse(lit(ROOT, "tests", "test_ui_vue_conteneurs.py"))
    return next(ast.literal_eval(n.value) for n in arbre.body if isinstance(n, ast.Assign) and n.targets[0].id == "MESURES")


def vue_seule(tout, elements, **reglages):
    """La vue du programme « Tout », récrite sans le recompiler : ces éléments et rien d'autre, sans écrans."""
    return {**json.loads(json.dumps(tout.vue)), "items": elements, "screens": [], **reglages}


def panneau(ident, x, y, w, h, **reglages):
    return {"id": ident, "kind": "panel", "x": x, "y": y, "w": w, "h": h, **reglages}


def onglets(ident, x, y, w, h, *pages, **reglages):
    """Des onglets : le nom de chacun, et son titre, le même avec une majuscule."""
    return {"id": ident, "kind": "tabs", "x": x, "y": y, "w": w, "h": h, "pages": [{"id": p, "title": p.capitalize()} for p in pages], **reglages}


@a_l_ecran
def test_les_conteneurs_ont_les_mesures_de_la_page(tout, ecran, tmp_path):
    """L'intérieur d'un panneau, d'onglets — le rectangle où se pose ce qu'ils contiennent — a dans la fenêtre de bureau les
    mesures qu'il a dans la page, pour chacune des façons de le régler que l'essai de la page mesure : la même liste, lue
    chez lui. Ce qui y est posé se compte depuis son coin et est coupé à son bord, au pixel près : un cadre plus grand que
    lui, posé hors de son coin, en colore chaque pixel et pas un de plus. Dans une fenêtre plus petite que la vue, où tout
    est réduit, ce qui dépasse ne mord pas sur la bordure."""
    couvre = (0xE8, 0xD0, 0xF0)
    cas = mesures_de_la_page()
    assert len(cas) >= 15 and {m[0]["kind"] for m in cas} == {"panel", "tabs"} and {m[0].get("side") for m in cas} >= {None, "top", "bottom", "left", "right", "none"}
    for debut in range(0, len(cas), 8):
        tranche = cas[debut:debut + 8]
        elements = []
        for k, (reglages, _) in enumerate(tranche):
            elements.append({"id": f"c{k}", "x": 10 + 310 * (k % 4), "y": 10 + 210 * (k // 4), "w": 300, "h": 200, **reglages,
                             **({"pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]} if reglages["kind"] == "tabs" else {})})
            elements.append({"id": f"m{k}", "kind": "frame", "in": f"c{k}", "x": -40, "y": -30, "w": 400, "h": 300, "fill": "#e8d0f0", "borderWidth": 0})
        p = joue(ecran, tmp_path / str(debut), tout.exe, "attendre:250\netat:vu\ncapture:vu\ntaille:900x310\nattendre:250\netat:petite\ncapture:petite\nfermer",
                 vue=vue_seule(tout, elements, w=1250, h=430))
        assert p.code == 0, p.erreurs
        vu, image, petite, reduite = p.etat("vu"), p.image("vu"), p.etat("petite"), p.image("petite")
        assert vu["scale"] == 1 and petite["scale"] == 0.72 and petite["items"] == vu["items"]
        for k, (reglages, (gauche, haut, largeur, hauteur)) in enumerate(tranche):
            x, y = 10 + 310 * (k % 4), 10 + 210 * (k // 4)
            assert vu["items"][f"c{k}"]["hold"] == [x + gauche, y + haut, largeur, hauteur], (reglages, vu["items"][f"c{k}"])
            assert vu["items"][f"m{k}"] == {"rect": [x + gauche - 40, y + haut - 30, 400, 300], "form": "frame", "in": f"c{k}", "page": 0}
            # Chaque pixel de l'intérieur, et pas un autre de la boîte, ni autour d'elle.
            assert compte(image, (x + gauche, y + haut, largeur, hauteur), couvre) == largeur * hauteur == compte(image, (x - 5, y - 5, 310, 210), couvre), reglages
            # Réduite : le trait du dessous, celui de droite sont entiers, sauf du côté d'une barre d'onglets.
            if reglages.get("borderWidth", 1) and reglages.get("side") not in ("bottom", "right"):
                bas, droite = math.floor((y + 200) * 0.72 + 0.5) - 1, math.floor((x + 300) * 0.72 + 0.5) - 1
                milieu = int((x + gauche + largeur / 2) * 0.72), int((y + haut + hauteur / 2) * 0.72)
                encre = themes_de_l_editeur()[0]["ink"]
                assert [reduite.pixel(milieu[0], bas), reduite.pixel(droite, milieu[1]), reduite.pixel(*milieu)] == [encre, encre, couvre], reglages


@a_l_ecran
def test_ce_qui_contient_quoi_est_la_regle_de_la_page(tout, ecran, tmp_path):
    """Ce qui contient un élément (« in ») se comprend comme dans la page et l'éditeur, quoi que dise le modèle : un nom qui
    n'est pas celui d'un conteneur, une boucle, plus de huit conteneurs l'un dans l'autre ramènent un élément sur la
    fenêtre. Joué des deux côtés : la fenêtre dit ce qui contient chaque élément, Node ce que holdersOf
    (web/js/viewsheet.js) en comprend — des cas écrits, puis des vues tirées au hasard. L'onglet qu'un élément dit
    (« page ») est celui-là ; celui qu'aucun onglet ne porte, le premier."""
    if not shutil.which("node"):
        pytest.skip("node n'est pas installé")
    boite = lambda nom, dans=None: {"id": nom, "kind": "panel", "x": 2, "y": 2, "w": 100, "h": 100, **({"in": dans} if dans else {})}  # noqa: E731
    texte = lambda nom, dans=None: {"id": nom, "kind": "label", "x": 4, "y": 4, "text": nom, **({"in": dans} if dans else {})}  # noqa: E731
    cas = [
        [texte("a", "p"), boite("p"), texte("b", "nulle"), texte("c", "b"), boite("q", "p"), texte("d", "q")],
        [boite("p", "p"), boite("q", "r"), boite("r", "q"), boite("s", "u"), boite("t", "s"), boite("u", "t"), texte("a", "s"), texte("b", "q")],
        [boite(f"p{k}", f"p{k - 1}" if k else None) for k in range(12)] + [texte("a", "p11"), texte("b", "p7"), texte("c", "p8")],
        [boite(f"p{k}", f"p{k + 1}") for k in range(20)] + [boite("p20"), texte("a", "p0")],
    ]
    des = random.Random(20261229)
    for _ in range(6):
        noms = [f"e{k}" for k in range(24)]
        cas.append([(boite if des.random() < 0.7 else texte)(nom, des.choice([*noms, "nulle"]) if des.random() < 0.9 else None) for nom in noms])
    # Un seul lancement pour tous : les noms de chaque cas sont les siens.
    elements = [{**e, "id": f"v{n}{e['id']}", **({"in": f"v{n}{e['in']}"} if "in" in e else {})} for n, liste in enumerate(cas) for e in liste]
    elements += [onglets("t", 300, 20, 300, 200, "un", "deux", "trois"), {**texte("tu", "t"), "page": "deux"}, {**texte("tn", "t"), "page": "nulle"}, texte("tr", "t"), {**texte("tt", "t"), "page": "trois"}]
    p = joue(ecran, tmp_path, tout.exe, "attendre:200\netat:un\nclic:t/deux\nvoir:t=deux\nattendre:50\netat:deux\nfermer", vue=vue_seule(tout, elements))
    assert p.code == 0, p.erreurs
    vu = p.etat("un")["items"]
    assert {nom: e["in"] for nom, e in vu.items() if "in" in e and nom[0] == "v"} == {nom: dans for nom, dans in tenus(elements).items() if nom[0] == "v"}
    assert {e["id"] for e in elements} - set(vu) == {"tu", "tt"}
    assert vu["tn"]["page"] == vu["tr"]["page"] == 0 and p.etat("deux")["items"]["tu"]["page"] == 1 and "tn" not in p.etat("deux")["items"]


@a_l_ecran
def test_ce_que_dessinent_un_panneau_et_des_onglets(tout, ecran, tmp_path):
    """Un panneau, des onglets, aux couleurs de la page, dans les deux thèmes. Un panneau : sa bordure d'un pixel, la barre de
    son titre en dedans, le filet qui la ferme, son fond. Avec un fond réglé, la barre est ce fond mêlé de 10 % d'encre ; la
    bordure et les lettres réglées, les coins arrondis. Des onglets : celui qu'on voit a le fond de l'encre, les autres
    celui d'un bouton, et leur trait s'arrête au corps, qu'ils touchent ; leur barre peut être de chaque côté. Ce qui est
    posé dedans l'est sur leur fond : un cadre y écrit son titre, un élément grisé y est pâli à plat. Trop d'onglets pour
    la place : ils se serrent, et leurs titres se coupent."""
    jaune = (0xFF, 0xF3, 0xB0)
    elements = [
        panneau("p", 40, 40, 200, 120, text="Panneau"),
        {"id": "cadre", "kind": "frame", "in": "p", "x": 10, "y": 20, "w": 80, "h": 50, "text": "Cadre"},
        {"id": "grise", "kind": "field", "var": "s_entier", "in": "p", "x": 100, "y": 20, "w": 80, "dimmed": True},
        panneau("r", 280, 40, 200, 120, text="Réglé", fill="#fff3b0", border="red", borderWidth=3, radius=12, size=20, ink="blue"),
        panneau("nu", 520, 40, 200, 120),
        onglets("haut", 40, 200, 300, 100, "un", "deux", "trois"),
        onglets("gauche", 380, 200, 300, 100, "un", "deux", side="left"),
        onglets("bas", 40, 340, 300, 100, "un", "deux", side="bottom", fill="#fff3b0", border="red", borderWidth=3, radius=10),
        onglets("droite", 380, 340, 300, 100, "un", "deux", side="right"),
        onglets("cache", 720, 200, 140, 100, "un", "deux", side="none"),
        onglets("serre", 720, 340, 140, 100, "premier", "deuxieme", "troisieme"),
        onglets("vide", 40, 480, 200, 80),
    ]
    for theme, nom in zip(themes_de_l_editeur(), ("clair", "dark")):
        p = joue(ecran, tmp_path / nom, tout.exe, "voir:grise=7\nattendre:150\netat:vu\ncapture:vu\ntouche:Tab\ntouche:Tab\nattendre:100\netat:cerne\ncapture:cerne\nfermer",
                 vue=vue_seule(tout, elements, **({} if nom == "clair" else {"theme": nom})))
        assert p.code == 0, p.erreurs
        vu, image, cerne = p.etat("vu"), p.image("vu"), p.image("cerne")
        papier, encre, fond, barre, surface, rouge = theme["paper"], theme["ink"], theme["panel"], theme["panel-2"], theme["surface"], nomme(theme, "red")
        # Le panneau, de haut en bas : son trait, la barre de son titre (28 px, son filet compris), son fond, son trait.
        assert bandes(image, 39, 161, x=235) == [(papier, 1), (encre, 1), (barre, 27), (encre, 1), (fond, 90), (encre, 1), (papier, 1)]
        assert compte(image, (50, 42, 100, 26), encre, 30) > 40 and vu["said"]["p"] == "Panneau"
        # Sans titre : son trait et son fond.
        assert bandes(image, 39, 161, x=620) == [(papier, 1), (encre, 1), (fond, 118), (encre, 1), (papier, 1)]
        # Réglé : une barre de 34 px (20 + 14) au fond mêlé d'encre, sous un trait de 3 px, et ses coins.
        assert bandes(image, 39, 161, x=440) == [(papier, 1), (rouge, 3), (melange(encre, jaune, 0.10), 33), (rouge, 1), (jaune, 80), (rouge, 3), (papier, 1)]
        assert image.pixel(280, 40) == image.pixel(479, 159) == papier and compte(image, (290, 44, 120, 32), nomme(theme, "blue"), 30) > 40
        # Ce qui est posé dans un panneau l'est sur son fond : le titre d'un cadre, un champ grisé.
        titre = vu["items"]["cadre"]["rect"]
        assert image.pixel(int(titre[0]) + 12, int(titre[1])) == fond and compte(image, (int(titre[0]) + 8, int(titre[1]) - 8, 50, 16), papier) == 0
        x, y = (int(v) for v in vu["items"]["grise"]["rect"][:2])
        assert proche(image.pixel(x, y + 34), grisee(theme["t-i32"], fond)) and proche(image.pixel(x + 5, y + 24), grisee(surface, fond))
        # Les onglets, en haut : leur barre de 30 px sur le trait du corps ; celui qu'on voit, au fond de l'encre.
        zones = {k: [int(v) for v in z] for k, z in vu["zones"].items()}
        un, deux, trois = zones["haut/un"], zones["haut/deux"], zones["haut/trois"]
        assert un[:2] == [40, 200] and un[3] == deux[3] == 230 and deux[0] == un[2] + 4 and trois[0] == deux[2] + 4
        assert bandes(image, 199, 300, x=deux[0] + 3) == [(papier, 1), (encre, 1), (surface, 29), (encre, 1), (fond, 68), (encre, 1)]
        assert bandes(image, 199, 232, x=un[0] + 3) == [(papier, 1), (encre, 31), (fond, 1)]
        assert bandes(image, deux[0] - 1, deux[2] + 1, y=203) == [(papier, 1), (encre, 1), (surface, deux[2] - deux[0] - 2), (encre, 1), (papier, 1)]
        assert compte(image, (un[0], 200, un[2] - un[0], 30), theme["on-ink"], 30) > 5 and [vu["said"][f"haut/{o}"] for o in ("un", "deux", "trois")] == ["Un (montré)", "Deux", "Trois"]
        # À gauche : une barre de 120 px, les onglets l'un sous l'autre, ouverts sur le corps.
        assert zones["gauche/un"] == [380, 200, 500, 230] and zones["gauche/deux"] == [380, 234, 500, 264]
        assert bandes(image, 379, 681, y=238) == [(papier, 1), (encre, 1), (surface, 119), (encre, 1), (fond, 178), (encre, 1), (papier, 1)]
        assert bandes(image, 379, 681, y=290) == [(papier, 121), (encre, 1), (fond, 178), (encre, 1), (papier, 1)]
        # À droite, la même barre de l'autre côté ; en bas, réglée : le fond, le trait, les coins du dehors.
        assert zones["droite/deux"] == [560, 374, 680, 404] and bandes(image, 379, 681, y=378) == [(papier, 1), (encre, 1), (fond, 178), (encre, 1), (surface, 119), (encre, 1), (papier, 1)]
        a, b = zones["bas/un"], zones["bas/deux"]
        assert a[1] == 410 and a[3] == 440 and image.pixel(b[0] + 14, 412) == jaune and image.pixel(b[0], 411) == rouge and image.pixel(b[0], 439) == papier == image.pixel(b[2] - 1, 439)
        assert bandes(image, 339, 412, x=200) == [(papier, 1), (rouge, 3), (jaune, 64), (rouge, 3), (papier, 2)]
        # Cachée, la barre n'a ni place ni bouton ; trop serrée, elle tient dans sa boîte.
        assert vu["items"]["cache"]["hold"] == [721, 201, 138, 98] and not any(z.startswith("cache/") for z in zones)
        serres = [zones[f"serre/{o}"] for o in ("premier", "deuxieme", "troisieme")]
        assert serres[0][0] == 720 and abs(serres[2][2] - 860) <= 1 and all(s[0] == e[2] + 4 for e, s in zip(serres, serres[1:]))
        # Sans aucun onglet : un seul contenu, et une note à la place de la barre.
        assert vu["items"]["vide"]["hold"] == [41, 511, 198, 48] and image.pixel(41, 520) == fond and compte(image, (41, 481, 70, 29), theme["slate"], 60) > 20
        # Le clavier : l'onglet qui l'a est cerné de 2 px, à 2 px de son bord, en dedans.
        assert p.etat("cerne")["focus"] == "haut/deux" and p.etat("cerne")["focusVisible"] is True
        assert bandes(cerne, 199, 206, x=deux[0] + 9) == [(papier, 1), (encre, 1), (surface, 1), (theme["hi"], 2), (surface, 2)]


@a_l_ecran
def test_changer_d_onglet(tout, ecran, tmp_path):
    """Un seul contenu se voit à la fois, le premier au départ. Un clic, Entrée ou Espace sur un onglet le montre ; la touche
    Tab passe par les onglets, puis par ce que montre celui qu'on voit, et par rien d'autre. Leur variable le dit au
    diagramme : une commande de texte prend son nom, une commande numérique son rang ; écrite d'ailleurs, elle change
    l'onglet, et une valeur qui n'en désigne aucun laisse celui qu'on voit. Au départ, une commande qui n'en désigne aucun
    prend le premier. Avec un indicateur, le diagramme choisit seul : les autres onglets sont éteints, et se rallument
    quand il a fini. Ce qu'on ne voit pas vit encore : sa variable est lue, et il se retrouve tel quel."""
    elements = [
        onglets("t", 10, 10, 300, 200, "un", "deux", "trois", var="a_mot"),
        {"id": "entier", "kind": "field", "var": "a_entier", "in": "t", "page": "un", "x": 10, "y": 10, "w": 120},
        {"id": "marche", "kind": "switch", "var": "a_marche", "in": "t", "page": "deux", "x": 10, "y": 10},
        {"id": "recu", "kind": "field", "var": "s_entier", "in": "t", "page": "deux", "x": 10, "y": 80, "w": 120},
        {"id": "taux", "kind": "slider", "var": "a_pct", "in": "t", "page": "trois", "x": 10, "y": 10, "w": 200, "max": 100},
        {"id": "mot", "kind": "field", "var": "a_mot", "x": 340, "y": 10}, {"id": "echo", "kind": "field", "var": "s_mot", "x": 340, "y": 80},
        onglets("n", 10, 250, 300, 100, "un", "deux", "trois", var="a_octet"), {"id": "octet", "kind": "field", "var": "a_octet", "x": 340, "y": 250, "w": 120},
        {"id": "rang", "kind": "field", "var": "s_octet", "x": 340, "y": 320, "w": 120},
        onglets("i", 10, 390, 300, 100, "un", "deux", "trois", var="s_mot"),
        {"id": "fin", "kind": "button", "var": "arreter", "x": 700, "y": 500, "w": 120, "text": "Arrêter"},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:echo=un
        voir:rang=0
        attendre:80
        etat:depart
        clic:t/deux
        voir:echo=deux
        attendre:80
        etat:clic
        touche:Tab
        touche:Entrée
        voir:echo=trois
        attendre:80
        etat:entree
        touche:Tab
        attendre:50
        etat:dedans
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Espace
        voir:echo=un
        clic:entier
        touche:Ctrl+A
        taper:41
        touche:Entrée
        clic:mot
        touche:Ctrl+A
        taper:deux
        touche:Entrée
        voir:t=deux
        voir:recu=41
        voir:i=deux
        attendre:80
        etat:ecrit
        clic:mot
        touche:Ctrl+A
        taper:ailleurs
        touche:Entrée
        voir:echo=ailleurs
        attendre:80
        etat:ailleurs
        clic:i/trois
        clic:n/trois
        voir:rang=2
        clic:octet
        touche:Ctrl+A
        taper:1
        touche:Entrée
        voir:n=deux
        attendre:80
        etat:rang
        clic:fin
        voir:#fin=1
        attendre:80
        etat:fini
        clic:i/trois
        voir:i=trois
        etat:libre
        fermer
    """, vue=vue_seule(tout, elements))
    assert p.code == 0, p.erreurs
    # Au départ, la vue dit elle-même ses deux commandes : « été » et 200 ne désignent aucun onglet.
    assert sorted(p.reglages[:2]) == ["mot = \"un\"", "octet = 0"]
    assert p.reglages[2:] == ["mot = \"deux\"", "mot = \"trois\"", "mot = \"un\"", "entier = 41", "mot = \"deux\"", "mot = \"ailleurs\"", "octet = 2", "octet = 1", "arrêter = true (armé)"]
    etats = {nom: p.etat(nom) for nom in ("depart", "clic", "entree", "dedans", "ecrit", "ailleurs", "rang", "fini", "libre")}
    vus = lambda nom: sorted({"entier", "marche", "recu", "taux"} & set(etats[nom]["items"]))  # noqa: E731
    arrets = lambda nom, *de: [a for a in etats[nom]["stops"] if a.split("/")[0] in de]  # noqa: E731
    assert vus("depart") == ["entier"] and etats["depart"]["said"]["t"] == "un" and arrets("depart", "t", "entier", "marche", "taux") == ["t/un", "t/deux", "t/trois", "entier"]
    assert vus("clic") == ["marche", "recu"] and (etats["clic"]["focus"], etats["clic"]["focusVisible"]) == ("t/deux", False)
    assert arrets("clic", "t", "entier", "marche", "taux") == ["t/un", "t/deux", "t/trois", "marche"] and etats["clic"]["said"]["recu"] == "7"
    assert vus("entree") == ["taux"] and (etats["entree"]["focus"], etats["entree"]["focusVisible"]) == ("t/trois", True) and etats["dedans"]["focus"] == "taux"
    assert vus("ecrit") == vus("ailleurs") == ["marche", "recu"] and etats["ailleurs"]["said"]["t"] == "deux"
    assert (etats["depart"]["said"]["n"], etats["rang"]["said"]["n"]) == ("un", "deux")
    # L'indicateur : le diagramme choisit, les autres sont éteints et hors du clavier ; le clic n'y change rien. À la fin, ils
    # s'ouvrent.
    eteints = lambda nom: [etats[nom]["said"][f"i/{o}"] for o in ("un", "deux", "trois")]  # noqa: E731
    assert eteints("depart") == ["Un (montré)", "Deux (éteint)", "Trois (éteint)"] and arrets("depart", "i") == ["i/un"]
    assert eteints("ecrit") == eteints("rang") == ["Un (éteint)", "Deux (montré)", "Trois (éteint)"] and arrets("rang", "i") == ["i/deux"]
    assert eteints("fini") == ["Un", "Deux (montré)", "Trois"] and arrets("fini", "i") == ["i/un", "i/deux", "i/trois"] and etats["libre"]["said"]["i"] == "trois"


@a_l_ecran
def test_quitter_un_onglet(tout, ecran, tmp_path):
    """Un onglet qu'on quitte laisse ce qu'on y faisait comme si on l'avait fini : la saisie en cours est prise, ce qu'on
    tire est lâché là où il est, la liste dépliée se replie, le clavier n'est plus à rien d'invisible. Que l'on ait cliqué un
    autre onglet, ou que la variable de l'onglet ait changé — ici, par l'élément même qu'on règle. Au retour, tout est
    comme on l'a laissé, l'onglet montré dans des onglets aussi."""
    elements = [
        onglets("t", 10, 10, 400, 260, "un", "deux", "trois", var="a_entier"),
        {"id": "rang", "kind": "slider", "var": "a_entier", "in": "t", "page": "un", "x": 10, "y": 10, "w": 200, "min": 0, "max": 4},
        {"id": "reel", "kind": "field", "var": "a_reel", "in": "t", "page": "un", "x": 230, "y": 10, "w": 120},
        {"id": "choix", "kind": "select", "var": "a_couleur", "in": "t", "page": "un", "x": 230, "y": 80, "w": 120},
        onglets("d", 10, 80, 200, 120, "a", "b", **{"in": "t", "page": "un"}),
        {"id": "numero", "kind": "field", "var": "a_entier", "in": "t", "page": "deux", "x": 10, "y": 10, "w": 120},
        {"id": "ecrit", "kind": "field", "var": "s_entier", "x": 450, "y": 10, "w": 120}, {"id": "recu", "kind": "field", "var": "s_reel", "x": 450, "y": 80, "w": 120},
        {"id": "teinte", "kind": "field", "var": "s_couleur", "x": 450, "y": 150, "w": 120},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:ecrit=0
        clic:d/b
        voir:d=b
        clic:reel
        touche:Ctrl+A
        taper:7.25
        etat:saisie
        clic:t/trois
        voir:recu=7.25
        attendre:80
        etat:quitte
        clic:t/un
        voir:t=un
        attendre:80
        etat:retour
        clic:choix
        attendre:80
        etat:deplie
        touche:Échap
        appuyer:rang@0.02,0.5
        voir:ecrit=0
        survol:rang@0.26,0.5
        voir:t=deux
        attendre:80
        survol:#fenetre@0.2,0.5
        attendre:120
        etat:tire
        lacher
        attendre:80
        etat:lache
        clic:numero
        touche:Ctrl+A
        taper:0
        touche:Entrée
        voir:t=un
        attendre:80
        etat:chasse
        fermer
    """, vue=vue_seule(tout, elements))
    assert p.code == 0, p.erreurs
    e = {nom: p.etat(nom) for nom in ("saisie", "quitte", "retour", "deplie", "tire", "lache", "chasse")}
    # La saisie : pas encore envoyée, puis prise en quittant ; le clavier est à l'onglet cliqué.
    assert e["saisie"]["said"]["recu"] == "2.5" and "reel = 7.25" not in p.reglages and "réel = 7.25" in p.reglages
    assert e["quitte"]["focus"] == "t/trois" and not {"reel", "rang", "choix", "d"} & set(e["quitte"]["items"])
    # Au retour : la saisie, et l'onglet « b » des onglets du dedans.
    assert e["retour"]["said"]["reel"] == "7.25" and e["retour"]["said"]["d"] == "b" and e["deplie"]["focus"] == "choix"
    # La glissière tirée jusqu'à 1 a montré l'onglet « deux », où elle n'est pas : elle est lâchée, et la souris qui continue
    # ne règle plus rien.
    assert e["tire"]["said"]["ecrit"] == e["lache"]["said"]["ecrit"] == "1" and "rang" not in e["tire"]["items"] and e["tire"]["focus"] == ""
    # L'élément qui chasse son propre onglet, au clavier : le clavier n'est plus à rien.
    assert e["chasse"]["focus"] == "" and "numero" not in e["chasse"]["items"] and e["chasse"]["said"]["t"] == "un"
    assert [r for r in p.reglages if r.startswith("entier")] == ["entier = 0", "entier = 2", "entier = 0", "entier = 1", "entier = 0"], p.reglages


@a_l_ecran
def test_ce_qu_un_conteneur_couvre_et_coupe(tout, ecran, tmp_path):
    """Un conteneur est posé sur ce qui le précède dans la vue, et le couvre : ce qui est dessous ne se voit pas, et ne
    s'atteint pas à travers lui — ni un clic, ni la molette ; ce qui en sort de l'autre côté, oui. C'est vrai aussi d'une
    liste, d'un texte de plusieurs lignes, que Dear ImGui dessine dans une fenêtre à eux : ils restent sous le panneau. Ce
    qui dépasse d'un conteneur est coupé, pour la souris comme pour l'œil. Une liste dépliée, elle, sort du sien."""
    lignes = "taper:une ligne assez longue pour passer dessous\n" + "".join(f"touche:Entrée\ntaper:{k} — une ligne assez longue pour passer dessous\n" for k in range(12))
    elements = [
        {"id": "dessous", "kind": "button", "var": "a_marche", "x": 30, "y": 40, "w": 160, "h": 60, "text": "Dessous", "action": "switch-press"},
        {"id": "liste", "kind": "list", "var": "a_mots", "x": 30, "y": 200, "w": 300, "h": 140},
        {"id": "notes", "kind": "text", "var": "a_notes", "x": 30, "y": 370, "w": 300, "h": 120, "lines": 5},
        panneau("c", 120, 10, 200, 160, text="Couvre"),
        {"id": "depasse", "kind": "button", "var": "a_option", "in": "c", "x": 120, "y": 60, "w": 160, "text": "Dépasse", "action": "switch-press"},
        panneau("d", 180, 220, 100, 250),
        {"id": "choix", "kind": "select", "var": "a_couleur", "in": "d", "x": 8, "y": 206, "w": 84, "hideLabel": True},
        {"id": "sm", "kind": "led", "var": "s_marche", "x": 450, "y": 20}, {"id": "so", "kind": "led", "var": "s_option", "x": 450, "y": 100},
        {"id": "sc", "kind": "field", "var": "s_couleur", "x": 450, "y": 180}, {"id": "nombre", "kind": "field", "var": "a_entier", "x": 450, "y": 260},
    ]
    p = joue(ecran, tmp_path, tout.exe, f"""
        voir:so=vrai
        clic:dessous@0.25,0.5
        voir:sm=vrai
        clic:dessous@0.8,0.5
        attendre:150
        etat:couvert
        clic:depasse@0.1,0.5
        voir:so=faux
        clic:depasse@0.8,0.5
        attendre:150
        etat:coupe
        clic:liste@0.1,0.5
        touche:Ctrl+A
        {lignes}clic:notes@0.1,0.5
        touche:Ctrl+A
        {lignes}clic:nombre
        attendre:200
        capture:avant
        survol:liste@0.7,0.5
        attendre:60
        molette:-3
        attendre:150
        survol:notes@0.7,0.5
        attendre:60
        molette:-3
        attendre:150
        capture:couverts
        survol:liste@0.2,0.5
        attendre:60
        molette:-3
        attendre:150
        survol:notes@0.95,0.5
        attendre:60
        molette:-3
        attendre:150
        capture:defiles
        clic:choix
        attendre:150
        capture:deplie
        touche:Haut
        touche:Entrée
        voir:sc~Rouge
        fermer
    """, vue=vue_seule(tout, elements))
    assert p.code == 0, p.erreurs
    assert [r for r in p.reglages if r.split(" ")[0] in ("marche", "option", "couleur")] == ["marche = true", "option = false", "couleur = 0"], p.reglages
    assert (p.etat("couvert")["said"]["sm"], p.etat("couvert")["focus"]) == ("vrai", "") and (p.etat("coupe")["said"]["so"], p.etat("coupe")["focus"]) == ("faux", "")
    c = themes_de_l_editeur()[0]
    avant, couverts, defiles, deplie = (p.image(nom) for nom in ("avant", "couverts", "defiles", "deplie"))
    # Sous le panneau, rien des lignes de la liste ni du texte : son fond, son trait. De chaque côté, elles se voient.
    dedans = (181, 221, 98, 180)
    assert compte(avant, dedans, c["panel"]) == 98 * 180 and [avant.pixel(x, 300) for x in (179, 180, 181, 278, 279)] != [c["panel"]] * 5 and avant.pixel(180, 300) == avant.pixel(279, 300) == c["ink"]
    gauche, droite = (40, 222, 130, 110), (282, 222, 30, 110)
    texte = lambda image, boite: [image.pixel(i, j) for j in range(boite[1], boite[1] + boite[3]) for i in range(boite[0], boite[0] + boite[2])]  # noqa: E731
    assert compte(avant, gauche, c["ink"], 40) > 100 and compte(avant, droite, c["ink"], 40) > 20
    # La molette au-dessus du panneau ne fait rien défiler de ce qu'il couvre ; à côté, si.
    bas = (40, 392, 130, 90)
    assert texte(couverts, gauche) == texte(avant, gauche) and texte(couverts, bas) == texte(avant, bas)
    assert texte(defiles, gauche) != texte(avant, gauche) and texte(defiles, bas) != texte(avant, bas)
    # La liste dépliée passe par-dessus le bord du panneau où elle est.
    x0, _, x1, y1 = (int(v) for v in p.etat("coupe")["zones"]["choix"])
    assert y1 < 470 and compte(deplie, (x0 + 2, 471, x1 - x0 - 4, 20), c["paper"]) == 0 and compte(avant, (x0 + 2, 471, x1 - x0 - 4, 1), c["paper"]) == 0


@a_l_ecran
def test_un_conteneur_grise_ou_invisible(tout, ecran, tmp_path):
    """Un conteneur grisé l'est avec tout ce qu'il contient, et ce qui s'y règle aussi « grisé » n'est pas pâli deux fois ;
    invisible, il ne se voit pas, ni rien de ce qu'il contient. Dans les deux cas, rien de ce qui est dedans ne s'atteint, ni
    au clic ni au clavier — un onglet non plus —, et ce qui est dessous s'atteint à travers lui. Ses variables sont lues
    quand même."""
    elements = [
        {"id": "b1", "kind": "button", "var": "a_marche", "x": 30, "y": 330, "w": 160, "text": "Dessous", "action": "switch-press"},
        panneau("sur", 20, 300, 220, 100, dimmed=True), {"id": "dessus", "kind": "label", "in": "sur", "x": 10, "y": 60, "text": "Par-dessus"},
        panneau("g", 20, 10, 220, 260, text="Grisé", dimmed=True),
        {"id": "entier", "kind": "field", "var": "a_entier", "in": "g", "x": 10, "y": 50, "w": 90},
        {"id": "double", "kind": "field", "var": "a_entier", "in": "g", "x": 110, "y": 50, "w": 90, "dimmed": True},
        onglets("go", 10, 110, 190, 100, "un", "deux", **{"in": "g"}),
        {"id": "temoin", "kind": "field", "var": "s_entier", "in": "go", "page": "un", "x": 8, "y": 6, "w": 90},
        {"id": "b2", "kind": "button", "var": "a_tenu", "x": 330, "y": 30, "w": 160, "text": "Dessous", "action": "switch-press"},
        onglets("i", 320, 10, 220, 260, "un", "deux", var="a_mot", invisible=True),
        {"id": "option", "kind": "switch", "var": "a_option", "in": "i", "page": "un", "x": 10, "y": 80},
        {"id": "sm", "kind": "led", "var": "s_marche", "x": 600, "y": 20}, {"id": "st", "kind": "led", "var": "s_tenu", "x": 600, "y": 100}, {"id": "so", "kind": "led", "var": "s_option", "x": 600, "y": 180},
        {"id": "regle", "kind": "field", "var": "a_entier", "x": 600, "y": 260, "w": 120},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:temoin=7
        attendre:150
        etat:depart
        capture:depart
        clic:b1
        voir:sm=vrai
        clic:b2
        voir:st=vrai
        clic:entier
        clic:go/deux
        clic:i/deux
        clic:option
        attendre:150
        clic:regle
        touche:Ctrl+A
        taper:12
        touche:Entrée
        voir:temoin=12
        etat:apres
        fermer
    """, vue=vue_seule(tout, elements))
    assert p.code == 0, p.erreurs
    assert p.reglages == ["mot = \"un\"", "marche = true", "maintien = true", "entier = 12", "arrêter = true"], p.reglages
    depart, apres, image = p.etat("depart"), p.etat("apres"), p.image("depart")
    assert depart["stops"] == ["b1", "b2", "regle"] and {"entier", "go/deux", "i/deux", "option"} <= set(depart["zones"])
    assert (apres["said"]["go"], apres["said"]["i"], apres["said"]["option"], apres["said"]["double"]) == ("un", "un", "vrai", "12")
    # Grisé à plat sur le fond de la fenêtre : la surface du panneau, sans couleur et pâlie, et ce qui est dedans pareil.
    c = themes_de_l_editeur()[0]
    papier = c["paper"]
    assert depart["looks"]["g"] == {"dimmed": True, "invisible": False, "flat": True} and depart["looks"]["sur"]["flat"] is False   # posé sur un bouton : par l'opacité
    assert proche(image.pixel(120, 60), grisee(c["panel"], papier)) and proche(image.pixel(20, 150), grisee(c["ink"], papier))
    x, y = (int(v) for v in depart["items"]["entier"]["rect"][:2])
    assert proche(image.pixel(x, y + 34), grisee(c["t-i32"], papier)) and image.pixel(x, y + 34) == image.pixel(x + 100, y + 34) and image.pixel(x + 4, y + 40) == image.pixel(x + 104, y + 40)
    # Invisible : de lui et de ce qu'il contient, rien ; le bouton qui est dessous, entier.
    assert compte(image, (321, 75, 218, 195), papier) == 218 * 195 and image.pixel(330, 45) == nomme(c, "green")
    # Le bouton sous le panneau grisé se voit au travers.
    assert image.pixel(30, 345) != papier and image.pixel(30, 345) != nomme(c, "green")


@a_l_ecran
def test_un_texte_libre_se_replie_au_bord(tout, ecran, tmp_path):
    """Un texte dont on ne règle pas la largeur a celle de son texte, et se replie au bord de ce qui le porte, comme dans la
    page : celui de la fenêtre, celui du panneau où il est. Avec une largeur réglée, c'est elle qui le replie, et il
    dépasse."""
    phrase = "Un texte assez long pour ne pas tenir dans la place qui reste à sa droite"
    elements = [
        {"id": "court", "kind": "label", "x": 20, "y": 20, "text": "Court\nsur deux lignes"},
        {"id": "bord", "kind": "label", "x": 700, "y": 20, "text": phrase},
        panneau("p", 20, 100, 220, 300),
        {"id": "dedans", "kind": "label", "in": "p", "x": 60, "y": 10, "text": phrase},
        {"id": "boite", "kind": "label", "in": "p", "x": 60, "y": 130, "text": phrase, "fill": "#fff3b0"},
        {"id": "large", "kind": "label", "in": "p", "x": 60, "y": 250, "w": 400, "text": phrase},
    ]
    p = joue(ecran, tmp_path, tout.exe, "attendre:150\netat:vu\nfermer", vue=vue_seule(tout, elements))
    assert p.code == 0, p.erreurs
    boites = {nom: e["rect"] for nom, e in p.etat("vu")["items"].items()}
    assert boites["bord"][2] == 200 and boites["bord"][3] in (58.8, 78.4), boites["bord"]              # de x = 700 au bord de la vue, large de 900
    assert boites["dedans"][2] == 158 and boites["dedans"][3] in (78.4, 98) and boites["boite"][2] == 158 and boites["boite"][3] > boites["dedans"][3]
    assert boites["court"][3] == 39.2 and boites["court"][2] < 120 and boites["large"][2] == 400


def onglets_de_bureau(dossier):
    """DemoVueOnglets, copié dans ce dossier, sa fenêtre réglée « de bureau » — rien d'autre n'y change. Rend le projet."""
    d = os.path.join(str(dossier), "DemoVueOnglets")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVueOnglets"), d)
    modele = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
    modele["window"]["kind"] = "desktop"
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), "w", encoding="utf-8") as f:
        json.dump(modele, f, ensure_ascii=False, indent=2)
    return d


@a_l_ecran
def test_l_exemple_a_onglets_dans_une_fenetre_de_bureau(poste, ecran, tmp_path):
    """DemoVueOnglets, l'exemple des conteneurs, dont on règle la fenêtre « de bureau » sans rien y changer d'autre. Le projet
    se vérifie sans une remarque et se compile. Sa fenêtre s'ouvre avec son panneau « Réglages » et ses onglets sur
    « Mesures » ; elle dit son onglet au diagramme, qui mesure aussitôt : la tension suit la consigne, que l'on règle dans
    le panneau ; « Relever » ajoute un relevé. Sur « Relevés », la liste et leur nombre ; le banc ne mesure plus. Revenir à
    « Mesures » reprend, et « Arrêter » ferme la fenêtre avec le programme."""
    d = onglets_de_bureau(tmp_path)
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    v = vue_json(d)
    assert v["desktop"] is True and [(x["id"], x.get("in"), x.get("page")) for x in v["items"]][3:7] == [
        ("tolerance", "reglages", None), ("note", "reglages", None), ("classeur", None, None), ("tension", "classeur", "mesures")]
    assert all("fallback" not in x for x in v["items"])
    p = joue(ecran, tmp_path / "joue", exe, """
        voir:classeur=mesures
        voir:encours=oui
        voir:tours~3
        etat:depart
        clic:consigne@0.8,0.5
        voir:consigne~8
        attendre:400
        etat:regle
        clic:relever
        attendre:300
        clic:classeur/releves
        voir:nombre=1
        voir:encours=non
        attendre:200
        etat:releves
        attendre:500
        etat:arretee
        clic:classeur/mesures
        voir:encours=oui
        clic:arreter
    """)
    assert p.code == 0, p.erreurs
    depart, regle, releves, arretee = (p.etat(nom) for nom in ("depart", "regle", "releves", "arretee"))
    volts = lambda etat, nom: float(re.fullmatch(r"(-?[\d.]+) V", etat["said"][nom]).group(1))  # noqa: E731
    assert abs(volts(depart, "tension") - volts(depart, "consigne")) <= 0.1501 and abs(volts(regle, "tension") - volts(regle, "consigne")) <= 0.1501 and volts(regle, "consigne") > 7.5
    assert {"tension", "voyant", "courbe", "relever"} <= set(depart["items"]) and not {"liste", "nombre"} & set(depart["items"])
    assert {"liste", "nombre", "consigne"} <= set(releves["items"]) and "tension" not in releves["items"] and int(arretee["said"]["tours"]) > int(releves["said"]["tours"])
    assert depart["items"]["reglages"]["hold"] == [21, 89, 248, 340] and depart["items"]["classeur"]["hold"] == [291, 91, 508, 338]
    assert [r.split(" = ")[0] for r in p.reglages if not r.startswith("consigne")] == ["onglet", "relever", "onglet", "onglet", "arrêter"], p.reglages


# ----------------------------------------------------------------------------------------------------------------------
# Une barre de menus : ses titres, la liste qui s'en déroule, la souris, le clavier, et l'article choisi, comme dans la page
# ----------------------------------------------------------------------------------------------------------------------

def menu(ident, titre, *lignes, **reglages):
    """Un menu : son nom, son titre, ses lignes. Une ligne est le nom d'un article — son titre est le même, avec une
    majuscule ; un « ! » à la fin le grise —, « - » pour un séparateur, ou l'article écrit en entier."""
    ecrites = [ligne if isinstance(ligne, dict) else {"sep": True} if ligne == "-" else
               {"id": ligne.rstrip("!"), "title": ligne.rstrip("!").capitalize(), **({"dimmed": True} if ligne.endswith("!") else {})} for ligne in lignes]
    return {"id": ident, "title": titre, **({"items": ecrites} if ecrites else {}), **reglages}


def barre_de_menus(ident, x, y, w, h, menus, **reglages):
    return {"id": ident, "kind": "menu", "x": x, "y": y, **({"w": w} if w else {}), **({"h": h} if h else {}), "menus": menus, **reglages}


MENUS = [menu("fichier", "Fichier", "ouvrir", "enregistrer!", "-", "quitter"), menu("edition", "Édition", "couper", "copier", "coller"),
         menu("grise", "Grisé", "jamais", dimmed=True), menu("aide", "Aide"), menu("vue", "Vue", "zoom")]
AUX_BORDS = [barre_de_menus("haut", 0, 0, 900, 30, MENUS, var="a_mot"), barre_de_menus("bas", 0, 570, 900, 30, MENUS, var="a_mot", dock="bottom"),
             barre_de_menus("gauche", 0, 30, 160, 540, MENUS, var="a_mot", dock="left"), barre_de_menus("droite", 740, 30, 160, 540, MENUS, var="a_mot", dock="right")]
TITRES = ("fichier", "edition", "grise", "aide", "vue")


def menu_et_clavier(etat):
    """D'un relevé : le titre du menu déroulé, ou rien ; ce qui a le clavier, et si cela se voit."""
    return etat["menu"] and etat["menu"]["title"], etat["focus"], etat["focusVisible"]


@a_l_ecran
def test_ce_que_dessine_une_barre_de_menus(tout, ecran, tmp_path):
    """Une barre de menus, aux mesures et aux couleurs de la page (docs/architecture.md, § 4 ; tests/test_ui_vue_menus.py), dans
    les deux thèmes. Couchée : 30 px, dont un trait du côté de l'intérieur ; ses titres se suivent sans vide, larges de leur
    texte et de 12 px de chaque côté. Debout : 160 px, trait compris, des titres de 30 px, et un chevron pour ceux qui se
    déroulent. La liste d'un menu, contre son titre : bordure et marges comprises, 28 px par article, 9 par séparateur, 160
    de large au moins, et son ombre. Ce qu'on règle — les lettres, le fond, le trait, les coins — vaut pour la barre et pour
    ses listes. Sans menu, la barre le dit."""
    jaune = (0xFF, 0xF3, 0xB0)
    elements = [*AUX_BORDS, {"id": "mesure", "kind": "label", "x": 300, "y": 400, "text": "Fichier", "size": 13, "bold": False},
                barre_de_menus("regle", 180, 60, 300, 0, MENUS, size=20, fill="#fff3b0", border="red", borderWidth=4, radius=10, ink="blue"),
                barre_de_menus("debout", 520, 60, 200, 200, MENUS, dock="left", size=20), barre_de_menus("vide", 180, 300, 200, 30, []),
                barre_de_menus("serre", 180, 340, 150, 30, [menu(f"m{k}", "Un menu au titre long") for k in range(4)])]
    for theme, nom in zip(themes_de_l_editeur(), ("clair", "dark")):
        p = joue(ecran, tmp_path / nom, tout.exe, """
            attendre:200
            etat:repos
            capture:repos
            clic:haut/fichier
            survol:haut/ouvrir
            attendre:150
            etat:haut
            capture:haut
            clic:bas/fichier
            attendre:100
            etat:bas
            clic:gauche/fichier
            attendre:100
            etat:gauche
            clic:droite/fichier
            attendre:100
            etat:droite
            clic:regle/fichier
            survol:#fenetre@0.5,0.7
            attendre:150
            etat:regle
            capture:regle
            clic:regle/fichier
            clic:debout/edition
            attendre:100
            etat:debout
            fermer
        """, vue=vue_seule(tout, elements, **({} if nom == "clair" else {"theme": nom})))
        assert p.code == 0, p.erreurs
        repos, image = p.etat("repos"), p.image("repos")
        papier, encre, barre, surface = theme["paper"], theme["ink"], theme["panel-2"], theme["surface"]
        zones = {k: [round(v) for v in z] for k, z in repos["zones"].items()}
        # Couchées, debout : le fond, le trait du côté de l'intérieur.
        assert bandes(image, 0, 40, x=600) == [(barre, 29), (encre, 1), (papier, 10)] and bandes(image, 560, 600, x=600) == [(papier, 10), (encre, 1), (barre, 29)]
        assert bandes(image, 0, 170, y=450) == [(barre, 159), (encre, 1), (papier, 10)] and bandes(image, 730, 900, y=450) == [(papier, 10), (encre, 1), (barre, 159)]
        # Leurs titres, et les lettres de chacun : 13 px, 12 de chaque côté ; un titre grisé est pâli.
        rang = [zones[f"haut/{t}"] for t in TITRES]
        assert rang[0][:2] == [0, 0] and all(z[3] == 29 for z in rang) and all(b[0] == a[2] for a, b in zip(rang, rang[1:]))
        assert abs(rang[0][2] - (repos["items"]["mesure"]["rect"][2] + 24)) <= 1 and [zones[f"bas/{t}"][1::2] for t in TITRES] == [[571, 600]] * 5
        assert [zones[f"gauche/{t}"] for t in TITRES] == [[0, 30 + 30 * k, 159, 60 + 30 * k] for k in range(5)]
        assert [zones[f"droite/{t}"] for t in TITRES] == [[741, 30 + 30 * k, 900, 60 + 30 * k] for k in range(5)]
        lettres = lambda im, zone, couleur, ecart=30: compte(im, (zone[0], zone[1], zone[2] - zone[0], zone[3] - zone[1]), couleur, ecart)  # noqa: E731
        assert lettres(image, rang[0], encre) > 20 and lettres(image, rang[2], encre) == 0 and lettres(image, rang[2], melange(encre, barre, 0.45)) > 10
        # Le chevron d'un menu qui se déroule : au bout de sa ligne à gauche, devant son titre à droite ; « Aide » n'en a pas.
        assert [lettres(image, (136, z[1], 150, z[3]), encre, 90) > 0 for z in (zones[f"gauche/{t}"] for t in TITRES)] == [True, True, False, False, True]
        assert [lettres(image, (753, z[1], 766, z[3]), encre, 90) > 0 for z in (zones[f"droite/{t}"] for t in TITRES)] == [True, True, False, False, True]
        assert repos["menu"] is None and {repos["said"][b] for b in ("haut", "bas", "gauche", "droite")} == {""} and repos["said"]["haut/grise"] == "Grisé (éteint)"
        # Trop de titres pour la barre : ils se serrent, chacun à la mesure du sien. Sans menu : une note.
        serres = [repos["zones"][f"serre/m{k}"] for k in range(4)]
        assert abs(serres[3][2] - 330) <= 1 and max(z[2] - z[0] for z in serres) - min(z[2] - z[0] for z in serres) <= 1
        assert compte(image, (180, 300, 200, 30), theme["slate"], 60) > 20 and image.pixel(370, 310) == barre
        # La liste, sous le titre — au fond de l'encre —, par-dessus le trait : bordure, marge, deux articles, le séparateur,
        # un article, marge, bordure ; et son ombre.
        vu, image = p.etat("haut"), p.image("haut")
        assert vu["menu"] == {"title": "haut/fichier", "list": [0, 29, 160, 132]} and vu["said"]["haut"] == "fichier" and vu["said"]["haut/fichier"] == "Fichier (déroulé)"
        assert image.pixel(rang[0][0] + 4, 4) == encre and lettres(image, rang[0], barre) > 20 and image.pixel(rang[1][0] + 4, 4) == barre
        survole, trait, ombre = melange(encre, surface, 0.14), melange(encre, surface, 0.30), (24, 34, 46) if nom == "clair" else (0, 0, 0)
        lignes = bandes(image, 29, 136, x=150)
        assert lignes[:-2] == [(encre, 1), (surface, 4), (survole, 28), (surface, 32), (trait, 1), (surface, 36), (encre, 1)] and lignes[-2][1] == 3 and proche(lignes[-2][0], melange(ombre, barre, 0.18)), lignes
        cote = bandes(image, 160, 170, y=100)
        assert cote[1:] == [(papier, 7)] and proche(cote[0][0], melange(ombre, papier, 0.18)) and image.pixel(161, 30) == papier, cote
        articles = {a: [round(v) for v in vu["zones"][f"haut/{a}"]] for a in ("ouvrir", "enregistrer", "quitter")}
        assert articles == {"ouvrir": [1, 34, 159, 62], "enregistrer": [1, 62, 159, 90], "quitter": [1, 99, 159, 127]}
        assert lettres(image, articles["quitter"], encre) > 20 and lettres(image, articles["enregistrer"], encre) == 0 and vu["said"]["haut/enregistrer"] == "Enregistrer (éteint)"
        # Vers l'intérieur, à chaque bord : au-dessus du titre en bas, à côté de lui sur les côtés, par-dessus le trait.
        assert [p.etat(b)["menu"]["list"] for b in ("bas", "gauche", "droite")] == [[0, 468, 160, 571], [159, 30, 319, 133], [581, 30, 741, 133]]
        # Réglée : des lettres de 20 px, donc 36 px de barre et 34 par article ; un trait de 4 px ; les coins ; le même fond
        # et les mêmes lettres pour la liste, bordée d'un pixel.
        vu, image, rouge, bleu = p.etat("regle"), p.image("regle"), nomme(theme, "red"), nomme(theme, "blue")
        assert vu["items"]["regle"]["rect"] == [180, 60, 300, 36] and vu["menu"]["list"] == [180, 92, 340, 213]
        assert [image.pixel(400, 59), image.pixel(400, 96), image.pixel(479, 60), image.pixel(479, 95)] == [papier] * 4 and image.pixel(180, 60) == bleu   # les coins ; le titre déroulé, lui, est carré
        assert all(proche(image.pixel(400, y), couleur) for couleur, rangees in ((jaune, (60, 91)), (rouge, (92, 95))) for y in rangees)
        assert all(proche(image.pixel(320, y), couleur) for couleur, rangees in ((rouge, (92, 212)), (jaune, (93, 164, 166, 211)), (melange(bleu, jaune, 0.30), (169,))) for y in rangees)
        assert lettres(image, [round(v) for v in vu["zones"]["regle/quitter"]], bleu) > 30
        debout = {t: [round(v) for v in p.etat("debout")["zones"][f"debout/{t}"]] for t in ("edition", "couper")}
        assert debout == {"edition": [520, 96, 719, 132], "couper": [720, 101, 878, 135]}


@a_l_ecran
@pytest.mark.parametrize("echelle", ["1", "1.138", "1.25", "1.5"])
def test_arrondir_ne_change_que_les_coins(tout, ecran, tmp_path, echelle):
    """Arrondir les coins d'un élément ne change rien d'autre que ses coins, à 100 %, à 125 % et à 150 %, l'échelle de bien des
    portables, comme à une échelle quelconque, celle d'une fenêtre qu'on étire : son trait reste net et de la même épaisseur, son
    fond ne bave pas, et rien ne manque à côté de ses coins droits. Un panneau et son titre, des onglets sur chacun de leurs côtés,
    une barre de menus et la liste qui s'en déroule, un tableur, une barre, un interrupteur à bascule, le cerne du clavier."""
    ronds = {"top": {(0, 0), (1, 0)}, "bottom": {(0, 1), (1, 1)}, "left": {(0, 0), (0, 1)}, "right": {(1, 0), (1, 1)}, "sans": {(0, 0), (1, 0)}}   # les coins d'un onglet

    def vue_a(arrondi):
        coins = {"radius": arrondi} if arrondi else {}
        seul, sans = {"hideLabel": True, **coins}, {"borderWidth": 0, **coins}
        elements = [{"id": "touche", "kind": "button", "var": "a_top", "x": 20, "y": 330, "w": 150, **coins}, {"id": "champ", "kind": "field", "var": "s_entier", "x": 190, "y": 330, "w": 150, **seul},
                    {"id": "non", "kind": "rocker", "var": "a_marche", "x": 20, "y": 270, **seul}, {"id": "oui", "kind": "rocker", "var": "a_option", "x": 190, "y": 270, **seul},
                    {"id": "barre", "kind": "bar", "var": "s_pct", "x": 360, "y": 330, "w": 200, "max": 100, "readout": False, **seul, **sans},
                    {"id": "tableur", "kind": "table", "var": "s_mat", "x": 580, "y": 150, "w": 200, "h": 100, **seul},
                    panneau("panneau", 20, 150, 150, 90, text="Panneau", **coins), panneau("nu", 190, 150, 150, 90, text="Panneau", **sans),
                    barre_de_menus("menus", 360, 150, 200, 0, [menu("m", "Fichier", "ouvrir", "quitter")], **coins)]
        elements += [onglets(cote, 20 + 140 * k, 20, 130, 110, "i", "ii", **({"side": cote, **coins} if cote != "sans" else sans)) for k, cote in enumerate(ronds)]
        return vue_seule(tout, elements, w=800, h=400)

    lus = []
    for arrondi in (0, 6):
        p = joue(ecran, tmp_path / str(arrondi), tout.exe, "attendre:300\ntouche:Tab\nattendre:200\netat:a\ncapture:a\nclic:menus/m\nsurvol:#fenetre@0.99,0.6\nattendre:200\netat:b\ncapture:b\nfermer",
                 vue=vue_a(arrondi), env={"FILAIRE_BUREAU_ECHELLE": echelle})
        lus.append((p.etat("a"), p.etat("b"), p.image("a"), p.image("b")))
    k = float(echelle)
    droit, rond = lus
    assert [e[0]["focus"] for e in lus] == ["touche"] * 2 and all(e[0]["focusVisible"] and e[0]["said"]["barre"] == droit[0]["said"]["barre"] and abs(e[0]["scale"] - k) < 0.01 for e in lus)
    quatre = {(0, 0), (1, 0), (0, 1), (1, 1)}
    boites = {nom: [math.floor(v * k + 0.5) for v in (x, y, x + w, y + h)] for nom in ("touche", "champ", "panneau", "nu", "menus", "tableur", "barre") for x, y, w, h in [rond[0]["items"][nom]["rect"]]}
    boites["barre"][2] = math.floor((rond[0]["items"]["barre"]["rect"][0] + 80) * k + 0.5)     # ce qui la remplit, 40 % de sa longueur
    zones = {nom: [round(v) for v in zone] for nom, zone in rond[0]["zones"].items()}
    a_voir = [*((nom, boite, quatre, int(5 * k), 2) for nom, boite in boites.items()), *((nom, zones[nom], quatre, 1, 2) for nom in ("non", "oui")),
              *((f"{cote}/{nom}", zones[f"{cote}/{nom}"], coins, 0, 2) for cote, coins in ronds.items() for nom in ("i", "ii")), ("la liste", [round(v) for v in rond[1]["menu"]["list"]], quatre, int(5 * k), 3)]
    ecarts = {}
    for nom, (x0, y0, x1, y1), coins, dehors, image in a_voir:
        coin = math.ceil(12 * k)                                                              # un coin : son arrondi, celui du cerne et celui de l'ombre
        for y in range(y0 - dehors, y1 + dehors):
            for x in range(x0 - dehors, x1 + dehors):
                pres = {(a, b) for a in (0, 1) for b in (0, 1) if (x < x0 + coin if a == 0 else x >= x1 - coin) and (y < y0 + coin if b == 0 else y >= y1 - coin)}
                if pres & coins: continue
                if max(abs(u - v) for u, v in zip(droit[image].pixel(x, y), rond[image].pixel(x, y))) > 2: ecarts.setdefault(nom, []).append((x - x0, y - y0))
    assert ecarts == {}, {nom: (len(points), points[:6]) for nom, points in ecarts.items()}
    # Les moitiés d'un interrupteur à bascule vont jusqu'à son trait : aucune ligne du fond entre les deux.
    for _, _, image, _ in lus:
        x0, y0, x1, y1 = zones["oui"]
        assert len({image.pixel(x, (y0 + y1) // 2) for x in range(x1 - math.floor(2 * k + 0.5) - 3, x1)}) == 1


@a_l_ecran
def test_la_liste_d_un_menu_reste_dans_la_fenetre(tout, ecran, tmp_path):
    """La liste d'un menu passe devant tout, et tient dans la fenêtre : aucun panneau ne la coupe, une liste ou un texte à
    plusieurs lignes ne la traverse pas, et ce qu'elle couvre ne voit pas la souris. Là où elle sortirait, elle se retourne de
    l'autre côté du titre ; à défaut, elle est ramenée au bord. Plus haute que les neuf dixièmes de la fenêtre, elle
    défile : à la molette, et d'elle-même jusqu'à l'article où passe le clavier. À une autre échelle, elle suit celle de la
    vue."""
    longue = [menu("court", "Court", "un", "deux"), menu("long", "Long", *(f"a{k}" for k in range(30)))]
    elements = [
        {"id": "marche", "kind": "button", "var": "a_marche", "x": 500, "y": 60, "w": 160, "h": 60, "text": "Dessous", "action": "switch-press"},
        {"id": "mots", "kind": "list", "var": "a_mots", "x": 20, "y": 60, "w": 120, "h": 160}, {"id": "notes", "kind": "text", "var": "a_notes", "x": 150, "y": 60, "w": 200, "h": 160},
        panneau("p", 10, 20, 320, 34), barre_de_menus("dedans", 0, 0, 318, 30, [menu("m", "Dedans", "x1", "x2", "x3", "x4")], **{"in": "p"}),
        barre_de_menus("bord", 700, 20, 200, 30, [menu("n", "Un titre assez long", "y1"), menu("o", "Bord", {"id": "y2", "title": "Un article large de plus de deux cents pixels"})]),
        barre_de_menus("pied", 400, 540, 200, 30, [menu("q", "Pied", "z1", "z2", "z3")]), barre_de_menus("tete", 400, 200, 100, 30, longue, dock="bottom"),
        barre_de_menus("est", 780, 300, 120, 100, [menu("r", "Est", "w1")], dock="left"), barre_de_menus("ouest", 0, 300, 120, 100, [menu("s", "Ouest", "v1")], dock="right"),
        barre_de_menus("longue", 500, 20, 150, 30, longue),
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        attendre:200
        clic:dedans/m
        attendre:100
        etat:dedans
        capture:dedans
        clic:dedans/x3
        clic:longue/court
        clic:longue/deux
        attendre:100
        etat:couvert
        clic:bord/o
        attendre:100
        etat:bord
        clic:pied/q
        attendre:100
        etat:pied
        clic:tete/long
        attendre:100
        etat:tete
        clic:est/r
        attendre:100
        etat:est
        clic:ouest/s
        attendre:100
        etat:ouest
        clic:longue/long
        survol:longue/a5
        attendre:100
        etat:longue
        molette:3
        attendre:150
        etat:molette
        touche:Bas
        touche:Haut
        attendre:150
        etat:fond
        touche:Début
        attendre:150
        etat:debut
        touche:Échap
        taille:450x300
        attendre:250
        clic:bord/o
        attendre:100
        etat:petite
        taille:1080x720
        attendre:250
        clic:pied/q
        attendre:100
        etat:grande
        fermer
    """, vue=vue_seule(tout, elements))
    assert p.code == 0 and p.reglages == ["arrêter = true"], p.erreurs    # le bouton sous « Deux » n'a rien vu
    listes = {nom: p.etat(nom)["menu"]["list"] for nom in ("dedans", "bord", "pied", "tete", "est", "ouest", "longue", "petite", "grande")}
    # Dans un panneau de 34 px de haut : la liste en sort, entière, devant la liste et le texte.
    vu, image, theme = p.etat("dedans"), p.image("dedans"), themes_de_l_editeur()[0]
    assert vu["items"]["p"]["hold"] == [11, 21, 318, 32] and listes["dedans"] == [11, 50, 171, 172]
    assert bandes(image, 50, 172, x=165) == [(theme["ink"], 1), (theme["surface"], 120), (theme["ink"], 1)]
    assert p.etat("couvert")["menu"] is None and p.etat("couvert")["focus"] == "longue/court"
    # Au bord droit : ramenée dedans. Au pied : retournée au-dessus. Une barre du bas qui est en haut : sa longue liste ne tient ni
    # au-dessus ni en dessous, elle est ramenée. Sur les côtés : retournée.
    assert listes["bord"][2] == 900 and listes["bord"][1] == 49 and 560 < listes["bord"][0] < 640
    assert listes["pied"][1:] == [446, listes["pied"][0] + 160, 540] and listes["pied"][0] == 400 and listes["tete"][1::2] == [0, 540]
    assert listes["est"] == [620, 300, 780, 338] and listes["ouest"] == [120, 300, 280, 338]
    # Trente articles : 540 px, les neuf dixièmes de 600. La molette ; le clavier la ramène à l'article où il passe.
    haut = lambda etat, cle: p.etat(etat)["zones"][cle][1]  # noqa: E731
    assert listes["longue"][3] - listes["longue"][1] == 540 and haut("longue", "longue/a0") == listes["longue"][1] + 5 and haut("molette", "longue/a0") < haut("longue", "longue/a0") - 40
    fond, debut = p.etat("fond"), p.etat("debut")
    # Aux deux bouts de la liste, sa marge et sa bordure se voient avec l'article : 5 px, comme dans la page.
    assert fond["focus"] == "longue/a29" and fond["zones"]["longue/a29"][3] == listes["longue"][3] - 5
    assert debut["focus"] == "longue/a0" and debut["zones"]["longue/a0"][1] == listes["longue"][1] + 5
    # À la moitié, à une fois et un cinquième.
    petite, grande = p.etat("petite"), p.etat("grande")
    assert petite["scale"] == 0.5 and listes["petite"][2] == 450 and listes["petite"][3] - listes["petite"][1] == 20 and grande["scale"] == 1.2
    assert listes["grande"] == [480, 535, 672, 648] and 33 <= grande["zones"]["pied/z2"][3] - grande["zones"]["pied/z2"][1] <= 34


@a_l_ecran
def test_un_menu_a_la_souris(tout, ecran, tmp_path):
    """Un clic sur un titre déroule son menu, un autre le referme ; un menu déroulé, passer sur un autre titre déroule le sien
    — un titre grisé n'y change rien, un titre sans article referme tout. Choisir un article referme son menu, rend le
    clavier à son titre, et donne son nom à la variable de la barre, à chaque fois : deux fois le même, deux réglages. Un
    article grisé, un séparateur, le reste de la barre ne choisissent rien : le menu reste, et son titre reprend le clavier.
    Un appui ailleurs le referme, et va aussi à ce qu'il vise. Du doigt, rien ne survole : le menu qu'on touche se déroule,
    et ne se referme pas aussitôt."""
    p = joue(ecran, tmp_path, tout.exe, """
        clic:haut/fichier
        attendre:80
        etat:ouvert
        survol:haut/edition
        attendre:80
        etat:voisin
        survol:haut/grise
        attendre:80
        etat:grise
        survol:haut/aide
        attendre:80
        etat:aide
        clic:haut/fichier
        clic:haut/fichier
        attendre:80
        etat:referme
        clic:haut/fichier
        clic:haut/enregistrer
        attendre:80
        etat:eteint
        touche:Bas
        clic:haut/enregistrer@0.5,1.1
        attendre:80
        etat:separateur
        touche:Bas
        clic:#fenetre@0.7,0.02
        attendre:80
        etat:reste
        appuyer:haut/ouvrir
        survol:haut/quitter
        lacher
        attendre:80
        etat:glisse
        clic:haut/quitter
        attendre:80
        etat:choisi
        clic:haut/fichier
        clic:haut/quitter
        clic:haut/aide
        voir:mot=aide
        clic:haut/edition
        clic:option
        voir:oui=faux
        etat:ailleurs
        clic:haut/edition
        clic:#fenetre@0.5,0.7
        attendre:80
        etat:nulle
        toucher:haut/fichier
        attendre:80
        toucher:haut/edition
        attendre:80
        etat:doigt
        toucher:haut/copier
        voir:mot=copier
        etat:touche
        fermer
    """, vue=vue_seule(tout, [barre_de_menus("haut", 0, 0, 900, 30, MENUS, var="a_mot"), {"id": "mot", "kind": "text", "var": "s_mot", "x": 300, "y": 100},
                              {"id": "option", "kind": "switch", "var": "a_option", "x": 300, "y": 200}, {"id": "oui", "kind": "led", "var": "s_option", "x": 300, "y": 300}]))
    assert p.code == 0 and p.reglages == [f'mot = "{m}"' for m in ("quitter", "quitter", "aide")] + ["option = false"] + ['mot = "copier"', "arrêter = true"], p.reglages
    vu = lambda nom: menu_et_clavier(p.etat(nom))  # noqa: E731
    assert [vu(nom) for nom in ("ouvert", "voisin", "grise", "aide", "referme")] == [
        ("haut/fichier", "haut/fichier", False), ("haut/edition", "haut/edition", False), ("haut/edition", "haut/edition", False), (None, "haut/aide", False), (None, "haut/fichier", False)]
    assert [vu(nom) for nom in ("eteint", "separateur", "reste")] == [("haut/fichier", "haut/fichier", False)] * 3
    assert vu("glisse") == ("haut/fichier", "haut/ouvrir", False) and vu("choisi") == (None, "haut/fichier", False)
    assert vu("ailleurs") == (None, "option", False) and vu("nulle") == (None, "", False)
    assert vu("doigt") == ("haut/edition", "haut/edition", False) and vu("touche") == (None, "haut/edition", False)


# Les touches, une à une, à chaque bord : le titre du menu déroulé après chacune, et ce qui a le clavier. Jouées dans la page
# aussi, où elles donnent la même suite.
TOUCHES = {
    "haut": [("Droite", "", "edition"), ("Droite", "", "aide"), ("Droite", "", "vue"), ("Droite", "", "fichier"), ("Gauche", "", "vue"), ("Début", "", "fichier"), ("Haut", "", "fichier"),
             ("Bas", "fichier", "ouvrir"), ("Bas", "fichier", "quitter"), ("Bas", "fichier", "ouvrir"), ("Haut", "fichier", "quitter"), ("Début", "fichier", "ouvrir"), ("Fin", "fichier", "quitter"),
             ("Droite", "edition", "couper"), ("Droite", "", "aide"), ("Fin", "", "vue"), ("Entrée", "vue", "zoom"), ("Gauche", "", "aide"), ("Gauche", "", "edition"), ("Espace", "edition", "couper"),
             ("Échap", "", "edition"), ("Bas", "edition", "couper"), ("Bas", "edition", "copier"), ("Entrée", "", "edition")],
    "gauche": [("Bas", "", "edition"), ("Bas", "", "aide"), ("Haut", "", "edition"), ("Gauche", "", "edition"), ("Droite", "edition", "couper"), ("Droite", "edition", "couper"), ("Haut", "edition", "coller"),
               ("Gauche", "", "edition"), ("Entrée", "edition", "couper"), ("Échap", "", "edition"), ("Fin", "", "vue"), ("Bas", "", "fichier"), ("Droite", "fichier", "ouvrir"), ("Fin", "fichier", "quitter"), ("Espace", "", "fichier")],
    "droite": [("Bas", "", "edition"), ("Droite", "", "edition"), ("Gauche", "edition", "couper"), ("Bas", "edition", "copier"), ("Droite", "", "edition"), ("Bas", "", "aide"), ("Gauche", "", "aide"), ("Entrée", "", "aide")],
    "bas": [("Bas", "", "fichier"), ("Haut", "fichier", "quitter"), ("Bas", "fichier", "ouvrir"), ("Gauche", "vue", "zoom"), ("Droite", "fichier", "ouvrir"), ("Échap", "", "fichier")],
}


@a_l_ecran
def test_un_menu_au_clavier(tout, ecran, tmp_path):
    """Chaque titre est un arrêt de la touche Tab, au rang de sa barre. Le long de la barre, les flèches passent d'un titre à
    l'autre, en rond et sans s'arrêter à celui qui est grisé ; celle qui pointe vers l'intérieur déroule le menu — sur son
    dernier article, pour une barre du bas. Haut et Bas parcourent les articles, sans les séparateurs ni ce qui est grisé ;
    Début et Fin vont aux bouts ; Gauche et Droite, sur une barre couchée, passent au menu voisin. Entrée et Espace
    choisissent, ou déroulent, ou referment ; Échap referme et rend le clavier au titre. Tab referme, puis passe à ce qui
    suit la barre. Une touche tenue avec Ctrl n'est pas pour elle."""
    scenario = "attendre:150\n"
    for barre, touches in TOUCHES.items():
        scenario += f"clic:avant_{barre}\ntouche:Tab\nvoir:#clavier={barre}/fichier\n"
        for k, (touche, _, _) in enumerate(touches):
            scenario += f"touche:{touche}\nattendre:60\netat:{barre}{k}\n"
    scenario += """
        clic:avant_haut
        touche:Tab
        touche:Ctrl+Bas
        attendre:60
        etat:ctrl
        touche:Bas
        touche:Bas
        touche:Tab
        attendre:60
        etat:tab
        touche:Maj+Tab
        attendre:60
        etat:majtab
        touche:Bas
        touche:Maj+Tab
        attendre:60
        etat:remonte
        touche:Début
        touche:Entrée
        touche:Maj+Tab
        attendre:60
        etat:dernier
        fermer
    """
    champs = [{"id": f"avant_{b}", "kind": "check", "var": "a_option", "x": 300, "y": 100 + 60 * k, "tab": 2 * k + 1} for k, b in enumerate(TOUCHES)]
    p = joue(ecran, tmp_path, tout.exe, scenario, vue=vue_seule(tout, [{**e, "tab": 2 * list(TOUCHES).index(e["id"]) + 2} for e in AUX_BORDS] + champs), delai=120)
    assert p.code == 0, p.erreurs
    for barre, touches in TOUCHES.items():
        for k, (touche, deroule, clavier) in enumerate(touches):
            assert menu_et_clavier(p.etat(f"{barre}{k}")) == (f"{barre}/{deroule}" if deroule else None, f"{barre}/{clavier}", True), (barre, k, touche)
    assert [r for r in p.reglages if r.startswith("mot")] == ['mot = "copier"', 'mot = "quitter"', 'mot = "aide"'], p.reglages
    assert p.etat("ctrl")["menu"] is None and p.etat("ctrl")["focus"] == "haut/fichier"
    assert [s for s in p.etat("ctrl")["stops"] if s.startswith("haut/")] == [f"haut/{t}" for t in TITRES if t != "grise"]
    # D'un article, Tab va à ce qui suit la barre ; Maj+Tab, au dernier de ses titres. D'un titre, à ce qui est de part et d'autre.
    assert [menu_et_clavier(p.etat(nom)) for nom in ("tab", "majtab", "remonte", "dernier")] == [(None, "avant_gauche", True)] + [(None, "haut/vue", True)] * 3


@a_l_ecran
def test_un_menu_mene_a_un_ecran(tout, ecran, tmp_path):
    """Un article, un titre sans article mènent à un écran (« to ») comme un bouton d'écran, et disent aussi leur nom à la
    variable : un écran par son nom, le suivant, le précédent. Celui de l'écran qu'on voit est marqué — un titre au fond de
    l'encre, un article en gras — ; il est grisé s'il ne mène nulle part, ou tant qu'un indicateur choisit seul l'écran. Ce
    qui disparaît avec son écran quand on le quitte — la barre, un bouton d'écran — rend le clavier."""
    ecrans = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}, {"id": "trois", "title": "Trois"}]
    aller = [menu("aller", "Aller", {"id": "a1", "title": "Au premier", "to": "un"}, {"id": "a2", "title": "Au deuxième", "to": "deux"}, {"id": "perdu", "title": "Nulle part", "to": "quatre"},
                  {"id": "avant", "title": "Précédent", "to": "-1"}, {"id": "apres", "title": "Suivant", "to": "+1"}, "libre"), menu("t3", "Trois", to="trois")]
    elements = [barre_de_menus("m", 0, 0, 900, 30, aller, var="a_mot"), barre_de_menus("ici", 200, 100, 160, 100, [menu("retour", "Retour", {"id": "r1", "title": "Au premier", "to": "un"})], dock="left", screen="trois"),
                {"id": "vers", "kind": "goto", "to": "deux", "x": 20, "y": 100, "w": 120, "screen": "un"}]
    p = joue(ecran, tmp_path / "libre", tout.exe, """
        clic:m/aller
        attendre:80
        etat:depart
        capture:depart
        clic:m/a2
        voir:#ecran=deux
        clic:m/aller
        clic:m/apres
        voir:#ecran=trois
        attendre:80
        etat:trois
        capture:trois
        clic:m/aller
        attendre:80
        etat:bout
        clic:ici/retour
        clic:ici/r1
        voir:#ecran=un
        attendre:80
        etat:partie
        touche:Entrée
        clic:vers
        voir:#ecran=deux
        attendre:80
        etat:bouton
        fermer
    """, vue=vue_seule(tout, elements, screens=ecrans))
    assert p.code == 0 and p.reglages == ['mot = "a2"', 'mot = "apres"', "arrêter = true"], p.erreurs
    dits = lambda etat: {k.split("/")[1]: v for k, v in p.etat(etat)["said"].items() if k.startswith("m/")}  # noqa: E731
    assert dits("depart") == {"aller": "Aller (déroulé)", "t3": "Trois", "a1": "Au premier (montré)", "a2": "Au deuxième", "perdu": "Nulle part (éteint)", "avant": "Précédent (éteint)", "apres": "Suivant", "libre": "Libre"}
    assert dits("trois") == {"aller": "Aller", "t3": "Trois (montré)"} and {**dits("bout"), "aller": ""} == {
        "aller": "", "t3": "Trois (montré)", "a1": "Au premier", "a2": "Au deuxième", "perdu": "Nulle part (éteint)", "avant": "Précédent", "apres": "Suivant (éteint)", "libre": "Libre"}
    encre, x = themes_de_l_editeur()[0]["ink"], round(p.etat("trois")["zones"]["m/t3"][0]) + 4
    assert p.image("trois").pixel(x, 4) == encre != p.image("depart").pixel(x, 4)
    gras = [compte(p.image("depart"), (z[0], z[1], z[2] - z[0], z[3] - z[1]), encre, 60) for z in ([round(v) for v in p.etat("depart")["zones"][f"m/{a}"]] for a in ("a1", "a2"))]
    assert gras[0] > gras[1] * 0.95, gras   # « Au premier », en gras, n'a pas moins d'encre que « Au deuxième », plus long
    assert p.etat("partie")["focus"] == "" == p.etat("bouton")["focus"] and p.etat("partie")["menu"] is None and p.etat("partie")["screen"] == "un"

    # Un indicateur choisit l'écran : ce qui mène ailleurs est grisé, ce qui n'y mène pas se choisit encore.
    p = joue(ecran, tmp_path / "indicateur", tout.exe, "clic:m/aller\nattendre:80\netat:vu\nclic:m/a1\nattendre:80\nclic:m/aller\nclic:m/libre\nattendre:80\netat:reste\nfermer",
             vue=vue_seule(tout, elements, screens=ecrans, screen="s_entier"))
    assert p.code == 0 and p.reglages == ['mot = "a1"', 'mot = "libre"', "arrêter = true"] and p.etat("vu")["screen"] == p.etat("reste")["screen"], p.erreurs


@a_l_ecran
def test_ce_qui_referme_un_menu(tout, ecran, tmp_path):
    """Une barre grisée ne s'atteint pas : ni sa souris, ni son clavier, et ce qui est dessous s'atteint à travers elle ; une
    barre invisible de même, qui ne se voit pas ; ce que couvre une barre ordinaire ne s'atteint pas. La fenêtre qui change
    de taille, la vue qui défile referment un menu ; un article qui avait le clavier s'en va avec sa liste : le clavier n'est
    plus à rien, et Tab repart de sa barre. Le diagramme fini, les menus se déroulent encore, et mènent aux écrans ; plus rien
    n'est réglé. Les noms pris deux fois dans une barre, les menus sans nom sont écartés, comme dans la page."""
    dessous = lambda ident, var_, y: {"id": ident, "kind": "button", "var": var_, "x": 420, "y": y, "w": 120, "h": 50, "text": "Dessous", "action": "switch-press"}  # noqa: E731
    elements = [
        dessous("b1", "a_marche", 100), barre_de_menus("grisee", 400, 110, 300, 30, MENUS, var="a_mot", dimmed=True), dessous("b2", "a_tenu", 200), barre_de_menus("cachee", 400, 210, 300, 30, MENUS, var="a_mot", invisible=True),
        dessous("b3", "a_option", 300), barre_de_menus("devant", 400, 310, 300, 30, MENUS, var="a_mot"),
        barre_de_menus("ordre", 0, 400, 400, 30, [menu("m", "Premier", "x", "x", "m", "y"), menu("m", "Le même"), menu("x", "Pris"), {"title": "Sans nom"}, "rien", menu("n", "", {"id": "z"}, {"title": "Sans nom"})]),
        {"id": "arreter", "kind": "button", "var": "arreter", "x": 40, "y": 100, "w": 120}, barre_de_menus("m", 0, 0, 900, 30, [menu("un", "Un", "premier"), menu("aller", "Aller", {"id": "a2", "title": "Deux", "to": "deux"})], var="a_mot")]
    ecrans = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]
    p = joue(ecran, tmp_path / "gestes", tout.exe, """
        attendre:150
        etat:depart
        capture:depart
        clic:b1
        clic:b2
        clic:devant/aide
        attendre:80
        etat:atteints
        clic:m/un
        attendre:80
        taille:880x590
        attendre:250
        etat:taille
        clic:m/un
        touche:Bas
        attendre:80
        etat:article
        taille:900x600
        attendre:250
        etat:parti
        touche:Maj+Tab
        attendre:80
        etat:repart
        clic:ordre/m
        attendre:80
        etat:ordre
        clic:arreter
        voir:#fin=1
        clic:m/un
        attendre:80
        etat:fini
        clic:m/premier
        clic:m/aller
        clic:m/a2
        voir:#ecran=deux
        fermer
    """, vue=vue_seule(tout, elements, screens=ecrans))
    assert p.code == 0 and p.reglages == ["marche = true", "maintien = true", 'mot = "aide"', "arrêter = true (armé)"], p.reglages
    depart, image = p.etat("depart"), p.image("depart")
    assert not [s for s in depart["stops"] if s.startswith(("grisee/", "cachee/"))] and [s for s in depart["stops"] if s.startswith("devant/")] == [f"devant/{t}" for t in TITRES if t != "grise"]
    c = themes_de_l_editeur()[0]
    assert proche(image.pixel(650, 120), grisee(c["panel-2"], c["paper"]), 2) and image.pixel(650, 220) == c["paper"] and image.pixel(650, 320) == c["panel-2"]
    assert p.etat("atteints")["focus"] == "devant/aide"
    assert [menu_et_clavier(p.etat(nom))[:2] for nom in ("taille", "article", "parti", "repart")] == [(None, "m/un"), ("m/un", "m/premier"), (None, ""), (None, "m/aller")]
    ordre = p.etat("ordre")
    assert {k: v for k, v in ordre["said"].items() if k.startswith("ordre/")} == {"ordre/m": "Premier (déroulé)", "ordre/x": "X", "ordre/y": "Y", "ordre/n": "n"} and ordre["menu"]["list"][3] - ordre["menu"]["list"][1] == round(66 * ordre["scale"])
    assert p.etat("fini")["ended"] is True and p.etat("fini")["menu"]["title"] == "m/un"

    # La vue défile (à sa taille, dans une fenêtre plus petite) : la liste ne reste pas où elle était.
    p = joue(ecran, tmp_path / "defile", tout.exe, "taille:500x300\nattendre:250\nclic:m/un\nattendre:80\netat:avant\nsurvol:#fenetre@0.5,0.8\nmolette:3\nattendre:200\netat:apres\nfermer",
             vue=vue_seule(tout, elements, fit="fixed"))
    assert p.code == 0 and p.etat("avant")["menu"]["title"] == "m/un" and p.etat("apres")["menu"] is None and p.etat("apres")["origin"] != p.etat("avant")["origin"], p.erreurs


@avec_xdotool
def test_un_menu_et_de_vrais_evenements(tout, ecran, tmp_path):
    """La souris et le clavier du système (xdotool) : un clic déroule un menu, un autre choisit un article. Une autre fenêtre
    qui prend la main referme le menu déroulé, comme dans la page : le titre garde le clavier, un article qui disparaît avec
    sa liste ne le garde pas. La fenêtre revenue devant, rien ne se rouvre seul."""
    elements = [barre_de_menus("m", 0, 0, 900, 30, [menu("un", "Un", "premier", "second"), menu("deux", "Deux", "autre")], var="a_mot")]
    vue_ = vue_seule(tout, elements)
    lance = Lance(ecran, tmp_path / "vrai", tout.exe, """
        voir:m/un=Un
        attendre:300
        etat:pret
        voir:m/un~déroulé
        attendre:100
        etat:deroule
        voir:#clavier=m/un
        voir:m/un=Un
        etat:choisi
        voir:m/un~déroulé
        etat:encore
        voir:m/un=Un
        attendre:100
        etat:perdu
        voir:m/deux~déroulé
        voir:#clavier=m/autre
        etat:article
        voir:m/deux=Deux
        attendre:100
        etat:perdue
        attendre:30000
    """, vue=vue_)
    autres = []

    def passe_derriere(nom):
        """Une autre fenêtre s'ouvre, et prend la main."""
        autres.append(Lance(ecran, tmp_path / nom, tout.exe, "voir:m/un=Un\nattendre:100\netat:la\nattendre:30000", vue=vue_))
        autres[-1].etat("la")

    try:
        pret = lance.etat("pret")
        fenetre = lance.fenetre("Tout")
        lance.clic(fenetre, pret, "m/un")
        lance.clic(fenetre, lance.etat("deroule"), "m/premier")
        choisi = lance.etat("choisi")
        lance.clic(fenetre, pret, "m/un")
        encore = lance.etat("encore")
        passe_derriere("autre")
        perdu = lance.etat("perdu")
        lance.x("windowactivate", "--sync", fenetre)
        lance.x("key", "Right")
        lance.x("key", "Down")
        article = lance.etat("article")
        passe_derriere("encore une autre")
        perdue = lance.etat("perdue")
        for x in autres:
            x.tue()
        lance.x("windowactivate", "--sync", fenetre)
        lance.x("key", "alt+F4")
        p = lance.finit(30)
    finally:
        for x in (lance, *autres):
            x.tue()
    assert p.code == 0 and p.reglages == ['mot = "premier"', "arrêter = true"], p.reglages
    assert [menu_et_clavier(e)[:2] for e in (choisi, encore, perdu, article, perdue)] == [(None, "m/un"), ("m/un", "m/un"), (None, "m/un"), ("m/deux", "m/autre"), (None, "")]


def menus_de_bureau(dossier):
    """DemoVueMenus, copié dans ce dossier, sa fenêtre réglée « de bureau » — rien d'autre n'y change. Rend le projet."""
    d = os.path.join(str(dossier), "DemoVueMenus")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVueMenus"), d)
    fenetre_de(d, kind="desktop")
    return d


@a_l_ecran
def test_l_exemple_a_menus_dans_une_fenetre_de_bureau(poste, ecran, tmp_path):
    """DemoVueMenus, l'exemple des barres de menus, dont on règle la fenêtre « de bureau » sans rien y changer d'autre. Le projet
    se vérifie sans une remarque et se compile. Ses deux barres règlent la même variable, que le diagramme lit puis vide :
    « Ajouter 1 », « Retirer 1 », « Remettre à zéro » font ce qu'ils disent, d'un menu déroulé comme d'un titre cliqué, à la
    souris comme au clavier ; l'article grisé n'y peut rien ; « Quitter » finit le programme et ferme la fenêtre."""
    d = menus_de_bureau(tmp_path)
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    v = vue_json(d)
    assert v["desktop"] is True and [(x["id"], x["kind"]) for x in v["items"]][:2] == [("menus", "menu"), ("cote", "menu")] and all("fallback" not in x for x in v["items"])
    p = joue(ecran, tmp_path / "joue", exe, """
        voir:valeur=0
        attendre:150
        capture:depart
        clic:menus/compteur
        clic:menus/plus
        voir:valeur=1
        voir:dernier=plus
        clic:cote/plus
        voir:valeur=2
        clic:cote/plus
        voir:valeur=3
        clic:cote/moins
        voir:valeur=2
        etat:compte
        clic:menus/fichier
        clic:menus/enregistrer
        attendre:200
        etat:grise
        touche:Droite
        touche:Bas
        touche:Fin
        touche:Entrée
        voir:valeur=0
        voir:dernier=zero
        clic:cote/autres
        attendre:100
        etat:autres
        clic:cote/quitter
    """)
    assert p.code == 0 and p.reglages == [f'choix = "{c}"' for c in ("plus", "plus", "plus", "moins", "zero", "quitter")], p.reglages
    compte_, grise, autres = p.etat("compte"), p.etat("grise"), p.etat("autres")
    assert compte_["said"]["recus"] == "4" == grise["said"]["recus"] and grise["menu"]["title"] == "menus/fichier" and autres["menu"] == {"title": "cote/autres", "list": [159, 90, 319, 165]}


@avec_sdl
def diagramme_des_conteneurs(dossier):
    """À chaque tour, des nœuds « Propriétés » écrivent « invisible » au panneau « boite », dès que le fichier « saisie.json »
    existe dans le dossier et tant que « r1 » est faux ; « grisé » à la barre « menus », de même avec « deroule.json » et
    « r2 » ; « invisible » aux onglets « classeur », avec « tenu.json » et « r3 » ; et, au panneau encore, son titre (« titre »)
    et sa place (« gauche »). Ces fichiers sont des relevés du scénario : lui seul dit quand, sans un geste de plus dans la
    fenêtre. « écho » recopie « mot », et « dit » recopie « tenir »."""
    dedans, fils = [], []
    for k, (fichier, cible, cle) in enumerate((("saisie.json", "boite", "=invisible"), ("deroule.json", "menus", "=dimmed"), ("tenu.json", "classeur", "=invisible")), 1):
        y = 20 + 110 * k
        dedans += [const(f"f{k}", "string", os.path.join(str(dossier), fichier), 20, y), node(f"x{k}", "file.exists", 160, y), rd(f"rr{k}", f"r{k}", 20, y + 50),
                   node(f"n{k}", "bool.not", 160, y + 50), node(f"a{k}", "bool.and", 300, y + 20), prop(f"P{k}", 420, y + 20, [cle], {"element": cible})]
        fils += [wire(10 * k + 1, (f"f{k}", "out"), (f"x{k}", "p")), wire(10 * k + 2, (f"x{k}", "file"), (f"a{k}", "x")), wire(10 * k + 3, (f"rr{k}", "out"), (f"n{k}", "x")),
                 wire(10 * k + 4, (f"n{k}", "out"), (f"a{k}", "y")), wire(10 * k + 5, (f"a{k}", "out"), (f"P{k}", cle))]
    dedans += [rd("rt", "titre", 20, 20), rd("rg", "gauche", 20, 70), prop("PT", 200, 20, ["=text", "=x"], {"element": "boite"}), rd("rm", "mot", 560, 20), wr("we", "echo", 680, 20),
               rd("rh", "tenir", 560, 90), wr("wd", "dit", 680, 90)]
    fils += [wire(60, ("rt", "out"), ("PT", "=text")), wire(61, ("rg", "out"), ("PT", "=x")), wire(62, ("rm", "out"), ("we", "in")), wire(63, ("rh", "out"), ("wd", "in"))]
    variables = [var(f"r{k}", f"r{k}", "bool", "in", False) for k in (1, 2, 3)] + [
        var("titre", "titre", "string", "in", "Panneau"), var("gauche", "gauche", "i32", "in", 20), var("mot", "mot", "string", "in", "abc"), var("tenir", "tenir", "bool", "in", False),
        var("choix", "choix", "string", "in", ""), var("stop", "stop", "bool", "in", False), var("echo", "écho", "string", "out", ""), var("dit", "dit", "bool", "out", False),
        var("tours", "tours", "i32", "out", 0)]
    return [tourne_des_proprietes(dedans, fils)], [], variables


def elements_des_conteneurs():
    """Sa vue : une barre de menus, un panneau où l'on écrit, des onglets où l'on tient un bouton, et de quoi les commander."""
    return [{"id": "menus", "kind": "menu", "var": "choix", "x": 0, "y": 0, "w": 640, "h": 30, "menus": [
                {"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir"}, {"id": "quitter", "title": "Quitter"}]}, {"id": "aide", "title": "Aide"}]},
            {"id": "boite", "kind": "panel", "x": 20, "y": 50, "w": 240, "h": 120, "text": "Panneau"},
            {"id": "mot", "kind": "text", "in": "boite", "var": "mot", "x": 10, "y": 10, "w": 160},
            {"id": "classeur", "kind": "tabs", "x": 380, "y": 50, "w": 240, "h": 120, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
            {"id": "tenir", "kind": "button", "in": "classeur", "page": "un", "var": "tenir", "x": 10, "y": 10, "w": 120, "action": "switch-hold"},
            *({"id": f"r{k}", "kind": "switch", "var": f"r{k}", "x": 20 + 130 * k, "y": 190} for k in (1, 2, 3)),
            {"id": "titre", "kind": "text", "var": "titre", "x": 20, "y": 260, "w": 160}, {"id": "gauche", "kind": "field", "var": "gauche", "x": 200, "y": 260, "w": 100},
            {"id": "echo", "kind": "text", "var": "echo", "x": 320, "y": 260, "w": 140}, {"id": "dit", "kind": "led", "var": "dit", "x": 500, "y": 260}]


@a_l_ecran
def test_un_conteneur_que_le_diagramme_regle(poste, ecran, tmp_path):
    """Le nœud « Propriétés » règle aussi un panneau, des onglets, une barre de menus, et ce qu'ils tiennent les suit. Un
    élément que le diagramme cache avec son panneau pendant qu'on y écrit finit comme s'il perdait le clavier : sa saisie est
    prise ; le panneau revenu, le clavier n'y est pas. Une barre grisée pendant qu'un de ses menus est déroulé le referme sans
    rien choisir, et ne se déroule plus ; rallumée, elle sert de nouveau. Un bouton qu'on tient dans des onglets que le
    diagramme cache est relâché. Un titre, une place écrits au panneau : il se redessine, et emporte ce qu'il contient."""
    dossier = tmp_path / "regles"
    d = vue(projet(str(tmp_path), {"Main": diagramme_des_conteneurs(dossier)}, nom="Regles"),
            {"format": 6, "window": {"title": "Règles", "w": 640, "h": 340, "kind": "desktop", "stop": "stop"}, "items": elements_des_conteneurs()}, {})
    exe = construit(poste, d)
    p = joue(ecran, dossier, exe, """
        voir:echo=abc
        attendre:100
        etat:avant
        capture:avant
        clic:mot
        touche:Ctrl+A
        taper:xyz
        etat:saisie
        voir:echo=xyz
        attendre:100
        etat:cache
        capture:cache
        taper:w
        touche:Entrée
        clic:r1
        attendre:150
        etat:rendu
        clic:menus/fichier
        touche:Bas
        attendre:80
        etat:deroule
        attendre:300
        etat:grise
        touche:Entrée
        clic:menus/aide
        attendre:80
        etat:eteinte
        clic:r2
        attendre:150
        clic:menus/aide
        attendre:80
        appuyer:tenir
        voir:dit=vrai
        etat:tenu
        voir:dit=faux
        attendre:80
        etat:lache
        lacher
        clic:classeur/deux
        clic:r3
        attendre:150
        etat:revenu
        clic:titre
        touche:Ctrl+A
        touche:Suppr
        touche:Entrée
        clic:gauche
        touche:Ctrl+A
        taper:80
        touche:Entrée
        attendre:200
        etat:place
        capture:place
        fermer
    """)
    assert p.code == 0, p.erreurs
    # Ce que la fenêtre a réglé : la saisie prise quand le panneau s'en va, le bouton relâché quand les onglets s'en vont ;
    # rien de ce qui a été tapé ou cliqué sur ce qui était caché ou grisé.
    assert p.reglages == ['mot = "xyz"', "r1 = true", "r2 = true", 'choix = "aide"', "tenir = true", "tenir = false", "r3 = true", 'titre = ""', "gauche = 80", "stop = true"], p.reglages
    barre, onglets, reste = ["menus/fichier", "menus/aide"], ["classeur/un", "classeur/deux", "tenir"], ["r1", "r2", "r3", "titre", "gauche"]
    e = {nom: p.etat(nom) for nom in ("avant", "saisie", "cache", "rendu", "deroule", "grise", "eteinte", "tenu", "lache", "revenu", "place")}
    tous = barre + ["mot"] + onglets + reste
    assert {nom: x["stops"] for nom, x in e.items()} == {nom: {"cache": barre + onglets + reste, "grise": ["mot"] + onglets + reste, "eteinte": ["mot"] + onglets + reste,
                                                             "lache": barre + ["mot"] + reste}.get(nom, tous) for nom in e}
    assert [(x["focus"], x["menu"] and x["menu"]["title"]) for x in e.values()] == [
        ("", None), ("mot", None), ("", None), ("r1", None), ("menus/ouvrir", "menus/fichier"), ("", None), ("", None), ("tenir", None), ("", None), ("r3", None), ("gauche", None)]
    etats = {nom: {cle: (x["dimmed"], x["invisible"]) for cle, x in releve["looks"].items()} for nom, releve in e.items()}
    assert {nom: x for nom, x in etats.items() if x} == {"cache": {"boite": (False, True)}, "grise": {"menus": (True, False)}, "eteinte": {"menus": (True, False)}, "lache": {"classeur": (False, True)}}
    # Le panneau caché ne se dessine plus, ni ce qu'il contient. Son titre retiré, sa place écrite : l'intérieur prend la
    # hauteur du titre, et le champ y est posé comme avant.
    papier = themes_de_l_editeur()[0]["paper"]
    assert compte(p.image("cache"), (20, 50, 240, 120), papier) == 240 * 120 and compte(p.image("avant"), (20, 50, 240, 120), papier) == 0
    assert (e["avant"]["said"]["boite"], e["avant"]["items"]["boite"], e["avant"]["items"]["mot"]["rect"][:2]) == ("Panneau", {"rect": [20, 50, 240, 120], "form": "panel", "hold": [21, 79, 238, 90]}, [31, 89])
    assert (e["place"]["said"].get("boite", ""), e["place"]["items"]["boite"], e["place"]["items"]["mot"]["rect"][:2]) == ("", {"rect": [80, 50, 240, 120], "form": "panel", "hold": [81, 51, 238, 118]}, [91, 61])


@avec_sdl
def test_des_variables_aux_noms_du_programme(poste, tmp_path):
    """La fonction principale d'un programme à fenêtre de bureau ne déclare rien d'autre que les variables du VI : elles
    peuvent porter les noms dont le runtime se sert — « page », « assets », « ihm », « desktop », « app »… Le programme se
    compile, et s'exécute sans sa fenêtre (--sans-ihm) : il écrit ses sorties."""
    noms = ("page", "assets", "ihm", "pageCount", "desktop", "app", "diagram", "decode", "error", "window")
    variables = [var(f"e{k}", nom, "f64", "in", k + 1) for k, nom in enumerate(noms)] + [var("s", "somme", "f64", "out", 0)]
    noeuds = [rd(f"r{k}", f"e{k}", 40, 40 + 60 * k) for k in range(len(noms))] + [node("plus", "num.add", 300, 40, repeat=len(noms) - 1), wr("ws", "s", 520, 44)]
    fils = [wire(k + 1, (f"r{k}", "out"), ("plus", "x" if k == 0 else "y" if k == 1 else f"y{k}")) for k in range(len(noms))] + [wire(99, ("plus", "out"), ("ws", "in"))]
    modele = {"format": 2, "window": {"w": 300, "h": 200, "kind": "desktop"}, "items": [{"id": f"c{k}", "kind": "field", "var": f"e{k}", "x": 20, "y": 20 + 50 * k} for k in range(3)]}
    d = vue(projet(str(tmp_path), {"Main": (noeuds, fils, variables)}, nom="Noms"), modele, {})
    assert verifie(d) == (0, [], [])
    construit(poste, d)
    principal = genere(d, "main.cpp")
    for nom in noms:
        assert re.search(r"flrt::Control<double> %s\b" % nom, principal), nom
    code, out = outil("run", d, "--sans-ihm", env=poste.env)
    assert code == 0 and out.splitlines()[-1] == "somme = 55", out


@a_l_ecran
def test_les_variables_globales(poste, ecran, tmp_path):
    """Une vue qui ne lie que des variables globales du projet (l'exemple DemoGlobalesIHM), dans une fenêtre de bureau : la
    glissière et le champ qui règlent la même globale se suivent ; le sous-VI lit ce que la fenêtre règle, et la fenêtre
    montre ce que les sous-VI écrivent ; une constante du projet s'y lit. Le bouton « Arrêter », une globale lui aussi,
    commute — une globale ne s'arme pas — et finit la boucle : le programme se termine avec sa fenêtre."""
    d = str(tmp_path / "DemoGlobalesIHM")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoGlobalesIHM"), d)
    fenetre_de(d, kind="desktop")
    assert verifie(d) == (0, [], [])
    p = joue(ecran, tmp_path / "joue", construit(poste, d), """
        voir:compte~3
        etat:depart
        clic:consigne@0.9,0.5
        voir:saisie=9.4 V
        voir:tension~9.
        etat:regle
        clic:saisie/plus
        voir:consigne=10.00 V
        clic:arreter
    """)
    assert p.code == 0 and p.reglages == ["consigne = 9.4", "consigne = 10", "arrêter = true"], p.erreurs
    depart, regle = p.etat("depart"), p.etat("regle")
    assert (depart["said"]["consigne"], depart["said"]["saisie"], depart["said"]["tolerance"]) == ("5.00 V", "5 V", "0.20 V")
    assert abs(float(depart["said"]["tension"][:-2]) - 5) <= 0.3001 and abs(float(regle["said"]["tension"][:-2]) - 9.4) <= 0.3001
    assert int(regle["said"]["compte"]) > int(depart["said"]["compte"]) >= 3 and depart["invalid"] == [] and depart["refused"] == {}
    # La constante du projet n'est pas une commande : rien ne la règle.
    assert "tolerance" not in depart["zones"] and {"consigne", "saisie", "saisie/plus", "saisie/moins", "arreter"} <= set(depart["zones"])


# --- l'exemple --------------------------------------------------------------------------------------------------------------

EXEMPLE = os.path.join(ROOT, "examples", "DemoVueBureau")


def icone_de_l_exemple():
    """L'icône que dessine tools/icone_exemple.py : les octets de son fichier."""
    spec = importlib.util.spec_from_file_location("icone_exemple", os.path.join(ROOT, "tools", "icone_exemple.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.icone()


def test_l_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """DemoVueBureau est tel que l'éditeur l'enregistrerait : son VI et son modèle, relus puis enregistrés par l'outil, ne
    changent pas d'un octet ; choisir à nouveau la vue web n'y touche pas. La fenêtre de bureau ne monte aucun format : le
    modèle reste au format 2, le VI à celui de DemoVueDessinee. Le dossier de la vue n'a que le modèle et l'icône de la
    fenêtre, qui est celle que dessine tools/icone_exemple.py, à l'octet près."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoVueBureau")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoVueBureau", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoVueBureau")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoVueBureau", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoVueBureau", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    assert json.loads(avant["project.json"]) == {"format": 2, "name": "DemoVueBureau", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    modele, vi = json.loads(avant["ihm/principale/vue.ihm.json"]), json.loads(avant["Main.vi.json"])
    assert modele["format"] == 2 and list(modele) == ["format", "window", "items"]
    assert modele["window"] == {"title": "Banc de mesure", "w": 840, "h": 550, "fit": "scale", "end": "close", "stop": "v5", "kind": "desktop"}
    assert vi["format"] == json.loads(lit(ROOT, "examples", "DemoVueDessinee", "Main.vi.json"))["format"] == 42
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["favicon.ico", "vue.ihm.json"]
    with open(os.path.join(EXEMPLE, "ihm", "principale", "favicon.ico"), "rb") as f:
        assert f.read() == icone_de_l_exemple()


@a_l_ecran
def test_l_exemple(poste, ecran, tmp_path):
    """DemoVueBureau, le banc de mesure de DemoVueDessinee dans une fenêtre de bureau. Le projet se vérifie sans une
    remarque et se compile ; sa fenêtre s'ouvre à la taille de la vue, avec son titre et son icône, sur la saisie du nom de
    l'opérateur. Le banc tourne : la tension suit la consigne à 0,15 V près, la barre montre l'écart. « Perturbation » rend
    le bruit cinq fois plus fort : le graphe s'élargit, le voyant s'éteint. « Relever » ajoute aux relevés ; « Arrêter »
    finit la boucle, le dernier message s'affiche, et la fenêtre se ferme avec le programme, qui écrit ses sorties."""
    d = str(tmp_path / "DemoVueBureau")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    v = vue_json(d)
    assert (v["title"], v["w"], v["h"], v["fit"], v["end"], v["stop"], v["desktop"], v["icon"], v["drawn"], v["own"]) == (
        "Banc de mesure", 840, 550, "scale", "close", "v5", True, "favicon.ico", True, [])
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("consigne", "control"), ("tolérance", "control"), ("perturbation", "control"), ("relever", "control"), ("arrêter", "control"), ("tension", "indicator"),
        ("dans la tolérance", "indicator"), ("relevés", "indicator"), ("opérateur", "indicator"), ("évolution", "indicator"), ("écart", "indicator"),
        ("écart absolu", "indicator"), ("tours", "indicator")]
    assert [(x["id"], x["kind"], x.get("var")) for x in v["items"]] == [
        ("titre", "label", None), ("commandes", "frame", None), ("mesures", "frame", None), ("operateur", "text", "v9"), ("consigne", "slider", "v1"),
        ("tolerance", "field", "v2"), ("perturbation", "switch", "v3"), ("relever", "button", "v4"), ("arreter", "button", "v5"), ("tension", "field", "v6"),
        ("voyant", "led", "v7"), ("courbe", "chart", "v10"), ("barre", "bar", "v12"), ("releves", "list", "v8"), ("ecart", "field", "v11"), ("tours", "field", "v13")]
    p = joue(ecran, tmp_path / "joue", exe, """
        voir:#boite~Nom de l'opérateur
        voir:#clavier=boite/saisie
        etat:saisie
        taper:Ada
        touche:Entrée
        voir:operateur=Ada
        voir:tours~2
        etat:calme
        clic:perturbation
        voir:perturbation=forte
        voir:voyant=non
        attendre:1500
        etat:fort
        clic:relever
        voir:releves~.
        etat:releve
        clic:arreter
        voir:#boite~Essai terminé
        etat:fini
        clic:boite/0
    """)
    assert p.code == 0 and p.reglages == ["perturbation = true", "relever = true (armé)", "arrêter = true (armé)"], p.erreurs
    saisie, calme, fort, releve, fini = (p.etat(nom) for nom in ("saisie", "calme", "fort", "releve", "fini"))
    assert saisie["dialog"]["kind"] == "input" and (saisie["dialog"]["title"], saisie["dialog"]["text"], saisie["dialog"]["value"]) == ("Banc de mesure", "Nom de l'opérateur", "anonyme")
    assert saisie["title"] == "Banc de mesure" and (saisie["window"]["w"], saisie["window"]["h"], saisie["window"]["icon"]) == (840, 550, [48, 48])
    assert saisie["window"]["resizable"] is True and saisie["window"]["top"] is False and saisie["scale"] == 1
    volts = lambda etat, nom: float(re.fullmatch(r"(-?[\d.]+) V", etat["said"][nom]).group(1))
    vue_du_graphe = lambda etat: [float(x) for x in re.search(r"vue=([-\d.,]+)", etat["said"]["courbe"]).group(1).split(",")]
    # Sans perturbation : la tension est la consigne à 0,15 V près, et le graphe tient dans cet écart.
    assert calme["said"]["perturbation"] == "faible" and calme["said"]["consigne"] == "5.00 V" and calme["said"]["releves"] == "tableau vide"
    assert abs(volts(calme, "tension") - 5) <= 0.1501 and abs(volts(calme, "ecart")) <= 0.1501 and 0 <= volts(calme, "barre") <= 0.16
    assert 4.8 <= vue_du_graphe(calme)[2] and vue_du_graphe(calme)[3] <= 5.2
    # Avec : quinze tours à 0,75 V près ; le graphe a dû s'élargir.
    assert abs(volts(fort, "tension") - 5) <= 0.7501 and 0 <= volts(fort, "barre") <= 0.76
    assert vue_du_graphe(fort)[2] < 4.84 or vue_du_graphe(fort)[3] > 5.16, fort["said"]["courbe"]
    assert re.fullmatch(r"[45]\.\d{3}", releve["said"]["releves"]), releve["said"]["releves"]
    assert fini["dialog"]["kind"] == "message" and (fini["dialog"]["title"], fini["dialog"]["text"]) == ("Banc de mesure", "Essai terminé : 1 relevé(s), opérateur « Ada ».")
    sorties = p.sortie.splitlines()
    assert sorties[0] == "opérateur = Ada" and re.fullmatch(r"tension = [45]\.\d+", sorties[1]) and sorties[2] in ("dans la tolérance = true", "dans la tolérance = false"), p.sortie
    assert re.fullmatch(r"relevés = \[[45]\.\d+\]", sorties[3]) and len(sorties) == 4, p.sortie
