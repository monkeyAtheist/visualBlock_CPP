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
fenêtre redessinée hors de sa boucle pendant que le diagramme écrit. Enfin l'exemple DemoVueBureau.

Il faut SDL3 compilée pour ce poste, un écran virtuel et son gestionnaire de fenêtres ; sans eux, les essais qui compilent
ou lancent un programme sont sautés :

    bash tools/construire-sdl.sh                      # une fois par poste : deux minutes
    apt-get install xvfb openbox xdotool x11-utils
    python3 -m pytest tests/test_vue_bureau.py

Sous Windows, par Wine : tests/test_windows.py (l'outil de Windows compile un programme à fenêtre de bureau, qui s'exécute).
Ce que ces essais ne voient pas : un vrai Windows, sa carte graphique (Direct3D 11), ses polices, un écran à haute densité.
"""
import importlib.util
import json
import os
import platform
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
from test_face_avant import TYPES, boucle, genere, projet
from test_ihm import demandes, dialogues, erreur
from test_variables import const, rd, var, wr
from test_vue_dessinee import FICHIERS, MODELE, dessine
from test_vue_web import POINT_PNG, compteur, fichiers_de, lit, verifie, vue, vue_json

TIERS = os.path.join(ROOT, "tiers")
# Où le compilateur trouve les en-têtes des deux bibliothèques : en « -isystem », ce sont les nôtres qu'on contrôle.
TIERS_EN_TETES = [x for sous in (("sdl3", "include"), ("imgui",), ("imgui", "backends")) for x in ("-isystem", os.path.join(TIERS, *sous))]
VUE = "La vue web « principale »"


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
GEN_WEB = sorted(["CMakeLists.txt", "main.cpp", "face_Main.cpp", "face_Main.h", "fl_ihm_page.cpp", "panel_transport.h", "panel_transport.cpp", "ihm_transport.h", "ihm_transport.cpp",
                  "link_transport.h", "link_transport.cpp", "fl_link.h", *RUNTIME])
GEN_BUREAU = sorted(["CMakeLists.txt", "main.cpp", "face_Main.cpp", "face_Main.h", "fl_ihm_page.cpp", "panel_transport.h", "fl_desktop.h", "desktop_transport.h", "desktop_transport.cpp",
                     *RUNTIME])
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
    assert principal.splitlines()[0].endswith("exécute le VI principal « Main », dont la vue web « principale » est l'IHM du programme, dans une fenêtre de bureau.")
    assert principal.index("#define FLRT_DESKTOP_IMAGES") < principal.index('#include "fl_desktop.h"')
    assert "const fl::panel::Asset* ihm_page(std::size_t& count);" in principal
    assert '    return flrt::panel_desktop("Compteur", &flrt::ihm_page, &flrt::desktop_decode, [&]() {\n        flp::vi_Main(' in principal
    for absent in ("fl::panel::Ihm", "panel_window", "panel_close", "ihm_transport", "pageCount", "kPanel"):
        assert absent not in principal, absent
    # Les sorties s'écrivent encore à la fin du diagramme, dans son fil.
    assert principal.endswith('        flp::vi_Main(gain, total, pas, arreter, produit, tours);\n\n        flrt::show("produit", produit.get());\n        flrt::show("tours", tours.get());\n'
                              '        flrt::show("total", total.get());\n    });\n}\n')
    page = genere(d, "fl_ihm_page.cpp")
    assert "la vue de l'IHM : vue.json, ce que l'outil sait de la vue web « principale » (ihm/principale), et les images qu'elle nomme." in page.splitlines()[0]
    servis = fichiers_de(page)
    assert list(servis) == ["vue.json", "logo.png"] and servis["logo.png"] == ("image/png", POINT_PNG)
    v = vue_json(d)
    # La même description que pour la fenêtre du navigateur, avec les réglages de la fenêtre de bureau ; sans la feuille de
    # style ni le script de l'utilisateur (« own »), qu'elle ne lit pas.
    assert v == {**v_web, "project": "Compteur", "desktop": True, "closable": False, "resizable": False, "movable": False, "top": True, "own": []} and v_web["own"] == ["perso.css", "perso.js"]
    cmake = genere(d, "CMakeLists.txt")
    assert "  desktop_transport.cpp\n  image_codecs.cpp\n)" in cmake and "panel_transport.cpp" not in cmake and "WIN32_EXECUTABLE ON" in cmake
    assert 'set(FILAIRE_TIERS "" CACHE PATH' in cmake and '"${FILAIRE_TIERS}/imgui/backends/imgui_impl_sdlrenderer3.cpp"' in cmake and "find_package(Threads REQUIRED)" in cmake
    strict(d, *TIERS_EN_TETES, only=("main.cpp", "face_Main.cpp", "fl_ihm_page.cpp", "desktop_transport.cpp"))
    # Le runtime copié est celui de l'outil.
    for nom in ("desktop_transport.cpp", "desktop_transport.h", "fl_desktop.h"):
        assert lit(d, "build", "gen", nom) == lit(ROOT, "resources", nom), nom

    # Sans image ni icône : ni codec, ni la macro qui les amène.
    sans = dessine(tmp_path, [x for x in MODELE["items"] if x["kind"] != "image"], nom="SansImage", window={**MODELE["window"], "kind": "desktop"})
    assert cli("gen", sans)[0] == 0 and fichiers_generes(sans) == GEN_BUREAU
    principal = genere(sans, "main.cpp")
    assert "FLRT_DESKTOP_IMAGES" not in principal and '&flrt::ihm_page, nullptr, [&]() {' in principal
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
                        os.path.join(ROOT, "tests", "banc_bureau_windows.cpp"), os.path.join(src, "tiers.cpp"), os.path.join(src, "toolchain.cpp"), os.path.join(src, "util.cpp"),
                        "-Wl,--unresolved-symbols=ignore-all", "-o", banc], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    lignes = subprocess.run([banc, TIERS], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
    macros = "-DIMGUI_DISABLE_DEMO_WINDOWS -DIMGUI_DISABLE_DEBUG_TOOLS -DIMGUI_DISABLE_OBSOLETE_FUNCTIONS -DIMGUI_DISABLE_WIN32_FUNCTIONS"
    en_tetes = "-I <tiers>/imgui -I <tiers>/imgui/backends -I <tiers>/sdl3/include"
    commun = f"-std=c++17 -O2 {macros} {en_tetes}"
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
        "dossier|macros|" + macros.replace("-D", ""),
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
        f"sans cache|projet|-std=c++17 -fwrapv -O2 -I gen {macros} {en_tetes} -c gen/desktop_transport.cpp -o obj/release/desktop_transport.o",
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
    """Les objets que le poste garde, et leur date : {nom: date}."""
    dossiers = os.listdir(poste.cache)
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
    lecture, ecriture = os.pipe()
    serveur = subprocess.Popen(["Xvfb", "-displayfd", str(ecriture), "-screen", "0", "1280x800x24", "-nolisten", "tcp"], pass_fds=[ecriture],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(ecriture)
    numero = os.read(lecture, 16).decode().strip() if select.select([lecture], [], [], 30)[0] else ""
    os.close(lecture)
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

    def fenetre(self, titre):
        """L'identifiant, pour le système, de la fenêtre qui porte ce titre."""
        return self.x("search", "--onlyvisible", "--name", f"^{titre}$").split()[-1]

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
        rendu.append(dict(re.findall(r"--([\w-]+):\s*([^;]+);", bloc[:bloc.index("\n}")])))
    return rendu


