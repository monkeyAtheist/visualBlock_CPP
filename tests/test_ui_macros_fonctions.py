"""Macros-fonctions et directives dans l'éditeur (0.28) : la page des macros et ses directives emboîtées,
la page des macros d'un VI, le bloc « Appeler une macro », #ifdef, #ifndef et #if dans le menu de pose et
dans « Placer dans », la complétion d'un nœud de code, la norme du C++ d'un projet.

    python3 -m pytest tests/test_ui_macros_fonctions.py
"""
import json
import os
import re

from playwright.sync_api import expect

from test_core import make_project, node, wire
from test_code import code
from test_macros import write_macros
from test_ui import app, browser, place, run, saved_vi  # noqa: F401
from test_ui import wire as drag_wire
from test_ui_execution import errors_tab, program_lines
from test_ui_extraction import prepared
from test_ui_macros import expect_macros, mfield
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import at, expect_no_error, save
from test_variables import const, show


def menu_item(page, label):
    """L'entrée de menu dont le libellé est exactement label (son indication à part)."""
    return page.locator(".menu-item").filter(has=page.locator("span:first-child", has_text=re.compile("^" + re.escape(label) + "$"))).last


def row_menu(page, k, *path):
    """Le menu « ⋯ » de la ligne k, puis ses entrées, dans l'ordre (un sous-menu, puis son entrée)."""
    page.locator(f'#page [data-key="m-menu-{k}"]').click()
    for label in path:
        menu_item(page, label).click()


def compiled(page):
    return page.locator("#page td.m-live").all_inner_texts()


