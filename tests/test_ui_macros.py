"""Macros dans l'éditeur (0.25) : la page « Macros » du projet, les macros d'un VI (sur leur page depuis
la 0.28), la désactivation « selon une condition » et le nœud « Valeur d'une macro ».

    python3 -m pytest tests/test_ui_macros.py
"""
import json
import os
import re

from playwright.sync_api import expect

from test_core import make_project, node, wire
from test_execution import frame
from test_macros import say, write_macros
from test_structures import struct
from test_ui import app, browser, place, run, saved_vi  # noqa: F401
from test_ui import wire as drag_wire
from test_ui_execution import errors_tab, program_lines, select_structure, structure
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save
from test_variables import show


def macros_of(srv, project):
    return [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == project][0]["macros"]


def expect_macros(srv, project, wanted, page):
    for _ in range(50):
        if macros_of(srv, project) == wanted:
            return
        page.wait_for_timeout(100)
    assert macros_of(srv, project) == wanted


def mfield(page, what, k):
    return page.locator(f'#page [data-key="m-{what}-{k}"]')


def test_page_des_macros(app):
    srv, page = app
    a_nodes, a_wires = say("a", "simulation", 30, 40)
    i_nodes, i_wires = say("i", "banc réel", 30, 40)
    box = struct("d", "disable", 40, 40, 420, 150, frames=[frame(a_nodes, a_wires), frame(i_nodes, i_wires)], state="macro", condition="defined(SIMULATION)")
    prepared(srv, page, "Banc", {"Main": ([box], [])})
    expect(page.locator('.node[data-id="d"] .state-chip text')).to_have_text("#ifdef SIMULATION")
    expect(page.locator('.node[data-id="d"].idle')).to_have_count(1)            # le cadre Actif est affiché, et écarté
    assert program_lines(run(page)) == ["banc réel"]

    # La page : vide d'abord ; une macro ajoutée prend le focus de son nom.
    page.locator('.tree-row.macros[data-project="Banc"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros")
    expect(page.locator("#page .page-empty")).to_contain_text("Ce projet n'a pas encore de macro.")
    expect(page.locator("#inspector .insp-title")).to_have_text("Macros")
    page.locator('#page [data-key="m-add"]').click()
    expect(mfield(page, "name", 0)).to_be_focused()
    expect(mfield(page, "name", 0)).to_have_value("MACRO")
    page.keyboard.type("SIMULATION")
    page.keyboard.press("Enter")
    expect_macros(srv, "Banc", [{"name": "SIMULATION"}], page)
    expect(page.locator('.tree-row.macros[data-project="Banc"] .tree-count')).to_have_text("1")
    with open(os.path.join(srv.workspace, "Banc", "macros.json"), encoding="utf-8") as f:
        assert json.load(f)["macros"] == [{"name": "SIMULATION"}]

    page.locator('#page [data-key="m-add"]').click()
    expect(mfield(page, "name", 1)).to_be_focused()
    page.keyboard.type("NB_VOIES")
    page.keyboard.press("Enter")
    mfield(page, "value", 1).fill("8")
    mfield(page, "value", 1).press("Enter")
    mfield(page, "desc", 1).fill("voies du banc")
    mfield(page, "desc", 1).press("Enter")
    expect_macros(srv, "Banc", [{"name": "SIMULATION"}, {"name": "NB_VOIES", "value": "8", "description": "voies du banc"}], page)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("#define SIMULATION")
    expect(code).to_contain_text("// voies du banc")

    # Un nom mal formé est dit sur la page ; décochée, une macro reste mais n'est plus définie.
    mfield(page, "name", 1).fill("nb voies")
    mfield(page, "name", 1).press("Enter")
    expect(page.locator("#page .page-faults")).to_contain_text("un nom de macro commence par une capitale")
    # Dans l'onglet Erreurs, la faute ramène à la page.
    page.locator('.tab[title="Banc / Main"]').click()
    errors_tab(page).filter(has_text="nb voies").first.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros")
    page.locator(".dock-tabs button", has_text="Code C++").click()
    mfield(page, "name", 1).fill("NB_VOIES")
    mfield(page, "name", 1).press("Enter")
    expect(page.locator("#page .page-faults")).to_have_count(0)
    mfield(page, "active", 0).uncheck()
    expect_macros(srv, "Banc", [{"name": "SIMULATION", "active": False}, {"name": "NB_VOIES", "value": "8", "description": "voies du banc"}], page)
    expect(page.locator("#page tr.m-row.off")).to_have_count(1)
    expect(code).to_contain_text("// #define SIMULATION   (désactivée)")
    mfield(page, "active", 0).check()
    expect_macros(srv, "Banc", [{"name": "SIMULATION"}, {"name": "NB_VOIES", "value": "8", "description": "voies du banc"}], page)

    # De retour sur le VI : la condition est vraie, le cadre Actif n'est plus écarté.
    page.locator('.tab[title="Banc / Main"]').click()
    expect(page.locator('.node[data-id="d"].idle')).to_have_count(0)
    assert program_lines(run(page)) == ["simulation"]

    # Retirer : la ligne part, et macros.json avec la dernière.
    page.locator('.tab[title="Banc / Macros"]').click()
    page.locator('#page [data-key="m-remove-1"]').click()
    expect_macros(srv, "Banc", [{"name": "SIMULATION"}], page)
    page.locator('#page [data-key="m-remove-0"]').click()
    expect_macros(srv, "Banc", [], page)
    assert not os.path.exists(os.path.join(srv.workspace, "Banc", "macros.json"))
    expect(page.locator('.tree-row.macros[data-project="Banc"] .tree-count')).to_have_count(0)


def test_desactivation_selon_une_condition(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Cond")
    write_macros(d, [{"name": "SIMULATION"}, {"name": "NB_VOIES", "value": "8"}])
    a_nodes, a_wires = say("a", "grand", 30, 40)
    i_nodes, i_wires = say("i", "petit", 30, 40)
    box = struct("d", "disable", 40, 40, 420, 150, frames=[frame(a_nodes, a_wires), frame(i_nodes, i_wires)], state="off")
    prepared(srv, page, "Cond", {"Main": ([box], [])})
    assert program_lines(run(page)) == ["petit"]

    # Le menu de la structure : la condition se saisit, et la désactivation la suit.
    page.locator('.node[data-id="d"] > .legend .nt-legend').first.click(button="right")
    page.locator(".menu-item", has_text="Activer selon une condition (#if)…").click()
    expect(page.locator(".dialog")).to_contain_text("Macros définies : SIMULATION, NB_VOIES.")
    page.locator(".dialog input").fill("NB_VOIES > 4")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator('.node[data-id="d"] .state-chip text')).to_have_text("#if NB_VOIES > 4")
    expect_no_error(page)
    expect(page.locator('.node[data-id="d"].idle')).to_have_count(0)            # Actif affiché, et retenu
    assert program_lines(run(page)) == ["grand"]

    # Dans les propriétés : la condition, sa directive, ce qu'elle vaut maintenant.
    select_structure(page, "d")
    panel = page.locator("#inspector")
    expect(panel.locator('[data-key="state"]')).to_have_value("macro")
    field = panel.locator('[data-key="condition"]')
    expect(field).to_have_value("NB_VOIES > 4")
    expect(panel).to_contain_text("en ce moment vraie : le cadre Actif est compilé")
    field.fill("!defined(SIMULATION)")
    field.press("Enter")
    expect(page.locator('.node[data-id="d"] .state-chip text')).to_have_text("#ifndef SIMULATION")
    expect(page.locator('.node[data-id="d"].idle')).to_have_count(1)
    expect(panel).to_contain_text("en ce moment fausse : le cadre Inactif est compilé")
    assert program_lines(run(page)) == ["petit"]
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("#ifndef SIMULATION")

    # Une condition qui ne se lit pas : l'erreur est dite, les deux cadres comptent.
    field = panel.locator('[data-key="condition"]')
    field.fill("NB_VOIES >")
    field.press("Enter")
    expect(errors_tab(page).first).to_contain_text("La condition de cette désactivation ne se lit pas : la condition s'arrête trop tôt.")
    expect(page.locator('.node[data-id="d"].idle')).to_have_count(0)

    # Un clic sur la pastille rouvre la condition.
    page.locator('.node[data-id="d"] .state-chip').click()
    expect(page.locator(".dialog input")).to_have_value("NB_VOIES >")
    page.locator(".dialog input").fill("defined(SIMULATION) && NB_VOIES == 8")
    page.locator(".dialog button[type=submit]").click()
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Cond", "Main")
    assert vi["format"] == 17
    assert structure(vi, "d")["props"] == {"state": "macro", "condition": "defined(SIMULATION) && NB_VOIES == 8"}


def test_valeur_d_une_macro_et_macros_du_vi(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Valeurs")
    write_macros(d, [{"name": "SIMULATION"}, {"name": "NB_VOIES", "value": "8"}, {"name": "NOM", "value": "\"banc B\""}])
    prepared(srv, page, "Valeurs", {"Main": ([show("s", 400, 100)], [])})

    # Posée depuis la palette : la première macro qui a une valeur.
    place(page, "Valeur d'une macro", 160, 100)                                # n1
    expect(page.locator('.node[data-id="n1"] .nt-macro')).to_have_text("NB_VOIES")
    expect(page.locator('.node[data-id="n1"]')).to_have_class(re.compile(r"\bt-i32\b"))
    drag_wire(page, ("n1", "out"), ("s", "x"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["8"]

    # Le chevron : la liste des macros ; une macro sans valeur s'y voit, mais ne se choisit pas.
    page.locator('.node[data-id="n1"] .macro-pick').click()
    expect(page.locator(".menu-item", has_text="SIMULATION")).to_be_disabled()
    page.locator(".menu-item", has_text="NOM").click()
    expect(page.locator('.node[data-id="n1"] .nt-macro')).to_have_text("NOM")
    expect(page.locator('.node[data-id="n1"]')).to_have_class(re.compile(r"\bt-string\b"))
    assert program_lines(run(page)) == ["banc B"]

    # Les macros du VI, sur leur page (0.28) : l'inspecteur du VI y mène, d'un clic sur le fond.
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + 600, box["y"] + 400)
    panel = page.locator("#inspector")
    expect(panel.locator('[data-key="vi-macros"]')).to_contain_text("Aucune.")
    panel.locator('[data-key="vm-open"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros de Main")
    expect(page.locator("#page .page-empty")).to_contain_text("Ce VI n'a pas encore de macro.")
    page.locator('#page [data-key="m-add"]').click()
    expect(mfield(page, "name", 0)).to_be_focused()
    expect(mfield(page, "name", 0)).to_have_value("MACRO")
    page.keyboard.type("VOIE")
    page.keyboard.press("Enter")
    mfield(page, "value", 0).fill("3")
    mfield(page, "value", 0).press("Enter")
    expect(page.locator('.tab[title="Valeurs / Main"] .dot-dirty')).to_have_count(1)   # c'est le VI qui a changé
    # Le nœud la propose aussitôt, dans les propriétés comme dans la liste.
    page.locator('.tab[title="Valeurs / Main"]').click()
    page.locator('.node[data-id="n1"] .nt-macro').click()
    panel.locator('[data-key="macro-name"]').select_option("VOIE")
    expect(page.locator('.node[data-id="n1"] .nt-macro')).to_have_text("VOIE")
    expect(page.locator('.node[data-id="n1"]')).to_have_class(re.compile(r"\bt-i32\b"))
    assert program_lines(run(page)) == ["3"]
    save(page)
    vi = saved_vi(srv, "Valeurs", "Main")
    assert vi["format"] == 17
    assert vi["macros"] == [{"name": "VOIE", "value": "3"}]
    assert [n for n in vi["diagram"]["nodes"] if n["id"] == "n1"][0]["props"] == {"name": "VOIE"}

    # Retirée sur sa page, la macro manque au nœud ; Ctrl+Z, sur la page même, la rend.
    page.locator('.tab[title="Valeurs / Macros de Main"]').click()
    page.locator('#page [data-key="m-remove-0"]').click()
    expect(mfield(page, "name", 0)).to_have_count(0)
    expect(errors_tab(page).first).to_contain_text("La macro « VOIE » n'existe ni sur la page des macros du projet, ni dans ce VI.")
    page.keyboard.press("Control+z")
    expect(mfield(page, "name", 0)).to_have_value("VOIE")
    expect_no_error(page)
