"""Un projet purement textuel dans l'éditeur : le créer, en C ou en C++, programme ou bibliothèque ; ses fichiers et ses dossiers
dans l'arborescence (créer, glisser, renommer, exclure, importer) ; F5, les arguments, les erreurs du compilateur et de
l'éditeur de liens à leur ligne ; ce qui se retrouve au rechargement. Le cœur : tests/test_projet_textuel.py.

    python3 -m pytest tests/test_ui_projet_textuel.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from harness import Server, ecrit
from test_projet_textuel import manifeste, pose
from test_ui import browser  # noqa: F401
from test_ui_structures import save

ZONE = '.fp [data-key="fp-text"]'
CAPTEUR = {
    "main.cpp": '#include "capteurs/sonde.h"\n#include <iostream>\n\nint main(int argc, char* argv[])\n{\n    for (int i = 1; i < argc; ++i) std::cout << argv[i] << "\\n";\n'
                "    std::cout << sonde(20) << std::endl;\n    return 0;\n}\n",
    "capteurs/sonde.h": "#pragma once\nint sonde(int n);\n",
    "capteurs/sonde.cpp": '#include "sonde.h"\n\nint sonde(int n)\n{\n    return n + 1;\n}\n',
}


@pytest.fixture()
def atelier(browser, tmp_path):
    """Un workspace de deux projets : « Capteur », textuel, où l'éditeur s'ouvre, et « Diagramme »."""
    ws = tmp_path / "ws"
    os.makedirs(ws / "Diagramme")
    ecrit(str(ws / "Diagramme" / "project.json"), {"format": 1, "name": "Diagramme", "type": "exe", "main": "Main"})
    ecrit(str(ws / "Diagramme" / "Main.vi.json"), {"format": 1, "description": "", "diagram": {"nodes": [], "wires": []}})
    pose(str(ws / "Capteur"), CAPTEUR)
    with Server(workspace=str(ws)) as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(15000)
        erreurs = []
        page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".tree-row.project")
        yield srv, page
        page.close()
        assert not erreurs, erreurs


def projet(page, nom):
    return page.locator(f'.tree-row.project[data-project="{nom}"]')


def fichier(page, nom, de="Capteur"):
    return page.locator(f'.tree-row.file-row[data-project="{de}"][data-file="{nom}"]')


def dossier(page, nom, de="Capteur"):
    return page.locator(f'.tree-row.folder-row[data-project="{de}"][data-folder="{nom}"]')


def deplie(page, nom):
    ligne = projet(page, nom)
    if ligne.locator(".twisty").inner_text() == "▸":
        ligne.locator(".twisty").click()


def choisit(page, ligne, entree):
    ligne.click(button="right")
    page.locator(".menu-item", has_text=entree).click()


def ajoute(page, de, entree):
    """Une entrée du sous-menu « Ajouter » d'un projet."""
    choisit(page, projet(page, de), "Ajouter")
    page.locator(".menu.sub > .menu-item", has_text=entree).click()


def valide(page):
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog")).to_have_count(0)


def ouvre(page, nom, de="Capteur"):
    deplie(page, de)
    fichier(page, nom, de).click()
    expect(page.locator(".tab.active")).to_have_attribute("title", f"{de} / {nom}")
    expect(page.locator(ZONE)).to_be_visible()


def execute(page):
    """F5, et ce que le programme écrit."""
    page.keyboard.press("F5")
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    return page.locator("#console-out .c-out").all_inner_texts()


def lignes(page, de="Capteur"):
    """Ce que l'arborescence montre d'un projet, dossiers et fichiers, dans l'ordre."""
    return page.locator(f'.tree-row[data-project="{de}"]:not(.project)').evaluate_all("(l) => l.map((e) => e.dataset.folder ? e.dataset.folder + '/' : e.dataset.file)")


def nouveau(page, nom, sorte, produit=None):
    page.locator("#btn-new-project").click()
    page.locator('[data-key="np-name"]').fill(nom)
    page.locator(f'[data-key="np-kind-{sorte}"]').click()
    if produit:
        page.locator('[data-key="np-output"]').select_option(produit)
    valide(page)