# Les couleurs du runtime, dans l'ordre de sa structure Palette, et la variable de web/style.css que chacune recopie.
# « edge » est le bord des boîtes de dialogue de web/js/filaire.js ; les huit dernières, les courbes de web/js/plot.js.
PALETTE = ["ink", "ink-2", "slate", "slate-2", "paper", "panel", "panel-2", "line", "line-2", "hi", "err", "surface", "pop", "on-ink", "on-color", "led-off", "led-amber",
           "invalid", "selection", "plot-bg", "plot-grid", "plot-zero", "backdrop", None, "t-f64", "t-i32", "t-bool", "t-string", "t-c64", "t-mat", "t-image", "t-sound",
           "t-dict", "t-cluster", "t-enum", "t-unknown"]


def test_la_palette_est_celle_de_l_editeur():
    """La fenêtre de bureau ne charge pas de feuille de style : ses couleurs sont recopiées dans son runtime, pour le
    thème clair et pour le thème sombre. Chacune est celle de la variable de web/style.css qu'elle recopie ; le bord
    des boîtes de dialogue est celui de web/js/filaire.js, les courbes des graphes celles de web/js/plot.js. Qui change
    une couleur de l'éditeur la change aussi dans resources/desktop_transport.cpp (kLight, kDark)."""
    runtime, boites, graphes = lit(ROOT, "resources", "desktop_transport.cpp"), lit(ROOT, "web", "js", "filaire.js"), lit(ROOT, "web", "js", "plot.js")
    courbes = [re.findall(r"#[0-9a-f]{6}", re.search(r"export const " + nom + r" = \[(.*?)\];", graphes).group(1)) for nom in ("COLORS", "COLORS_DARK")]
    bords = (re.search(r"dialog\.filaire-boite \{[^}]*border: 1px solid (#[0-9a-f]{6})", boites).group(1),
             re.search(r'data-theme="dark"\] dialog\.filaire-boite \{ border-color: (#[0-9a-f]{6})', boites).group(1))
    for nom, feuille, traits, bord in zip(("kLight", "kDark"), palettes_de_l_editeur(), courbes, bords):
        ecrites = [(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(a) if a else 255)
                   for h, a in re.findall(r"rgb\(0x([0-9a-f]{6})(?:, (\d+))?\)", re.search(r"const Palette " + nom + r" = \{(.*?)\n\};", runtime, re.S).group(1))]
        attendues = [couleur_css(bord if v is None else feuille[v]) for v in PALETTE] + [couleur_css(c) for c in traits]
        assert len(ecrites) == len(attendues) == 44, (nom, len(ecrites))
        for k, (ecrite, attendue) in enumerate(zip(ecrites, attendues)):
            assert ecrite == attendue, f"{nom}, couleur n° {k + 1} ({(PALETTE + ['courbe'] * 8)[k] or 'bord des boîtes'}) : {ecrite} dans le runtime, {attendue} dans l'éditeur"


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


