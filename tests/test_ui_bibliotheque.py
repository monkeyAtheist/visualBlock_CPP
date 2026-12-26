"""La sortie d'un projet en bibliothèque, dans l'éditeur (Playwright + Chromium) : le choix de la sortie, dans la fiche du VI
principal et dans le menu du projet ; « Exporter ce VI », dans sa fiche et dans son menu, avec le nom de sa fonction C, ou la
raison pour laquelle il ne s'exporte pas ; F5, qui compile la bibliothèque sans l'exécuter ; l'aide.

    python3 -m pytest tests/test_ui_bibliotheque.py
"""
import json
import os

from playwright.sync_api import expect

from test_bibliotheque import vi_de_recopies
from test_core import node
from test_face_avant import projet
from test_ui import activate, app, browser, open_vi  # noqa: F401
from test_ui_projets import menu, project_row, vi_row


def ouvre(srv, page):
    d = projet(srv.workspace, {"Main": ([node("s", "subvi", 200, 80, vi="Mesure")], [], []), "Mesure": vi_de_recopies(("a", "f64")),
                               "Textes": vi_de_recopies(("m", "string[]"))}, nom="Biblio")
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != "Biblio":
        activate(page, "Biblio")
    return d


def attend_projet(page, d, cles):
    """project.json finit par dire ceci."""
    for _ in range(100):
        with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
            data = json.load(f)
        if {k: data.get(k) for k in cles} == cles:
            return
        page.wait_for_timeout(50)
    raise AssertionError((data, cles))


def test_choisir_exporter_compiler(app):
    srv, page = app
    d = ouvre(srv, page)
    fiche = page.locator("#inspector")
    # Un programme : la fiche du VI principal a le choix de la sortie ; un autre VI ne parle de rien.
    open_vi(page, "Mesure", project="Biblio")
    expect(fiche.locator("h2, .insp-title").first).to_contain_text("Mesure")
    expect(fiche.locator('[data-key="project-output"], [data-key="vi-export"]')).to_have_count(0)
    open_vi(page, "Main", project="Biblio")
    expect(fiche.locator('[data-key="project-output"]')).to_have_value("exe")
    fiche.locator('[data-key="project-output"]').select_option("dll")
    attend_projet(page, d, {"type": "dll"})
    # Une bibliothèque sans export : la barre d'outils le montre.
    expect(page.locator("#btn-run")).to_have_class("tb primary broken")
    open_vi(page, "Mesure", project="Biblio")
    expect(fiche.locator('[data-key="vi-export-name"]')).to_have_text("Fonction C : Biblio_Mesure")
    fiche.locator('[data-key="vi-export"]').check()
    attend_projet(page, d, {"type": "dll", "exports": ["Mesure"]})
    expect(page.locator("#btn-run")).not_to_have_class("tb primary broken")
    expect(page.locator("#btn-run")).to_have_attribute("title", "Compiler la bibliothèque du projet actif, « Biblio » (F5). Pour essayer un VI : sa face-avant, « Exécuter ce VI »")
    # Un VI qui n'a pas d'équivalent en C : la case est grisée, et la fiche dit pourquoi.
    open_vi(page, "Textes", project="Biblio")
    expect(fiche.locator('[data-key="vi-export-name"]')).to_contain_text("« m » est de type tableau de chaînes")
    expect(fiche.locator('[data-key="vi-export"]')).to_be_disabled()
    # F5 compile, et ne lance rien.
    page.keyboard.press("F5")
    console = page.locator("#dock")
    expect(console).to_contain_text("Une bibliothèque ne s'exécute pas seule", timeout=60000)
    expect(console).to_contain_text("Biblio.h")
    assert {"libBiblio.so", "Biblio.h"} <= set(os.listdir(os.path.join(d, "build", "bin")))


def test_les_menus_et_l_aide(app):
    srv, page = app
    d = ouvre(srv, page)
    vi_row(page, "Biblio", "Mesure").click(button="right")
    expect(page.locator(".menu-item", has_text="Renommer…")).to_have_count(1)
    expect(page.locator(".menu-item", has_text="Exporter ce VI")).to_have_count(0)   # le projet est un programme
    page.keyboard.press("Escape")
    project_row(page, "Biblio").click(button="right")
    page.locator(".menu-item", has_text="Sortie").click()
    expect(page.locator(".menu-item", has_text="✓ Programme (.exe)")).to_have_count(1)
    page.locator(".menu-item", has_text="Bibliothèque statique (.lib)").click()
    attend_projet(page, d, {"type": "lib"})
    expect(page.locator("#btn-run")).to_have_class("tb primary broken")   # l'état relu : le menu du VI le sait
    menu(page, vi_row(page, "Biblio", "Mesure"), "Exporter ce VI")
    attend_projet(page, d, {"exports": ["Mesure"]})
    expect(page.locator("#btn-run")).not_to_have_class("tb primary broken")
    menu(page, vi_row(page, "Biblio", "Mesure"), "✓ Exporter ce VI")
    attend_projet(page, d, {"exports": None})
    open_vi(page, "Main", project="Biblio")
    page.locator('#inspector [data-help="bibliotheque"]').click()
    expect(page.locator(".help-topic.active")).to_have_attribute("data-topic", "bibliotheque")