def test_page_des_macros_et_ses_directives(app):
    srv, page = app
    prepared(srv, page, "Banc", {"Main": ([], [])})
    page.locator('.tree-row.macros[data-project="Banc"]').click()

    # Une macro, puis une condition : #ifdef et son #endif, le nom de la macro testée à saisir.
    page.locator('#page [data-key="m-add"]').click()
    expect(mfield(page, "name", 0)).to_be_focused()
    page.keyboard.type("SIMULATION")
    page.keyboard.press("Enter")
    page.locator('#page [data-key="m-add-directive"]').click()
    menu_item(page, "#ifdef … #endif").click()
    expect(mfield(page, "text", 1)).to_be_focused()
    page.keyboard.type("SIMULATION")
    page.keyboard.press("Enter")
    expect_macros(srv, "Banc", [{"name": "SIMULATION"}, {"directive": "ifdef", "name": "SIMULATION"}, {"directive": "endif"}], page)

    # Dans la condition : une macro, un #else, une autre macro. Ce qu'entoure la condition est décalé.
    row_menu(page, 1, "Insérer dessous", "Une macro")
    expect(mfield(page, "name", 2)).to_be_focused()
    page.keyboard.type("NB_VOIES")
    page.keyboard.press("Enter")
    mfield(page, "value", 2).fill("4")
    mfield(page, "value", 2).press("Enter")
    row_menu(page, 2, "Insérer dessous", "#else")
    row_menu(page, 3, "Insérer dessous", "Une macro")
    expect(mfield(page, "name", 4)).to_be_focused()
    page.keyboard.type("NB_VOIES")
    page.keyboard.press("Enter")
    mfield(page, "value", 4).fill("16")
    mfield(page, "value", 4).press("Enter")
    expect_macros(srv, "Banc", [
        {"name": "SIMULATION"}, {"directive": "ifdef", "name": "SIMULATION"}, {"name": "NB_VOIES", "value": "4"}, {"directive": "else"},
        {"name": "NB_VOIES", "value": "16"}, {"directive": "endif"}], page)
    # En une fois : la page se redessine quand l'enregistrement répond, et une case qui n'y est plus n'a plus de style.
    depth = page.evaluate("() => [...document.querySelectorAll('#page td.m-what')].map((e) => getComputedStyle(e).getPropertyValue('--depth'))")
    assert depth == ["0", "0", "1", "0", "1", "0"]
    expect(page.locator("#page .m-directive")).to_have_text(["#ifdef", "#else", "#endif"])
    # La colonne « Compilée » suit la dernière vérification.
    expect(page.locator("#page td.m-live").nth(4)).to_have_text("jamais")
    assert compiled(page) == ["toujours", "toujours", "toujours", "toujours", "jamais", "toujours"]
    expect(page.locator("#page tr.m-row.dead")).to_have_count(1)
    mfield(page, "active", 0).uncheck()
    expect(page.locator("#page td.m-live").nth(2)).to_have_text("jamais")
    assert compiled(page) == ["toujours", "toujours", "jamais", "toujours", "toujours", "toujours"]
    page.locator(".dock-tabs button", has_text="Code C++").click()
    code_ = page.locator("#pane-code .code")
    expect(code_).to_contain_text("#ifdef SIMULATION")
    expect(code_).to_contain_text("#  define NB_VOIES 16")

    # Une macro-fonction : ses paramètres, son corps, une instruction ou non.
    page.locator('#page [data-key="m-add-function"]').click()
    expect(mfield(page, "name", 6)).to_be_focused()
    page.keyboard.type("CARRE")
    page.keyboard.press("Enter")
    mfield(page, "value", 6).fill("((x) * (x))")
    mfield(page, "value", 6).blur()
    expect_macros(srv, "Banc", [
        {"name": "SIMULATION", "active": False}, {"directive": "ifdef", "name": "SIMULATION"}, {"name": "NB_VOIES", "value": "4"}, {"directive": "else"},
        {"name": "NB_VOIES", "value": "16"}, {"directive": "endif"}, {"name": "CARRE", "params": ["x"], "value": "((x) * (x))"}], page)
    expect(code_).to_contain_text("#define CARRE(x) ((x) * (x))")
    mfield(page, "statement", 6).check()
    expect(mfield(page, "result", 6)).to_be_disabled()
    mfield(page, "value", 6).fill("x = 0;\nx += 1;")
    mfield(page, "value", 6).blur()
    expect(code_).to_contain_text("#define CARRE(x) \\")
    expect(code_).to_contain_text("    do { \\")

    # Une faute se dit sous la table, et la ligne est marquée ; l'onglet Erreurs y ramène.
    mfield(page, "params", 6).fill("x, x")
    mfield(page, "params", 6).press("Enter")
    expect(page.locator("#page .page-faults")).to_contain_text("La macro « CARRE » du projet : deux paramètres s'appellent « x ».")
    expect(page.locator('#page tr.m-row[data-row="6"].bad')).to_have_count(1)
    page.locator('.tab[title="Banc / Main"]').click()
    errors_tab(page).filter(has_text="deux paramètres").first.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros")
    expect(page.locator('#page tr.m-row[data-row="6"].flash')).to_have_count(1)
    mfield(page, "params", 6).fill("x")
    mfield(page, "params", 6).press("Enter")
    expect(page.locator("#page .page-faults")).to_have_count(0)

    # Retirer la condition sans son contenu : les deux NB_VOIES se retrouvent sur le même chemin.
    row_menu(page, 1, "Retirer la condition, garder son contenu")
    expect(page.locator("#page .m-directive")).to_have_count(0)
    expect(page.locator("#page .page-faults")).to_contain_text("Deux macros du projet portent le nom « NB_VOIES » : la seconde redéfinirait la première.")
    # Entourer une ligne d'une condition : la première NB_VOIES n'est plus compilée. Puis une ligne descend et remonte.
    row_menu(page, 1, "Entourer d'une condition", "#ifdef … #endif")
    expect(mfield(page, "text", 1)).to_be_focused()
    page.keyboard.type("SIMULATION")
    page.keyboard.press("Enter")
    expect(page.locator("#page .page-faults")).to_have_count(0)
    page.locator('#page [data-key="m-down-0"]').click()
    expect(mfield(page, "name", 1)).to_have_value("SIMULATION")
    page.locator('#page [data-key="m-up-1"]').click()
    expect_macros(srv, "Banc", [
        {"name": "SIMULATION", "active": False}, {"directive": "ifdef", "name": "SIMULATION"}, {"name": "NB_VOIES", "value": "4"}, {"directive": "endif"},
        {"name": "NB_VOIES", "value": "16"}, {"name": "CARRE", "params": ["x"], "value": "x = 0;\nx += 1;", "statement": True}], page)
    with open(os.path.join(srv.workspace, "Banc", "macros.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 2


def test_macros_d_un_vi_sur_leur_page(app):
    srv, page = app
    prepared(srv, page, "Seul", {"Main": ([], []), "Mesure": ([], [])})
    # Depuis l'arborescence : la page du VI, à côté de son onglet, qui s'ouvre sans être affiché.
    page.locator('.tree-row.vi[data-vi="Mesure"]').click(button="right")
    menu_item(page, "Macros du VI").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros de Mesure")
    expect(page.locator('.tab[title="Seul / Mesure"]')).to_have_count(1)
    expect(page.locator("#inspector .insp-title")).to_have_text("Macros du VI")
    page.locator('#page [data-key="m-add-directive"]').click()
    menu_item(page, "#if … #endif").click()
    expect(mfield(page, "text", 0)).to_be_focused()
    page.keyboard.type("defined(FL_DEBUG)")
    page.keyboard.press("Enter")
    row_menu(page, 0, "Insérer dessous", "Une macro-fonction")
    expect(mfield(page, "name", 1)).to_be_focused()
    page.keyboard.type("TRACE")
    page.keyboard.press("Enter")
    expect(page.locator('.tab[title="Seul / Mesure"] .dot-dirty')).to_have_count(1)
    expect(page.locator("#page td.m-live").nth(1)).to_have_text("en Débogage")
    # Ctrl+S, sur la page, enregistre le VI.
    page.locator("#page h1").click()
    page.keyboard.press("Control+s")
    expect(page.locator('.tab[title="Seul / Mesure"] .dot-dirty')).to_have_count(0)
    vi = saved_vi(srv, "Seul", "Mesure")
    assert vi["format"] == 18
    assert vi["macros"] == [{"directive": "if", "condition": "defined(FL_DEBUG)"}, {"name": "TRACE", "params": ["x"], "value": "(x)"}, {"directive": "endif"}]
    # Le code C++ de la page est celui du VI.
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("#if defined(FL_DEBUG)\n#  define TRACE(x) (x)\n#endif")
    # Fermer le VI ferme la page de ses macros.
    page.locator('.tab[title="Seul / Mesure"] .tab-close').click()
    expect(page.locator('.tab[title="Seul / Macros de Mesure"]')).to_have_count(0)


def test_appeler_une_macro(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Appels")
    write_macros(d, [
        {"name": "PLUS_GRAND", "params": ["a", "b"], "value": "((a) > (b) ? (a) : (b))"},
        {"name": "TRACER", "params": ["..."], "value": "flrt::print(__VA_ARGS__);", "statement": True},
    ])
    prepared(srv, page, "Appels", {"Main": ([const("c1", "i32", 3, 40, 60), const("c2", "i32", 8, 40, 120), show("s", 420, 80)], [])})
    place(page, "Appeler une macro", 200, 80)
    call = page.locator(".node.k-macrocall")
    expect(call).to_have_count(1)
    n = call.get_attribute("data-id")
    expect(call.locator(".nt-macro")).to_have_text("PLUS_GRAND")
    expect(call.locator(".nt-pin")).to_have_text(["a", "b", "résultat"])
    drag_wire(page, ("c1", "out"), (n, "a1"))
    drag_wire(page, ("c2", "out"), (n, "a2"))
    drag_wire(page, (n, "out"), ("s", "x"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["8"]
    panel = page.locator("#inspector")
    expect(panel.locator('[data-key="macrocall-define"]')).to_have_text("#define PLUS_GRAND(a, b) ((a) > (b) ? (a) : (b))")
    expect(panel.locator('[data-key="macrocall-result"]')).to_contain_text("du type de sa première entrée")

    # Une autre macro, par le chevron : une instruction variadique ; la sortie et son fil disparaissent.
    call.locator(".macro-pick").click()
    menu_item(page, "TRACER(...)").click()
    expect(call.locator(".nt-macro")).to_have_text("TRACER")
    expect(call.locator(".nt-pin")).to_have_text(["…1"])
    expect(page.locator(".toast")).to_contain_text("ont pas pu suivre")
    page.locator('.node[data-id="s"]').click()          # « Afficher » a perdu son fil : TRACER affiche lui-même
    page.keyboard.press("Delete")
    # Ses arguments : de 0 à 16, par l'inspecteur.
    call.locator(".nt-macro").click()
    expect(panel.locator('[data-key="inputs"]')).to_have_text("1")
    panel.locator('[data-key="inputs-more"]').click()
    expect(call.locator(".nt-pin")).to_have_text(["…1", "…2"])
    drag_wire(page, ("c1", "out"), (n, "v"))
    drag_wire(page, ("c2", "out"), (n, "v2"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["3 8"]
    panel.locator('[data-key="inputs-less"]').click()
    panel.locator('[data-key="inputs-less"]').click()
    expect(panel.locator('[data-key="inputs"]')).to_have_text("0")
    expect(panel.locator('[data-key="inputs-less"]')).to_be_disabled()
    save(page)
    vi = saved_vi(srv, "Appels", "Main")
    assert vi["format"] == 18
    assert [x for x in vi["diagram"]["nodes"] if x["id"] == n][0]["props"] == {"name": "TRACER", "repeat": 0}


def test_ifdef_ifndef_et_if_dans_le_menu_de_pose(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Poses")
    write_macros(d, [{"name": "SIMULATION"}, {"name": "NB_VOIES", "value": "8"}])
    prepared(srv, page, "Poses", {"Main": ([show("s", 500, 400)], [])})
    open_pose(page, 160, 80)
    tile(page, "Structures").click()
    expect(plate(page).locator(".pose-head", has_text="Compilation conditionnelle")).to_have_count(1)
    plate(page).locator('.pose-item[title="#ifdef"]').click()
    expect(page.locator(".dialog")).to_contain_text("#ifdef : la macro testée")
    expect(page.locator(".dialog input")).to_have_value("SIMULATION")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".node.k-structure .state-chip text")).to_have_text("#ifdef SIMULATION")

    # Placer dans : la sélection entre dans un #ifndef.
    page.locator('.node[data-id="s"]').click(button="right")
    menu_item(page, "Placer dans").click()
    menu_item(page, "#ifndef…").click()
    page.locator(".dialog input").fill("NB_VOIES")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".node.k-structure .state-chip text")).to_have_text(["#ifdef SIMULATION", "#ifndef NB_VOIES"])
    save(page)
    vi = saved_vi(srv, "Poses", "Main")
    conditions = sorted(n["props"]["condition"] for n in vi["diagram"]["nodes"] if n["type"] == "disable")
    assert conditions == ["!defined(NB_VOIES)", "defined(SIMULATION)"]


def test_completion_dans_un_noeud_de_code(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Texte")
    write_macros(d, [{"name": "CARRE", "params": ["x"], "value": "((x) * (x))"}, {"name": "RAZ", "params": ["v"], "value": "v = 0;", "statement": True},
                     {"name": "SEUIL", "value": "4"}])
    prepared(srv, page, "Texte", {"Main": ([const("c", "f64", 2.0, 0, 60), code("k", 120, 60, "", inputs=[("x", "x", "f64")], outputs=[("y", "y", "f64")])],
                                           [wire(1, ("c", "out"), ("k", "x"))])})
    page.locator('.node[data-id="k"] .nt-code').last.dblclick()   # une ligne : entre deux, la souris est sur le bloc
    editor = page.locator("textarea.inline-edit.cpp")
    expect(editor).to_be_focused()
    # 0.31 : la liste s'ouvre d'elle-même dès la deuxième lettre d'un nom ; ce qui commence comme lui
    # d'abord, à la casse près.
    page.keyboard.type("y = CA")
    items = page.locator(".cf-complete .cf-label")
    expect(items.first).to_have_text("CARRE(x)")
    page.keyboard.press("Enter")
    expect(editor).to_have_value("y = CARRE()")
    # Entre ses parenthèses, l'aide de signature ; « ) » passe sur celle que la complétion a posée.
    expect(page.locator(".cf-sig .cf-sig-call")).to_have_text("CARRE(x)")
    page.keyboard.type("x) + SE")
    expect(items.first).to_have_text("SEUIL = 4")
    page.keyboard.press("Tab")
    page.keyboard.type(";")
    expect(editor).to_have_value("y = CARRE(x) + SEUIL;")
    page.keyboard.press("Enter")
    page.keyboard.press("Control+Space")
    # Tout ce que le code peut nommer : ses broches, les macros-fonctions et les macros du projet, puis
    # celles que le compilateur et Filaire définissent (FL_DEBUG…), le C++ et sa bibliothèque.
    expect(items.nth(0)).to_have_text("x")
    expect(items.nth(1)).to_have_text("y")
    expect(items.nth(2)).to_have_text("CARRE(x)")
    expect(items.nth(3)).to_have_text("RAZ(v)")
    expect(items.nth(4)).to_have_text("SEUIL = 4")
    expect(page.locator(".cf-complete .cf-item", has_text="FL_DEBUG")).to_have_count(1)
    page.keyboard.type("R")
    expect(items.first).to_have_text("RAZ(v)")
    page.keyboard.press("Escape")                      # ferme la liste, pas l'éditeur
    expect(page.locator(".cf-complete")).to_have_count(0)
    expect(editor).to_be_focused()
    page.keyboard.press("Backspace")
    page.keyboard.press("Control+Enter")
    expect(page.locator('.node[data-id="k"] .nt-code').first).to_have_text("y = CARRE(x) + SEUIL;")
    expect_no_error(page)


def test_norme_du_cpp(app):
    srv, page = app
    prepared(srv, page, "Norme", {"Main": ([], [])})
    page.locator('.tree-row.macros[data-project="Norme"]').click()
    panel = page.locator("#inspector")
    expect(panel.locator('[data-key="cpp-standard"]')).to_have_value("c++17")
    panel.locator('[data-key="cpp-standard"]').select_option("c++20")
    for _ in range(50):
        with open(os.path.join(srv.workspace, "Norme", "project.json"), encoding="utf-8") as f:
            if json.load(f).get("standard") == "c++20":
                break
        page.wait_for_timeout(100)
    with open(os.path.join(srv.workspace, "Norme", "project.json"), encoding="utf-8") as f:
        assert json.load(f)["standard"] == "c++20"
    # La page des options du projet la montre ; elle en choisit une autre.
    page.locator('.tree-row.project[data-project="Norme"]').click(button="right")
    menu_item(page, "Options du projet…").click()
    page.locator(".rub-item", has_text="Compilateur").click()
    norme = page.locator('[data-key="po-standard"]')
    expect(norme).to_have_value("c++20")
    assert norme.locator("option").all_inner_texts() == ["C++17", "C++20", "C++23"]
    norme.select_option("c++17")
    page.locator('.tree-row.macros[data-project="Norme"]').click()
    expect(panel.locator('[data-key="cpp-standard"]')).to_have_value("c++17")