avec_xdotool = pytest.mark.skipif(not SDL or not (shutil.which("xvfb-run") and shutil.which("openbox") and shutil.which("xdotool")),
                                  reason="il faut SDL3 compilée pour ce poste (bash tools/construire-sdl.sh), xvfb-run, openbox et xdotool")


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


# --- ce que le designer apprendra ---------------------------------------------------------------------------------------------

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


def remplacee_par(table, forme):
    """Ce que la fenêtre de bureau montre à la place d'une forme qu'elle ne dessine pas : la forme que la table nomme
    (« fallback »), et son nom comme la palette le dit — un champ qu'on ne règle pas est un afficheur."""
    autre = table["forms"][forme]["fallback"]
    roles = {role for classe in table["fits"].values() for role in ("control", "indicator") if any(f == forme for f, _ in classe.get(role, []))}
    regle = roles != {"indicator"}
    noms = {"field": "un champ" if regle else "un afficheur", "text": "un champ de texte" if regle else "un afficheur de texte"}
    return autre, noms.get(autre) or table["forms"][autre]["a"]


def variable_du_compteur(table, forme):
    """Une variable du compteur d'essai (test_face_avant.boucle) à laquelle cette forme convient, ou None : il a des
    nombres qu'on règle et qu'on lit, et un booléen qu'on règle."""
    for classe, role, variable in (("number", "control", "gain"), ("number", "indicator", "produit"), ("bool", "control", "arreter")):
        if any(f == forme for f, _ in table["fits"][classe].get(role, [])):
            return variable
    return None