# --- créer un projet ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sorte, source, etiquette", [("cpp", "main.cpp", "C++"), ("c", "main.c", "C")])
def test_un_projet_neuf(atelier, sorte, source, etiquette):
    """« Nouveau projet » propose un diagramme, du C++ ou du C. Un projet textuel s'ouvre sur son main, devient le projet
    actif, et F5 l'exécute. Son menu et le panneau du bas n'ont rien des VI."""
    srv, page = atelier
    page.locator("#btn-new-project").click()
    expect(page.locator(".kind-card")).to_have_count(3)
    expect(page.locator('[data-key="np-output"]')).to_be_hidden()     # un projet à diagrammes d'abord, comme avant
    page.locator('[data-key="np-name"]').fill("Neuf")
    page.locator(f'[data-key="np-kind-{sorte}"]').click()
    expect(page.locator('[data-key="np-output"]')).to_be_visible()
    expect(page.locator('[data-key="np-ihm"]')).to_have_value("none")      # une IHM, s'il la veut : tests/test_ui_ihm_textuelle.py
    valide(page)
    expect(page.locator(".tab.active .tab-name")).to_have_text(source)
    expect(projet(page, "Neuf")).to_contain_class("current")
    expect(projet(page, "Neuf").locator(".tree-kind")).to_have_text(etiquette)
    assert lignes(page, "Neuf") == [source]
    assert execute(page) == ["Bonjour !\n"]
    expect(page.locator('.dock-tabs button[data-tab="code"]')).to_be_hidden()
    projet(page, "Neuf").click(button="right")
    menu = page.locator(".menu:not(.sub)")
    for absent in ("Variables globales", "Types", "Macros"):
        expect(menu).not_to_contain_text(absent)
    expect(menu).to_contain_text("IHM du programme")
    page.locator(".menu-item", has_text="Ajouter").click()
    expect(page.locator(".menu.sub > .menu-item")).to_have_text(["Nouveau fichier C/C++…", "Nouveau dossier…", "Fichiers C/C++ existants…", "Dossier existant…"])
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    assert manifeste(os.path.join(srv.workspace, "Neuf"))["kind"] == "text"
    # Sur un diagramme, l'onglet « Code C++ » revient.
    deplie(page, "Diagramme")
    page.locator('.tree-row.vi[data-project="Diagramme"][data-vi="Main"]').click()
    expect(page.locator('.dock-tabs button[data-tab="code"]')).to_be_visible()


def test_une_dll_textuelle(atelier):
    """Une bibliothèque dynamique : Ctrl+B la compile, et la console dit où elle est."""
    srv, page = atelier
    nouveau(page, "Biblio", "c", "dll")
    expect(page.locator(".tab.active")).to_have_attribute("title", re.compile("^Biblio / "))
    page.keyboard.press("Control+b")
    expect(page.locator("#status")).to_have_text("Compilation réussie", timeout=60000)
    assert manifeste(os.path.join(srv.workspace, "Biblio"))["type"] == "dll"


def test_les_boites_en_quelques_mots(atelier):
    """« Nouveau projet », « Nouveau fichier », « Nouveau dossier », « Renommer » : un mot par champ, le reste derrière son « ? ».
    Le nom d'un champ mène au champ ; le « ? » ouvre sa bulle, qu'Échap referme sans fermer la boîte."""
    srv, page = atelier
    ouvre(page, "main.cpp")
    ouvertures = [
        (lambda: page.locator("#btn-new-project").click(), ["Nom ?", "IHM du programme ?"], "Ce sera aussi le nom de son dossier"),
        (lambda: ajoute(page, "Capteur", "Nouveau fichier C/C++…"), ["Nom ?", "Modèle"], "Avec son dossier s'il en a un"),
        (lambda: ajoute(page, "Diagramme", "Nouveau fichier C/C++…"), ["Nom ?", "Modèle"], "dont les fonctions deviennent des blocs"),
        (lambda: ajoute(page, "Capteur", "Nouveau dossier…"), ["Nom ?"], "Dans le dossier code du projet"),
        (lambda: choisit(page, fichier(page, "capteurs/sonde.h"), "Renommer…"), ["Nouveau nom ?"], "Avec son dossier s'il en a un"),
        (lambda: choisit(page, dossier(page, "capteurs"), "Renommer…"), ["Nouveau nom ?"], "Avec les dossiers qui le contiennent"),
    ]
    boite, bulle = page.locator(".dialog"), page.locator(".ask-bubble")
    for ouvrir, champs, explication in ouvertures:
        ouvrir()
        noms = boite.locator(".dialog-label > span")
        assert noms.all_inner_texts() == champs
        saisie = boite.locator("input[type=text]").first
        expect(saisie).to_be_focused()
        assert saisie.get_attribute("aria-label") == champs[0][:-2] and explication in saisie.get_attribute("title")
        saisie.blur()
        noms.first.click(position={"x": 5, "y": 8})                 # sur le mot
        expect(saisie).to_be_focused()
        expect(bulle).to_have_count(0)
        noms.first.locator(".ask").click()
        expect(bulle).to_contain_text(explication)
        page.keyboard.press("Escape")
        expect(bulle).to_have_count(0)
        expect(boite).to_have_count(1)
        assert ("Les #include qui le citent sont à corriger vous-même." in boite.inner_text()) == champs[0].startswith("Nouveau nom")
        page.keyboard.press("Escape")
        expect(boite).to_have_count(0)


