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
de la fenêtre, les thèmes, l'échelle ; et par de vrais événements (xdotool) pour ce qu'un scénario ne prouve pas.

Il faut SDL3 compilée pour ce poste, un écran virtuel et son gestionnaire de fenêtres ; sans eux, les essais qui compilent
ou lancent un programme sont sautés :

    bash tools/construire-sdl.sh                      # une fois par poste : deux minutes
    apt-get install xvfb openbox xdotool
    python3 -m pytest tests/test_vue_bureau.py

Sous Windows, par Wine : tests/test_windows.py (l'outil de Windows compile un programme à fenêtre de bureau, qui s'exécute).
Ce que ces essais ne voient pas : un vrai Windows, sa carte graphique (Direct3D 11), ses polices, un écran à haute densité.
"""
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

import pytest

from harness import BINARY, DEV_ARGS, ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_face_avant import TYPES, boucle, genere, projet
from test_ihm import dialogues, erreur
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
    assert v == {**v_web, "project": "Compteur", "desktop": True, "closable": False, "resizable": False, "movable": False, "top": True}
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
    cela ne se dit."""
    d = compteur(tmp_path, bureau(MODELE), FICHIERS)
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == []
    assert avertissements == [
        "ihm/principale/perso.css : la fenêtre de bureau n'a pas de navigateur, cette feuille de style ne s'y applique pas.",
        "ihm/principale/perso.js : la fenêtre de bureau n'a pas de navigateur, ce script ne s'y exécute pas.",
        f"{VUE} : le bloc de HTML « bloc » ne se dessine pas dans une fenêtre de bureau, qui n'a pas de navigateur. Un cadre vide tient sa place."]
    assert verifie(compteur(tmp_path, MODELE, FICHIERS, nom="Web")) == (0, [], [])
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


def joue(ecran, dossier, exe, scenario, *args, env=None, delai=60, manques=False, vue=None):
    """Lance le programme sur l'écran, lui fait jouer le scénario et attend qu'il finisse. vue : une autre description de
    la vue que celle du programme (FILAIRE_BUREAU_VUE) — d'autres réglages de la fenêtre, sans recompiler. Un scénario
    dont une étape a manqué fait échouer l'essai, sauf si l'essai dit qu'il s'y attend (manques)."""
    dossier = str(dossier)
    os.makedirs(dossier, exist_ok=True)
    milieu = dict(os.environ, **ecran, FILAIRE_BUREAU_SCRIPT=scenario_de(dossier, scenario), FILAIRE_BUREAU_TRACE="1", **(env or {}))
    if vue is not None:
        milieu["FILAIRE_BUREAU_VUE"] = os.path.join(dossier, "vue.json")
        with open(milieu["FILAIRE_BUREAU_VUE"], "w", encoding="utf-8") as f:
            json.dump(vue, f, ensure_ascii=False)
    debut = time.time()
    p = subprocess.Popen([exe, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=milieu, cwd=dossier, start_new_session=True)
    try:
        sortie, erreurs = p.communicate(timeout=delai)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9)
        sortie, erreurs = p.communicate()
        pytest.fail(f"le programme n'a pas fini en {delai} s :\n{sortie}\n{erreurs}")
    passe = Passe(p.returncode, sortie, erreurs, dossier, time.time() - debut)
    if not manques:
        assert passe.manques == [], erreurs
    return passe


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
        {"id": "v_pct", "kind": "bar", "screen": s, "var": "s_pct", "x": 700, "y": 470, "w": 160, "max": 100, "color": "#c0392b"},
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


# --- ce que le designer apprendra ---------------------------------------------------------------------------------------------

def formes_du_designer():
    """Les formes et les décors que l'outil connaît (src/view.cpp, kForms et kDecors), ce qu'il dit que la fenêtre de
    bureau dessine (kDesktopKinds), et ce que son runtime dessine en effet (resources/desktop_transport.cpp)."""
    coeur, runtime = lit(ROOT, "src", "view.cpp"), lit(ROOT, "resources", "desktop_transport.cpp")
    connues = [re.findall(r'\{"([\w-]+)", "', re.search(nom + r"\[\] = \{(.*?)\n\};", coeur, re.S).group(1)) for nom in ("kForms", "kDecors")]
    dites = re.findall(r'"([\w-]+)"', re.search(r"kDesktopKinds\[\] = \{(.*?)\};", coeur, re.S).group(1))
    dessinees = re.findall(r'"([\w-]+)"', re.search(r"bool isFormKind\(.*?kForms\[\] = \{(.*?)\};", runtime, re.S).group(1))
    dessinees += re.findall(r'kind == "([\w-]+)"', re.search(r"bool isDecorKind\(.*?\n\}", runtime, re.S).group(0))
    return connues[0], connues[1], dites, dessinees


def test_les_formes_que_la_fenetre_de_bureau_dessine(tmp_path):
    """Le designer apprendra des formes que la fenêtre de bureau ne dessine pas encore. Trois listes s'accordent : ce que
    l'outil connaît, ce qu'il dit que la fenêtre de bureau dessine, et ce que son runtime dessine en effet. Une forme
    que l'outil connaît et que le runtime ne dessine pas n'est pas une faute : il suffit qu'elle manque à kDesktopKinds
    (src/view.cpp) — la vérification le dit alors à qui la pose dans une vue de bureau, et la fenêtre montre à sa place la
    forme d'office de sa variable. Pour la dessiner : docs/architecture.md, « La fenêtre de bureau »."""
    formes, decors, dites, dessinees = formes_du_designer()
    assert len(formes) >= 14 and len(decors) >= 6 and len(set(dites)) == len(dites)
    # Ce que l'outil annonce est ce que le runtime dessine — le bloc de HTML à part, qu'il laisse vide et que l'outil dit.
    assert sorted(dites) == sorted(set(dessinees) - {"html"}), "kDesktopKinds (src/view.cpp) et isFormKind / isDecorKind (resources/desktop_transport.cpp) ne disent pas la même chose"
    assert set(dites) <= set(formes + decors), "kDesktopKinds nomme une forme que le designer n'a pas"
    # Chaque forme qui manque à la fenêtre de bureau est dite par la vérification, élément par élément.
    manquent = sorted(set(formes + decors) - set(dites) - {"html"})
    if manquent:
        d = dessine(tmp_path, [{"id": f"e{k}", "kind": kind, "x": 10, "y": 10 + 40 * k} for k, kind in enumerate(manquent)], window={"w": 400, "h": 300, "kind": "desktop"})
        avertissements = verifie(d)[2]
        for k in range(len(manquent)):
            assert any(f"« e{k} »" in x and "la fenêtre de bureau ne dessine pas encore cette forme" in x for x in avertissements), (manquent[k], avertissements)


@a_l_ecran
def test_une_forme_que_la_fenetre_ne_connait_pas(tout, ecran, tmp_path):
    """Une vue dont un élément a une forme que ce runtime ne connaît pas — le designer l'a apprise après lui — s'ouvre
    quand même. Liée à une variable, la forme inconnue prend celle qu'elle nomme pour la remplacer (« fallback ») si
    elle convient à sa variable, sinon la forme d'office de son type : un champ pour un nombre qu'on règle, un afficheur
    pour un nombre qu'on lit, un bouton ou un voyant pour un booléen — et elle se règle. Liée à rien, ou décor inconnu,
    elle garde sa place : un cadre en tirets, qui dit ce qu'elle est. Des réglages inconnus sont ignorés."""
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
