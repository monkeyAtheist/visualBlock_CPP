"""L'éditeur de code (0.31) dans l'éditeur web : la coloration, les contrôles et l'essai sur la page des
macros, et le même éditeur dans le nœud de code. La complétion du nœud de code est éprouvée dans
test_ui_macros_fonctions.py ; le découpage, le préprocesseur et les contrôles eux-mêmes le sont, sans
navigateur, par editeur.test.mjs (test_editeur.py).

    python3 -m pytest tests/test_ui_editeur.py
"""
from playwright.sync_api import expect

from test_code import code
from test_core import make_project, wire
from test_macros import write_macros
from test_ui import app, browser  # noqa: F401
from test_ui_extraction import prepared
from test_ui_macros import expect_macros, mfield
from test_ui_structures import expect_no_error
from test_variables import const


def layer(field):
    """Le calque coloré d'un champ de code : le <pre> posé sous la zone de saisie."""
    return field.locator("xpath=preceding-sibling::pre[contains(@class, 'cf-hl')]")


def problems_of(page, row):
    return page.locator(f'#page tr[data-row="{row}"] .cf-problem')


def selected(field):
    return field.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)")


def test_la_page_des_macros_colore_controle_et_essaie(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Texte")
    write_macros(d, [
        {"name": "SEUIL", "value": "4"},
        {"name": "CARRE", "params": ["x"], "value": "x * x"},
        {"name": "DOUBLE_SEUIL", "value": "SEUIL * 2"},
        {"directive": "if", "condition": "defined(FL_DEBUG)"},
        {"name": "TRACE", "params": ["m"], "value": "std::puts(m)"},
        {"directive": "else"},
        {"name": "TRACE", "params": ["m"], "value": ""},
        {"directive": "endif"},
    ])
    prepared(srv, page, "Texte", {"Main": ([], [])})
    page.locator('.tree-row.macros[data-project="Texte"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros")

    # Le corps de CARRE : ses paramètres en couleur, et le piège des parenthèses, signalé sous le champ.
    body = mfield(page, "value", 1)
    expect(layer(body).locator(".tk-param")).to_have_count(2)
    expect(problems_of(page, 1).filter(has_text="entourez le corps de parenthèses : 2 * CARRE(x) donnerait 2 * x * x")).to_have_count(1)
    param = problems_of(page, 1).filter(has_text="entourez x de parenthèses, (x)")
    expect(param).to_have_count(1)
    expect(layer(body).locator(".cf-warning")).not_to_have_count(0)
    # Un clic sur la remarque montre l'endroit dans le texte.
    param.click()
    expect(body).to_be_focused()
    assert selected(body) == "x"

    # L'essai : l'appel par défaut, puis celui qu'on écrit ; le corps corrigé change l'essai aussitôt.
    expect(mfield(page, "try-out", 1)).to_have_text("x * x")
    mfield(page, "try", 1).fill("CARRE(a + 1)")
    expect(mfield(page, "try-out", 1)).to_have_text("a + 1 * a + 1")
    body.fill("((x) * (x))")
    expect(mfield(page, "try-out", 1)).to_have_text("((a + 1) * (a + 1))")
    # Reste une remarque, qui n'est pas une faute : un argument comme i++ serait fait deux fois.
    expect(problems_of(page, 1)).to_have_text(["Remarque : x est évalué 2 fois : un argument comme i++ ou lire() le serait autant de fois"])
    expect(problems_of(page, 1)).to_have_class(["cf-problem info"])
    mfield(page, "try", 1).fill("CARRE(1, 2)")
    expect(page.locator('#page tr[data-row="1"] .m-try-error')).to_have_text("CARRE attend 1 argument, et en reçoit 2")
    body.blur()
    expect_macros(srv, "Texte", [
        {"name": "SEUIL", "value": "4"}, {"name": "CARRE", "params": ["x"], "value": "((x) * (x))"}, {"name": "DOUBLE_SEUIL", "value": "SEUIL * 2"},
        {"directive": "if", "condition": "defined(FL_DEBUG)"}, {"name": "TRACE", "params": ["m"], "value": "std::puts(m)"}, {"directive": "else"},
        {"name": "TRACE", "params": ["m"]}, {"directive": "endif"}], page)

    # Une macro qui en nomme une autre : sa valeur dépliée ; la macro nommée est colorée comme telle.
    expect(mfield(page, "expands", 2)).to_have_text("Dépliée : 4 * 2")
    expect(layer(mfield(page, "value", 2)).locator(".tk-macro")).to_have_text("SEUIL")
    expect(mfield(page, "expands", 0)).to_be_hidden()                        # 4 se déplie en lui-même

    # Les deux TRACE : hors Débogage, la seconde ; en Débogage, la première.
    expect(mfield(page, "try-out", 6)).to_have_text("")
    mfield(page, "try-debug", 6).check()
    expect(mfield(page, "try-out", 6)).to_have_text("std::puts(m)")
    expect(mfield(page, "try-out", 4)).to_have_text("std::puts(m)")

    # La condition d'un #if : colorée, et contrôlée elle aussi.
    condition = page.locator('#page [data-key="m-text-3"]')
    expect(layer(condition).locator("span", has_text="FL_DEBUG").first).to_be_visible()
    condition.fill("defined(FL_DEBUG")
    expect(problems_of(page, 3).first).to_contain_text("« ( » sans sa « ) »")
    expect(problems_of(page, 3).first).to_have_class("cf-problem error")


def test_le_noeud_de_code_colore_et_controle(app):
    srv, page = app
    d = make_project(srv.workspace, {"Main": ([], [])}, name="Code")
    write_macros(d, [{"name": "CARRE", "params": ["x"], "value": "((x) * (x))"}, {"name": "SEUIL", "value": "4"}])
    text = "// gain\nconst double g = 2.5;\ny = g * CARRE(x) + SEUIL;"
    prepared(srv, page, "Code", {"Main": ([const("c", "f64", 2.0, 20, 60), code("k", 160, 40, text, inputs=[("x", "x", "f64")], outputs=[("y", "y", "f64")])],
                                          [wire(1, ("c", "out"), ("k", "x"))])})
    expect_no_error(page)
    node = page.locator('.node[data-id="k"]')
    # Sur le diagramme, le texte du nœud est coloré : commentaire, mot-clé, nombre, broches, macros.
    expect(node.locator("tspan.tk-comment")).to_have_text(["// gain"])
    expect(node.locator("tspan.tk-keyword").first).to_have_text("const")
    expect(node.locator("tspan.tk-number")).to_have_text(["2.5"])
    expect(node.locator("tspan.tk-pin")).to_have_text(["y", "x"])
    expect(node.locator("tspan.tk-macro")).to_have_text(["CARRE", "SEUIL"])

    # À l'édition, la même coloration sous le texte, et les fautes sous le nœud, à mesure qu'on écrit.
    node.locator(".nt-code").nth(2).dblclick()
    editor = page.locator("textarea.inline-edit.cpp")
    expect(editor).to_be_focused()
    expect(page.locator("pre.inline-edit.cf-hl .tk-macro")).to_have_text(["CARRE", "SEUIL"])
    page.keyboard.press("Control+End")
    page.keyboard.press("Enter")
    page.keyboard.type("y = CARRE(x, 1")
    faults = page.locator("ul.cf-problems.cf-float .cf-problem")
    expect(faults).to_have_text(["Faute : « ( » sans sa « ) »"])
    page.keyboard.type(");")
    expect(faults).to_have_text(["Faute : CARRE attend 1 argument, et en reçoit 2"])
    expect(page.locator("pre.inline-edit.cf-hl .cf-error")).to_have_count(1)
    page.keyboard.press("Escape")                       # referme l'éditeur sans rien garder
    expect(page.locator("textarea.inline-edit.cpp")).to_have_count(0)
    expect(page.locator("ul.cf-problems.cf-float")).to_have_count(0)
    expect(page.locator("pre.inline-edit")).to_have_count(0)
    expect(node).not_to_contain_text("CARRE(x, 1)")
    expect(node.locator("tspan.tk-macro")).to_have_text(["CARRE", "SEUIL"])

    # Le volet « Code C++ » colore le code généré de la même façon.
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code .tk-keyword").first).to_be_visible()
