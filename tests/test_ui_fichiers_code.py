"""Les fichiers C et C++ libres dans l'éditeur : en créer depuis l'arbre du projet, les écrire, poser leurs fonctions sur un
diagramme et exécuter ; une erreur du compilateur mène à sa ligne ; un fichier changé par un autre programme n'est ni
perdu ni écrasé ; ajouter, renommer, supprimer ; les onglets retrouvés au rechargement.

    python3 -m pytest tests/test_ui_fichiers_code.py
"""
import os

import pytest
from playwright.sync_api import expect

from harness import Server
from test_ui import app, browser, choose, new_project, open_vi, pin, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save

ZONE = '.fp [data-key="fp-text"]'


def new_file(page, project, name):
    page.locator(f'.tree-row.project[data-project="{project}"]').click(button="right")
    page.locator(".menu-item", has_text="Ajouter").click()
    page.locator(".menu-item", has_text="Nouveau fichier C/C++…").click()
    page.locator('.dialog [data-key="nf-name"]').fill(name)
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(name)
    expect(page.locator(ZONE)).to_be_visible()


def open_file(page, project, name):
    page.locator(f'.tree-row.file-row[data-project="{project}"][data-file="{name}"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(name)
    expect(page.locator(ZONE)).to_be_visible()


def on_disk(srv, project, name):
    with open(os.path.join(srv.workspace, project, "code", name), encoding="utf-8", newline="") as f:
        return f.read()


def test_ecrire_un_fichier_et_l_appeler(app):
    """« outils.h » et « outils.cpp » créés depuis le menu du projet ; la fonction de l'en-tête, une fois enregistré, est sous
    lui dans l'arbre et dans la famille « Fichiers C/C++ » ; glissée sur Main, elle s'exécute. F5 enregistre d'abord les
    fichiers modifiés. Une faute du compilateur est dans la liste des erreurs, et mène à sa ligne."""
    srv, page = app
    new_project(page, "Libre")
    new_file(page, "Libre", "outils.h")
    page.locator(ZONE).fill("#pragma once\n\nint tripler(int n);\n")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    save(page)
    assert on_disk(srv, "Libre", "outils.h") == "#pragma once\n\nint tripler(int n);\n"
    fonction = page.locator('.code-fn-row[data-codefile="outils.h"]')
    expect(fonction).to_have_text("ƒtripler")
    for combien in (0, 1):                                             # l'en-tête se replie sur ses fonctions, et les remontre
        page.locator('.tree-row[data-project="Libre"][data-file="outils.h"] .twisty').click()
        expect(fonction).to_have_count(combien)

    new_file(page, "Libre", "outils.cpp")
    page.locator(ZONE).fill('#include "outils.h"\n\nint tripler(int n) {\n    return 3 * n;\n}\n')
    expect(page.locator(".fp-gutter")).to_have_text("1\n2\n3\n4\n5\n6\n", use_inner_text=False)
    # La couleur est exactement sous le texte, et les numéros en face des lignes.
    haut = page.evaluate("""() => ['.fp [data-key="fp-text"]', '.fp .cf-hl', '.fp-gutter'].map((s) => {
      const e = document.querySelector(s), c = getComputedStyle(e);
      return [e.getBoundingClientRect().top + parseFloat(c.borderTopWidth) + parseFloat(c.paddingTop), c.lineHeight, c.fontSize];
    })""")
    assert haut[0] == haut[1] == haut[2], haut

    open_vi(page, "Main", project="Libre")
    page.locator('.code-fn-row[data-fn="tripler"]').drag_to(page.locator("#canvas"), target_position={"x": 420, "y": 200})
    expect(page.locator('.node[data-id="n1"]')).to_have_count(1)
    pin(page, "n1", "n").click(button="right")
    choose(page, "Créer une constante")
    page.locator('.node[data-id="n2"]').dblclick()
    page.locator(".inline-edit").fill("14")
    page.keyboard.press("Enter")
    pin(page, "n1", "result").click(button="right")
    choose(page, "Créer une sortie du VI", "triple")
    expect_no_error(page)
    out = run(page)
    assert program_lines(out) == ["triple = 42"], out
    assert saved_vi(srv, "Libre", "Main")["diagram"]["nodes"][0]["type"] == "fn.tripler"
    assert "return 3 * n;" in on_disk(srv, "Libre", "outils.cpp")    # enregistré par F5

    open_pose(page, 900, 60)
    tile(page, "Fichiers C/C++").hover()
    expect(plate(page).locator(".pose-head")).to_have_text(["outils.h"])
    expect(plate(page).locator(".pose-name")).to_have_text(["tripler"])
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    open_file(page, "Libre", "outils.cpp")
    page.locator(ZONE).fill('#include "outils.h"\n\nint tripler(int n) {\n    return absente * n;\n}\n')
    run(page)
    open_vi(page, "Main", project="Libre")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    faute = page.locator(".diag.error", has_text="absente").first
    expect(faute).to_contain_text("code/outils.cpp, ligne 4")
    faute.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("outils.cpp")
    expect(page.locator(".fp-note.error").first).to_contain_text("ligne 4")
    assert page.locator(ZONE).evaluate("(e) => e.value.slice(e.selectionStart, e.selectionEnd)") == "    return absente * n;"
    # Corrigée et enregistrée, elle n'est plus signalée.
    page.locator(ZONE).fill('#include "outils.h"\n\nint tripler(int n) {\n    return 4 * n;\n}\n')
    save(page)
    expect(page.locator(".fp-note.error")).to_have_count(0)
    out = run(page)
    assert program_lines(out) == ["triple = 56"], out


def test_la_page_garde_son_etat(app):
    """D'un onglet à l'autre, le texte garde son curseur, son défilement et Ctrl+Z ; les numéros suivent le défilement. Au
    rechargement de la page, l'onglet revient. Ce qui ne devient pas un bloc se dit sous l'en-tête."""
    srv, page = app
    new_project(page, "Etat")
    new_file(page, "Etat", "long.h")
    texte = "#pragma once\n" + "".join(f"int f{n}(int a);\n" for n in range(200)) + "int variable(const char* format, ...);\n"
    page.locator(ZONE).fill(texte)
    save(page)
    expect(page.locator(".fp-note")).to_have_count(1)
    expect(page.locator(".fp-note")).to_contain_text("« variable » n'est pas un bloc")
    page.locator(".fp-note").click()
    lu = """() => { const e = document.querySelector('.fp [data-key="fp-text"]'); return [e.scrollTop, e.selectionStart]; }"""
    haut, curseur = page.evaluate(lu)
    assert haut > 1000 and texte[curseur:].startswith("int variable")
    page.wait_for_function("""(y) => document.querySelector('.fp-gutter').scrollTop === y""", arg=haut)
    page.keyboard.press("Home")
    page.keyboard.type("//")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    open_vi(page, "Main", project="Etat")
    open_file(page, "Etat", "long.h")
    assert page.evaluate(lu) == [haut, curseur + 2]
    page.locator(ZONE).focus()
    page.keyboard.press("Control+z")        # deux lettres tapées d'un trait se défont d'un coup (après la 0.62)
    expect(page.locator(ZONE)).to_have_value(texte)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    page.reload()
    expect(page.locator(".tab.active .tab-name")).to_have_text("long.h")
    expect(page.locator(ZONE)).to_have_value(texte)


def test_ajouter_renommer_supprimer(app, tmp_path):
    """« Fichiers C/C++ existants… » en copie plusieurs, et dit lequel ne convient pas ; renommé, l'onglet suit et garde sa
    modification en cours ; supprimé, le fichier quitte l'arbre et son onglet se ferme."""
    srv, page = app
    new_project(page, "Ajout")
    (tmp_path / "calcul.h").write_text("int doubler(int n);\n", encoding="utf-8")
    (tmp_path / "calcul.c").write_text('#include "calcul.h"\nint doubler(int n) { return 2 * n; }\n', encoding="utf-8")
    (tmp_path / "vieux.c").write_bytes("/* été */\n".encode("latin-1"))
    with page.expect_file_chooser() as choix:
        page.locator('.tree-row.project[data-project="Ajout"]').click(button="right")
        page.locator(".menu-item", has_text="Ajouter").click()
        page.locator(".menu-item", has_text="Fichiers C/C++ existants…").click()
    choix.value.set_files([str(tmp_path / n) for n in ("calcul.h", "calcul.c", "vieux.c")])
    expect(page.locator(".toast", has_text="vieux.c : ce n'est pas un texte en UTF-8.")).to_be_visible()
    lignes = page.locator('.file-row[data-project="Ajout"]')
    expect(lignes).to_have_count(2)
    expect(page.locator(".tab.active .tab-name")).to_have_text("calcul.h")

    page.locator(ZONE).fill("int doubler(int n);\nint quadrupler(int n);\n")
    lignes.filter(has_text="calcul.h").click(button="right")
    page.locator(".menu-item", has_text="Renommer…").click()
    page.locator(".dialog input").fill("doubles.h")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("doubles.h")
    expect(page.locator(".fp-bar h1")).to_have_text("code/doubles.h")
    expect(page.locator(ZONE)).to_have_value("int doubler(int n);\nint quadrupler(int n);\n")
    save(page)
    assert sorted(os.listdir(os.path.join(srv.workspace, "Ajout", "code"))) == ["calcul.c", "doubles.h"]
    assert "quadrupler" in on_disk(srv, "Ajout", "doubles.h")

    lignes.filter(has_text="doubles.h").click(button="right")
    page.locator(".menu-item", has_text="Supprimer…").click()
    page.locator(".dialog button", has_text="Supprimer").click()
    expect(lignes).to_have_count(1)
    expect(page.locator(".tab", has_text="doubles.h")).to_have_count(0)
    assert os.listdir(os.path.join(srv.workspace, "Ajout", "code")) == ["calcul.c"]


@pytest.fixture()
def libre(browser):
    """Comme app, sans refuser les erreurs de la console : le navigateur y inscrit le refus (409) qu'on provoque ici."""
    with Server() as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page
        page.close()


def test_un_fichier_change_ailleurs(libre):
    """Changé par un autre éditeur : sans modification en cours, il est relu au retour dans la fenêtre ; avec, Filaire
    demande avant d'écraser, annuler ne perd rien, F5 ne lance rien, et « Écraser » enregistre."""
    srv, page = libre
    new_project(page, "Ailleurs")
    new_file(page, "Ailleurs", "a.cpp")
    chemin = os.path.join(srv.workspace, "Ailleurs", "code", "a.cpp")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("int dehors = 1;\n")
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    expect(page.locator(ZONE)).to_have_value("int dehors = 1;\n")

    page.locator(ZONE).fill("int dedans = 1;\n")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("int dehors = 2;\n")
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.keyboard.press("Control+s")
    expect(page.locator(".dialog")).to_contain_text("Écraser le fichier ?")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator(ZONE)).to_have_value("int dedans = 1;\n")
    assert on_disk(srv, "Ailleurs", "a.cpp") == "int dehors = 2;\n"
    page.keyboard.press("F5")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator(".toast, #console-out", has_text="rien n'a été lancé").first).to_be_visible()
    page.locator(ZONE).focus()
    page.keyboard.press("Control+s")
    page.locator(".dialog button", has_text="Écraser").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert on_disk(srv, "Ailleurs", "a.cpp") == "int dedans = 1;\n"