def test_les_formes_que_la_fenetre_de_bureau_dessine(tmp_path):
    """Le designer apprend des formes que la fenêtre de bureau ne dessine pas encore : huit d'un coup le 28 décembre, les
    cadrans et les interrupteurs. Trois listes s'accordent : la table des éléments, ce que l'outil dit que la fenêtre de
    bureau dessine, et ce que son runtime dessine en effet. Une forme de la table que le runtime ne dessine pas n'est pas
    une faute : il suffit qu'elle manque à kDesktopKinds (src/view.cpp). La vérification dit alors, à qui la pose dans une
    vue de bureau, la forme que la fenêtre montre à sa place — celle que la table nomme (« fallback ») —, et vue.json la
    porte à la fenêtre, élément par élément, avec les réglages d'office qui ne sont pas ceux de la remplaçante : un bouton
    lumineux commute à l'appui, quand un bouton s'armerait. La fenêtre du navigateur dessine tout : rien ne s'y dit, rien
    ne s'y ajoute. Pour apprendre une forme à la fenêtre de bureau : docs/architecture.md, « La fenêtre de bureau »."""
    table, dites, dessinees = formes_du_designer()
    formes, decors = list(table["forms"]), list(table["decors"])
    assert len(formes) >= 22 and len(decors) >= 6 and len(set(dites)) == len(dites)
    # Ce que l'outil annonce est ce que le runtime dessine — le bloc de HTML à part, qu'il laisse vide et que l'outil dit.
    assert sorted(dites) == sorted(set(dessinees) - {"html"}), "kDesktopKinds (src/view.cpp) et isFormKind / isDecorKind (resources/desktop_transport.cpp) ne disent pas la même chose"
    assert set(dites) <= set(formes + decors), "kDesktopKinds nomme une forme que le designer n'a pas"
    assert set(decors) - set(dites) == {"html"}, "un décor que la fenêtre de bureau ne dessine pas n'a rien pour le remplacer"
    # Chaque forme qui manque à la fenêtre de bureau en nomme une qu'elle dessine.
    manquent = sorted(set(formes) - set(dites))
    for forme in manquent:
        assert table["forms"][forme].get("fallback") in dites, f"« {forme} » ne nomme pas une forme que la fenêtre de bureau dessine (« fallback », resources/ihm.elements.json)"
    if not manquent:
        return
    # Dans une vue de bureau : la vérification le dit, élément par élément, et vue.json porte la remplaçante.
    elements = [{"id": f"e{k}", "kind": forme, "x": 10 + 220 * (k % 4), "y": 10 + 200 * (k // 4)} for k, forme in enumerate(manquent)]
    for e in elements:
        if variable := variable_du_compteur(table, e["kind"]):
            e["var"] = variable
    d = dessine(tmp_path, elements, format=4, window={"w": 900, "h": 620, "kind": "desktop"})
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == []
    for e in elements:
        attendu = f"{VUE} : « {e['id']} », {table['forms'][e['kind']]['a']} : la fenêtre de bureau ne dessine pas encore cette forme. Elle montre à sa place {remplacee_par(table, e['kind'])[1]}."
        assert attendu in avertissements, (attendu, avertissements)
    assert cli("gen", d)[0] == 0
    portes = {x["id"]: x for x in vue_json(d)["items"]}
    for e in elements:
        assert (portes[e["id"]]["kind"], portes[e["id"]]["fallback"]) == (e["kind"], remplacee_par(table, e["kind"])[0]), portes[e["id"]]
    # Celles du 28 décembre, tant qu'elles manquent : ce qui les remplace, nommé comme dans la palette, et l'action d'office
    # d'un bouton lumineux, qui n'est pas celle d'un bouton.
    dits = {e["kind"]: next(x for x in avertissements if f"« {e['id']} »" in x).rsplit("à sa place ", 1)[1] for e in elements}
    for forme, nom in (("gauge", "une barre."), ("tank", "une barre."), ("big", "un afficheur."), ("knob", "une glissière."), ("toggle", "un interrupteur."), ("lit", "un bouton.")):
        assert dits.get(forme, nom) == nom, (forme, dits)
    for e in elements:
        if e["kind"] == "lit":
            assert portes[e["id"]]["action"] == "switch-press"
    # La fenêtre du navigateur : ni avertissement, ni rien de plus dans vue.json.
    web = dessine(tmp_path, elements, nom="Web", format=4, window={"w": 900, "h": 620})
    assert not any("fenêtre de bureau" in x for x in verifie(web)[2]) and cli("gen", web)[0] == 0
    assert all("fallback" not in x and "action" not in x for x in vue_json(web)["items"])


def test_les_reglages_que_la_fenetre_de_bureau_ne_dessine_pas_encore(tmp_path):
    """Une barre et une glissière ont appris des réglages après la fenêtre de bureau : debout, une couleur, des
    graduations, un repère, des zones de couleur, la valeur qu'on n'écrit pas. Elle dessine ces formes sans eux, et la
    vérification le dit, élément par élément, par le nom que la fiche leur donne. Rien ne se dit de ce qu'elle dessine —
    une barre et une glissière couchées, la couleur d'un texte — ni d'un réglage laissé à sa valeur d'office ; et rien
    dans la fenêtre du navigateur."""
    elements = [
        {"id": "niveau", "kind": "bar", "var": "tours", "x": 20, "y": 20, "dir": "v", "color": "amber", "readout": False, "scale": True, "ticks": 5,
         "zones": [{"from": 80, "color": "red"}], "mark": 50},
        {"id": "debout", "kind": "slider", "var": "gain", "x": 140, "y": 20, "dir": "v"},
        {"id": "seuil", "kind": "bar", "var": "produit", "x": 260, "y": 20, "mark": 8},
        {"id": "simple", "kind": "bar", "var": "produit", "x": 260, "y": 80, "dir": "h", "readout": True, "scale": False, "ticks": 4, "zones": []},
        {"id": "couchee", "kind": "slider", "var": "pas", "x": 260, "y": 140},
        {"id": "titre", "kind": "label", "x": 20, "y": 220, "text": "Niveau", "color": "red"},
    ]
    d = dessine(tmp_path, elements, window={"w": 500, "h": 300, "kind": "desktop"})
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == []
    assert avertissements == [
        f"{VUE} : « niveau », une barre : la fenêtre de bureau ne dessine pas encore ses réglages « Sens », « Couleur », « Valeur en chiffres », « Graduations », "
        "« Zones de couleur » et « Repère ». Elle la montre sans eux.",
        f"{VUE} : « debout », une glissière : la fenêtre de bureau ne dessine pas encore son réglage « Sens ». Elle la montre sans lui.",
        f"{VUE} : « seuil », une barre : la fenêtre de bureau ne dessine pas encore son réglage « Repère ». Elle la montre sans lui."]
    assert verifie(dessine(tmp_path, elements, nom="Web", window={"w": 500, "h": 300})) == (0, [], [])


@a_l_ecran
def test_une_forme_que_la_fenetre_ne_connait_pas(tout, ecran, tmp_path):
    """Une vue dont un élément a une forme que ce runtime ne connaît pas — le designer l'a apprise après lui — s'ouvre
    quand même. Liée à une variable, la forme inconnue prend celle qu'elle nomme pour la remplacer (« fallback ») si
    elle convient à sa variable, sinon la forme d'office de son type : un champ pour un nombre qu'on règle, un afficheur
    pour un nombre qu'on lit, un bouton ou un voyant pour un booléen — et elle se règle. Liée à rien, elle prend encore
    le dessin de celle qui la remplace ; si elle n'en nomme pas, ou décor inconnu, elle garde sa place : un cadre en
    tirets, qui dit ce qu'elle est. Des réglages inconnus sont ignorés. (L'outil écrit « fallback » pour chaque forme
    que cette fenêtre ne dessine pas : test_les_formes_que_la_fenetre_de_bureau_dessine ; ici, la vue est écrite à la
    main, pour ce qu'il n'écrit pas.)"""
    modele = json.loads(json.dumps(tout.vue))
    modele["items"] = [x for x in modele["items"] if x["id"] in ("barre", "arreter")] + [
        {"id": "molette", "kind": "knob", "var": "a_entier", "screen": "bools", "x": 40, "y": 120, "zones": [{"from": 5, "color": "amber"}], "ticks": 4, "min": 0, "max": 20},
        {"id": "cadran", "kind": "gauge", "var": "s_entier", "screen": "bools", "x": 240, "y": 120, "mark": 12, "dir": "v"},
        {"id": "reservoir", "kind": "tank", "fallback": "bar", "var": "s_entier", "screen": "bools", "x": 440, "y": 120, "max": 20},
        {"id": "thermo", "kind": "thermo", "fallback": "select", "var": "s_entier", "screen": "bools", "x": 640, "y": 120},
        {"id": "levier", "kind": "toggle", "fallback": "switch", "var": "a_marche", "screen": "bools", "x": 40, "y": 200},
        {"id": "pousse", "kind": "rocker", "var": "a_top", "screen": "bools", "x": 440, "y": 200},
        {"id": "lampe", "kind": "lit", "var": "s_marche", "screen": "bools", "x": 240, "y": 200, "shape": "square"},
        {"id": "libre", "kind": "gauge", "screen": "bools", "x": 40, "y": 280, "label": "Régime"},
        {"id": "cuve", "kind": "tank", "fallback": "bar", "screen": "bools", "x": 640, "y": 280, "label": "Cuve"},
        {"id": "menus", "kind": "menubar", "screen": "bools", "x": 240, "y": 280, "w": 300, "h": 30, "items": ["Fichier", "Aide"]},
    ]
    p = joue(ecran, tmp_path, tout.exe, """
        voir:cadran=7
        etat:depart
        clic:molette/plus
        voir:cadran=8
        voir:reservoir=8
        voir:thermo=8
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
    # Les formes prises, reconnues à leur hauteur : un champ et ses deux pas, un afficheur, une barre (16 px sous son
    # libellé), un afficheur encore (une liste de choix ne convient pas à un nombre), un interrupteur (22 px), un bouton.
    assert "molette/moins" in etat["zones"] and "molette/plus" in etat["zones"]
    hauteurs = {nom: etat["items"][nom]["rect"][3] for nom in ("molette", "cadran", "reservoir", "thermo", "levier", "pousse")}
    assert hauteurs == {"molette": 47.8, "cadran": 47.8, "reservoir": 35.8, "thermo": 47.8, "levier": 41.8, "pousse": 35}, hauteurs
    formes = {nom: etat["items"][nom]["form"] for nom in ("molette", "cadran", "reservoir", "thermo", "levier", "pousse", "lampe", "libre", "menus")}
    assert formes == {"molette": "field", "cadran": "field", "reservoir": "bar", "thermo": "field", "levier": "switch", "pousse": "button", "lampe": "led", "libre": "gauge",
                      "menus": "menubar"}, formes
    # Liée à rien, la forme inconnue qui nomme sa remplaçante en prend le dessin : une barre, à zéro, de sa taille d'office.
    assert etat["items"]["cuve"] == {"rect": [640, 280, 200, 35.8], "form": "bar"} and etat["said"]["cuve"] == "0"


@a_l_ecran
def test_un_programme_aux_formes_d_apres_elle(poste, ecran, tmp_path):
    """Un programme que l'outil compile, et dont la vue de bureau a des formes arrivées après elle : la fenêtre montre pour
    chacune celle que la table nomme, et elle se règle — un bouton rotatif par une glissière, un interrupteur à levier
    par un interrupteur, un bouton lumineux par un bouton, qui commute à l'appui comme le bouton lumineux le ferait ; un
    cadran et un réservoir par une barre, un grand afficheur par un afficheur. Ce que le designer a appris à des formes
    qu'elle dessine déjà et qui tient en une couleur ou un contour, elle le dessine : un voyant carré, un voyant de la
    couleur qu'on lui écrit, un texte d'une des quatre couleurs qui ont un nom, que chaque thème teint à sa façon."""
    elements = [
        {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Formes d'après elle", "size": 20, "color": "blue"},
        {"id": "molette", "kind": "knob", "var": "a_pct", "x": 20, "y": 60, "w": 200, "min": 0, "max": 100, "step": 10},
        {"id": "cadran", "kind": "gauge", "var": "s_pct", "x": 260, "y": 60, "w": 200, "max": 100, "zones": [{"from": 80, "color": "red"}]},
        {"id": "cuve", "kind": "tank", "var": "s_reel", "x": 500, "y": 60, "w": 160, "min": 0, "max": 10},
        {"id": "chiffres", "kind": "big", "var": "s_entier", "x": 20, "y": 140, "w": 160},
        {"id": "levier", "kind": "toggle", "var": "a_marche", "x": 260, "y": 140},
        {"id": "lumineux", "kind": "lit", "var": "a_option", "x": 500, "y": 140, "text": "Option"},
        {"id": "carre", "kind": "led", "var": "s_marche", "x": 20, "y": 220, "shape": "square", "color": "#c00000"},
        {"id": "rond", "kind": "led", "var": "s_marche", "x": 260, "y": 220, "color": "#0a7"},
        {"id": "arreter", "kind": "button", "var": "arreter", "x": 500, "y": 220, "w": 120, "text": "Arrêter"},
    ]
    modele = {"format": 4, "window": {"title": "Formes", "w": 700, "h": 300, "stop": "arreter", "kind": "desktop"}, "items": elements}
    d = vue(projet(str(tmp_path), {"Main": diagramme_de_tout()}, types=TYPES, nom="Formes"), modele, {})
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == [] and len(avertissements) == 6 and all("ne dessine pas encore cette forme" in x for x in avertissements), avertissements
    exe = construit(poste, d)
    script = """
        voir:chiffres=7
        voir:cadran=40
        voir:cuve=2.5
        voir:carre=faux
        attendre:150
        etat:depart
        capture:depart
        clic:levier
        voir:carre=vrai
        voir:rond=vrai
        attendre:150
        capture:marche
        clic:lumineux
        attendre:150
        clic:molette@0.5,0.5
        voir:cadran=50
        fermer
    """
    p = joue(ecran, tmp_path / "clair", exe, script)
    assert p.code == 0 and p.reglages == ["marche = true", "option = false", "taux = 50", "arrêter = true"], (p.reglages, p.erreurs)
    etat, depart, marche = p.etat("depart"), p.image("depart"), p.image("marche")
    assert {nom: etat["items"][nom]["form"] for nom in ("molette", "cadran", "cuve", "chiffres", "levier", "lumineux", "carre", "titre")} == {
        "molette": "slider", "cadran": "bar", "cuve": "bar", "chiffres": "field", "levier": "switch", "lumineux": "button", "carre": "led", "titre": "label"}
    clair, sombre = ({nom: couleur_css(valeur)[:3] for nom, valeur in palette.items() if re.fullmatch(r"#[0-9a-f]{3,6}", valeur.strip(), re.I)} for palette in palettes_de_l_editeur())

    def compte(image, element, couleur):
        x, y, largeur, hauteur = (int(v) for v in etat["items"][element]["rect"])
        return sum(image.pixel(i, j) == couleur for j in range(y, y + hauteur) for i in range(x, x + largeur))

    # Le voyant carré : vingt pixels de côté, un trait d'encre, un anneau de trois pixels du fond, et douze pixels de côté
    # éteints, puis de la couleur écrite. Le voyant rond, à la sienne : « #0a7 » se lit « #00aa77 ».
    assert compte(depart, "carre", clair["led-off"]) == 144 and compte(marche, "carre", clair["led-off"]) == 0
    x, y, largeur, hauteur = (int(v) for v in etat["items"]["carre"]["rect"])
    rouges = [(i, j) for j in range(y, y + hauteur) for i in range(x, x + largeur) if marche.pixel(i, j) == (0xC0, 0, 0)]
    gauche, haut = min(i for i, _ in rouges), min(j for _, j in rouges)
    assert len(rouges) == 144 and (max(i for i, _ in rouges), max(j for _, j in rouges)) == (gauche + 11, haut + 11)
    coins = [(gauche - 4, haut - 4), (gauche + 15, haut - 4), (gauche - 4, haut + 15), (gauche + 15, haut + 15)]
    assert [marche.pixel(i, j) for i, j in coins] == [clair["ink"]] * 4 and marche.pixel(gauche - 2, haut - 2) == clair["surface"]
    assert compte(depart, "rond", clair["led-off"]) > 60 and compte(marche, "rond", (0x00, 0xAA, 0x77)) > 60 and compte(marche, "rond", clair["led-off"]) == 0
    # Le titre : le bleu du thème, clair puis sombre.
    assert compte(depart, "titre", clair["t-i32"]) > 40 and compte(depart, "titre", clair["ink"]) == 0
    nuit = joue(ecran, tmp_path / "sombre", exe, "voir:chiffres=7\nattendre:150\netat:depart\ncapture:depart\nfermer", env={"FILAIRE_BUREAU_THEME": "dark"})
    assert nuit.code == 0 and compte(nuit.image("depart"), "titre", sombre["t-i32"]) > 40 and compte(nuit.image("depart"), "titre", clair["t-i32"]) == 0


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