# --- ses fichiers, ses dossiers -------------------------------------------------------------------------------------------

def test_dossiers_et_modeles(atelier):
    """Un dossier, une classe (son en-tête et sa source) créée dedans ; les fichiers se glissent d'un dossier à l'autre, et
    leur onglet suit ; un dossier se renomme avec ce qu'il contient."""
    srv, page = atelier
    ouvre(page, "main.cpp")
    assert lignes(page) == ["capteurs/", "capteurs/sonde.cpp", "capteurs/sonde.h", "main.cpp"]
    ajoute(page, "Capteur", "Nouveau dossier…")
    page.locator(".dialog input").fill("calcul")
    valide(page)
    expect(dossier(page, "calcul")).to_be_visible()

    choisit(page, dossier(page, "calcul"), "Nouveau fichier C/C++…")
    expect(page.locator('[data-key="nf-name"]')).to_have_value("calcul/")
    page.locator('[data-key="nf-name"]').fill("calcul/filtre")
    page.locator('[data-key="nf-model"]').select_option("class")
    expect(page.locator('[data-key="nf-files"]')).to_have_text("Écrira calcul/filtre.h et calcul/filtre.cpp.")
    valide(page)
    expect(page.locator(".tab.active .tab-name")).to_have_text("filtre.h")
    expect(page.locator(".tab.active .tab-folder")).to_have_text("calcul")
    expect(page.locator(ZONE)).to_have_value(page.evaluate("async () => (await import('/js/skeletons.js')).skeletonFiles('class', 'calcul/filtre.cpp')[0].text"))
    assert "class Filtre" in page.locator(ZONE).input_value()
    assert "21\n" in "".join(execute(page))       # et la classe neuve compile

    # Un nom pris, un nom refusé : dit dans la boîte, qui reste ouverte.
    choisit(page, dossier(page, "calcul"), "Nouveau fichier C/C++…")
    page.locator('[data-key="nf-name"]').fill("calcul/filtre.h")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog .field-error")).to_have_text("Le projet a déjà un fichier ou un dossier de ce nom.")
    page.locator('[data-key="nf-name"]').fill("calcul/été.cpp")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog .field-error")).to_contain_text("sans accent")
    page.keyboard.press("Escape")

    # Glisser l'en-tête sur la ligne du projet, avec une modification en cours : l'onglet suit, rien ne se perd.
    page.locator(ZONE).fill("#pragma once\n// en cours\n")
    fichier(page, "calcul/filtre.h").drag_to(projet(page, "Capteur"))
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / filtre.h")
    expect(page.locator(ZONE)).to_have_value("#pragma once\n// en cours\n")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    save(page)
    code = os.path.join(srv.workspace, "Capteur", "code")
    assert open(os.path.join(code, "filtre.h"), encoding="utf-8").read() == "#pragma once\n// en cours\n"
    fichier(page, "filtre.h").drag_to(dossier(page, "calcul"))
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / calcul/filtre.h")

    choisit(page, dossier(page, "calcul"), "Renommer…")
    page.locator(".dialog input").fill("traitement")
    valide(page)
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / traitement/filtre.h")
    assert sorted(os.listdir(os.path.join(code, "traitement"))) == ["filtre.cpp", "filtre.h"] and not os.path.exists(os.path.join(code, "calcul"))
    # Supprimé, un dossier emmène ses fichiers et leurs onglets.
    choisit(page, dossier(page, "traitement"), "Supprimer…")
    expect(page.locator(".dialog")).to_contain_text("Le dossier et ses 2 fichiers vont dans la corbeille")
    page.locator(".dialog button", has_text="Supprimer").click()
    expect(page.locator(".tab", has_text="filtre")).to_have_count(0)
    assert lignes(page) == ["capteurs/", "capteurs/sonde.cpp", "capteurs/sonde.h", "main.cpp"]


