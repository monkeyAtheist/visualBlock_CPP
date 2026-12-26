"""Formes variadiques dans l'éditeur (0.22) : la « Forme » d'une entrée répétable, que la fonction du VI
montre dans ses propriétés ; un modèle variadique dans l'onglet du code ; les nœuds d'arguments de la
palette ; une sélection qui en contient ne devient pas un sous-VI.

    python3 -m pytest tests/test_ui_formes_variadiques.py
"""
import re

from playwright.sync_api import expect

from test_core import node, wire
from test_structures import struct
from test_ui import app, browser, open_vi, place, saved_vi  # noqa: F401
from test_ui_execution import errors_tab
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_variables import const, rd, show, var, wr


def somme():
    """La somme des valeurs reçues, par « Nombre d'arguments » et « Argument suivant » ; une lecture de
    « valeurs » sans fil, qui donne accès à ses propriétés."""
    loop = struct("n2", "for", 160, 40, 300, 160, tunnels=[("t1", "shift", 60)], frames=[([
        node("nx", "argnext", 40, 40), node("ad", "num.add", 180, 40),
    ], [wire(10, ("n2", "t1"), ("ad", "x")), wire(11, ("nx", "out"), ("ad", "y")), wire(12, ("ad", "out"), ("n2", "t1"))])])
    return ([node("nc", "argcount", 20, 40), const("z", "f64", 0, 20, 120), loop, wr("w", "tot", 520, 80), rd("r", "vals", 20, 260)],
            [wire(1, ("nc", "out"), ("n2", "n")), wire(2, ("z", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("w", "in"))],
            [dict(var("vals", "valeurs", "f64[]", "in", []), repeat=True), var("tot", "total", "f64", "out", 0)])


def test_la_forme_d_une_entree_repetable(app):
    srv, page = app
    main = ([const("c1", "f64", 1.5, 40, 40), const("c2", "f64", 3, 40, 100), node("s", "subvi", 240, 40, vi="Somme"), show("o", 480, 40)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("c2", "out"), ("s", "vals2")), wire(3, ("s", "tot"), ("o", "x"))])
    prepared(srv, page, "Formes", {"Main": main, "Somme": somme()})
    open_vi(page, "Somme", "Formes")
    expect_no_error(page)
    panel = page.locator("#inspector")
    # La liste variable du C : la fonction reçoit le nombre, puis les valeurs.
    page.locator('.node[data-id="r"]').click()
    expect(panel.locator('[data-key="var-form"]')).to_have_value("")
    panel.locator('[data-key="var-form"]').select_option("c")
    expect(panel.locator('[data-key="var-form"]')).to_have_attribute("title", re.compile("^La fonction reçoit le nombre de valeurs, puis les valeurs"))   # au survol (0.44)
    expect_no_error(page)
    page.locator("#canvas").click(position={"x": 650, "y": 290})
    expect(panel.locator('[data-key="vi-signature"]')).to_have_text("void vi_Somme(double& total, int32_t nombre_valeurs, ...)")
    save(page)
    saved = saved_vi(srv, "Formes", "Somme")
    assert saved["format"] == 15
    assert [v for v in saved["variables"] if v["id"] == "vals"][0]["form"] == "c"
    # Le modèle variadique : sa définition, dans l'en-tête, est ce que montre l'onglet du code.
    page.locator('.node[data-id="r"]').click()
    panel.locator('[data-key="var-form"]').select_option("template")
    expect_no_error(page)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("template <typename... T>")
    expect(page.locator("#pane-code .code")).to_contain_text("const std::vector<double> valeurs{static_cast<double>(liste_valeurs)...};")
    save(page)
    open_vi(page, "Main", "Formes")
    assert output(page) == ["4.5"]


def test_les_noeuds_d_arguments(app):
    srv, page = app
    main = ([node("s", "subvi", 240, 40, vi="Somme"), show("o", 480, 40)], [wire(3, ("s", "tot"), ("o", "x"))])
    prepared(srv, page, "Noeuds", {"Main": main, "Somme": somme()})
    open_vi(page, "Somme", "Noeuds")
    # Dans la palette, les trois nœuds ; « Écrire l'argument suivant », posé dans un VI sans sortie
    # répétable, le dit.
    page.locator("#palette-search").fill("argument")
    for label in ("Nombre d'arguments", "Argument suivant", "Écrire l'argument suivant"):
        expect(page.locator(".pal-item", has_text=label).first).to_be_visible()
    page.locator("#palette-search").fill("")
    place(page, "Écrire l'argument suivant", 560, 320)
    expect(errors_tab(page).first).to_contain_text("« Écrire l'argument suivant » écrit la sortie répétable du VI : ce VI n'en a pas.")
    page.keyboard.press("Control+z")
    expect_no_error(page)
    # « Argument suivant » ne passe pas dans un sous-VI.
    page.locator('.node[data-id="nx"]').click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_contain_text("ils ne passent pas dans un sous-VI")