def test_exclure_une_source(atelier):
    """Une source exclue n'est plus compilée, un dossier exclu emmène ce qu'il porte ; l'arborescence le montre ; remise, elle
    revient. Une source de plus qui a son main empêche l'édition de liens : l'exclure suffit."""
    srv, page = atelier
    ouvre(page, "main.cpp")
    ajoute(page, "Capteur", "Nouveau fichier C/C++…")
    page.locator('[data-key="nf-name"]').fill("essai.cpp")
    page.locator('[data-key="nf-model"]').select_option("main")
    valide(page)
    choisit(page, fichier(page, "essai.cpp"), "Exclure du programme")
    expect(fichier(page, "essai.cpp")).to_contain_class("excluded")
    expect(fichier(page, "essai.cpp").locator(".tree-tag")).to_have_text("exclu")
    assert execute(page) == ["21\n"]
    assert manifeste(os.path.join(srv.workspace, "Capteur"))["exclude"] == ["essai.cpp"]
    # Les fonctions de ses en-têtes ne se proposent plus : le compilateur ne les trouverait pas.
    ouvre(page, "main.cpp")
    page.locator(".bib-tree .sec-title", has_text="Ce projet").click()
    expect(page.locator(".bib-group", has_text="capteurs/sonde.h")).to_be_visible()
    choisit(page, dossier(page, "capteurs"), "Exclure du programme")
    expect(fichier(page, "capteurs/sonde.cpp")).to_contain_class("excluded")
    expect(page.locator(".bib-group", has_text="capteurs/sonde.h")).to_have_count(0)
    fichier(page, "capteurs/sonde.cpp").click(button="right")
    expect(page.locator(".menu-item", has_text="Remettre dans le programme")).to_be_disabled()
    page.keyboard.press("Escape")
    choisit(page, dossier(page, "capteurs"), "Remettre dans le programme")
    expect(page.locator(".bib-group", has_text="capteurs/sonde.h")).to_be_visible()
    choisit(page, fichier(page, "essai.cpp"), "Remettre dans le programme")
    expect(page.locator(".tree-row.excluded")).to_have_count(0)
    assert "exclude" not in manifeste(os.path.join(srv.workspace, "Capteur"))


def test_importer(atelier, tmp_path):
    """Des fichiers choisis sur le disque, puis un dossier entier avec ses sous-dossiers : ce qui n'est pas du code ou un texte
    reste dehors, ce qu'une compilation a produit aussi ; une source en Windows-1252 devient de l'UTF-8, et c'est dit."""
    srv, page = atelier
    ouvre(page, "main.cpp")
    d = tmp_path / "ancien"
    for nom, texte in {"src/noyau.c": "int noyau(void) { return 3; }\n", "src/noyau.h": "int noyau(void);\n", "LISEZMOI.md": "# Ancien\n",
                       "build/noyau.c": "produit\n", ".cache/x.h": "caché\n"}.items():
        os.makedirs(os.path.dirname(d / nom), exist_ok=True)
        (d / nom).write_text(texte, encoding="utf-8")
    (d / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0")
    (d / "src" / "accents.c").write_bytes("/* été */\nint accents;\n".encode("cp1252"))
    with page.expect_file_chooser() as choix:
        ajoute(page, "Capteur", "Dossier existant…")
    choix.value.set_files(str(d))
    expect(page.locator(".toast", has_text="4 fichiers ajoutés dans code/. Un était en Windows-1252 : converti en UTF-8.")).to_be_visible()
    expect(dossier(page, "ancien/src")).to_be_visible()
    assert [x for x in lignes(page) if x.startswith("ancien")] == ["ancien/", "ancien/src/", "ancien/src/accents.c", "ancien/src/noyau.c", "ancien/src/noyau.h", "ancien/LISEZMOI.md"]
    with open(os.path.join(srv.workspace, "Capteur", "code", "ancien", "src", "accents.c"), encoding="utf-8") as f:
        assert f.read() == "/* été */\nint accents;\n"

    (tmp_path / "table.csv").write_text("a;b\n1;2\n", encoding="utf-8")
    (tmp_path / "mauvais nom.c").write_text("int x;\n", encoding="utf-8")
    with page.expect_file_chooser() as choix:
        choisit(page, dossier(page, "capteurs"), "Ajouter des fichiers C/C++…")
    choix.value.set_files([str(tmp_path / "table.csv"), str(tmp_path / "mauvais nom.c")])
    expect(page.locator(".toast", has_text="Pas ajouté : mauvais nom.c")).to_be_visible()
    expect(fichier(page, "capteurs/table.csv")).to_be_visible()
    expect(page.locator(".tab.active .tab-name")).to_have_text("table.csv")
    expect(page.locator(".fp-kind")).to_have_text("texte")


# --- exécuter, corriger ---------------------------------------------------------------------------------------------------

def test_arguments_et_erreurs(atelier):
    """Les arguments du programme arrivent dans argv, guillemets compris. Une faute du compilateur, puis une de l'éditeur de
    liens, sont dans la liste des erreurs, au nom de leur fichier, et mènent à leur ligne ; corrigées, elles s'effacent."""
    srv, page = atelier
    ouvre(page, "main.cpp")
    page.locator("#dock-tools .args").fill('-v "deux mots"')
    page.locator(ZONE).focus()
    assert "".join(execute(page)) == "-v\ndeux mots\n21\n"

    ouvre(page, "capteurs/sonde.cpp")
    page.locator(ZONE).fill('#include "sonde.h"\n\nint sonde(int n)\n{\n    return m + 1;\n}\n')
    page.keyboard.press("F5")
    expect(page.locator("#err-count")).to_have_text("1", timeout=60000)
    ouvre(page, "main.cpp")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    faute = page.locator(".diag.error")
    expect(faute.locator(".diag-vi")).to_have_text("sonde.cpp")
    expect(faute).to_contain_text("code/capteurs/sonde.cpp, ligne 5")
    expect(fichier(page, "capteurs/sonde.cpp").locator(".dot-error")).to_have_count(1)
    # Replié, son dossier répond de ce qu'il cache.
    expect(dossier(page, "capteurs").locator(".dot-error")).to_have_count(0)
    dossier(page, "capteurs").click()
    expect(fichier(page, "capteurs/sonde.cpp")).to_have_count(0)
    expect(dossier(page, "capteurs").locator(".dot-error")).to_have_count(1)
    dossier(page, "capteurs").click()
    expect(fichier(page, "capteurs/sonde.cpp")).to_be_visible()
    faute.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / capteurs/sonde.cpp")
    page.wait_for_function("() => { const e = document.querySelector('.fp textarea'); return e.value.slice(e.selectionStart, e.selectionEnd) === '    return m + 1;'; }")

    # La fonction disparaît : c'est l'éditeur de liens qui le dit, et sa faute est à la ligne de l'appel.
    page.locator(ZONE).fill('#include "sonde.h"\n')
    page.keyboard.press("F5")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    lien = page.locator(".diag.error", has_text="sonde(int)")
    expect(lien.locator(".diag-vi")).to_have_text("main.cpp", timeout=60000)
    lien.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / main.cpp")
    page.wait_for_function("() => { const e = document.querySelector('.fp textarea'); return e.value.slice(e.selectionStart, e.selectionEnd).includes('sonde(20)'); }")
    ouvre(page, "capteurs/sonde.cpp")
    page.locator(ZONE).fill(CAPTEUR["capteurs/sonde.cpp"])
    assert "21\n" in "".join(execute(page))
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-errors")).to_contain_text("Rien de signalé dans le projet « Capteur »")


def test_retrouver_au_rechargement(atelier):
    """Les onglets, le fichier affiché d'un sous-dossier et les dossiers repliés reviennent au rechargement ; un premier
    passage sur un workspace dont le projet actif est textuel s'ouvre sur son main."""
    srv, page = atelier
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / main.cpp")
    ouvre(page, "capteurs/sonde.h")
    dossier(page, "capteurs").click()
    expect(fichier(page, "capteurs/sonde.h")).to_have_count(0)
    page.reload()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Capteur / capteurs/sonde.h")
    expect(page.locator(ZONE)).to_have_value(CAPTEUR["capteurs/sonde.h"])
    expect(page.locator(".tab")).to_have_count(2)
    expect(dossier(page, "capteurs")).to_be_visible()
    assert lignes(page) == ["capteurs/", "main.cpp"]
    choisit(page, page.locator(".tab.active"), "Montrer dans l'arborescence")
    expect(fichier(page, "capteurs/sonde.h")).to_be_visible()
    expect(projet(page, "Capteur")).to_contain_class("current")
    neuve = page.context.browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    neuve.goto(srv.url + "/")
    expect(neuve.locator(".tab.active")).to_have_attribute("title", "Capteur / main.cpp")
    neuve.context.close()
    assert json.loads(open(os.path.join(srv.workspace, "Capteur", "project.json"), encoding="utf-8").read())["kind"] == "text"
