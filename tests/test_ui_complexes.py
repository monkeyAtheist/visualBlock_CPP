"""Nombres complexes dans l'éditeur (0.17) : la constante complexe saisie au clavier, l'unité i, leurs fils
violets ; un tableau de complexes, au fil épais ; le type « Complexe (CDB) » d'une variable, sa valeur
saisie et relue.

    python3 -m pytest tests/test_ui_complexes.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, new_project, place, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_variables import rd, show, var


def classes(page, wid):
    return (page.locator(f'.wire[data-id="{wid}"]').get_attribute("class") or "").split()


def test_une_constante_complexe_fois_i(app):
    """« Constante complexe » saisie au clavier (1+2i), « i (unité imaginaire) », « Multiplier » : le
    produit vaut −2+i ; les fils des complexes sont de leur couleur."""
    srv, page = app
    new_project(page, "Complexes")
    place(page, "Constante complexe", 120, 100)
    place(page, "i (unité imaginaire)", 120, 200)
    place(page, "Multiplier", 340, 140)
    place(page, "Afficher", 560, 140)
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("1+2i")
    page.keyboard.press("Enter")
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("1+2i")
    pull(page, ("n1", "out"), ("n3", "x"))
    pull(page, ("n2", "out"), ("n3", "y"))
    pull(page, ("n3", "out"), ("n4", "x"))
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Complexes", "Main")
    assert vi["diagram"]["nodes"][0]["props"]["value"] == [1, 2]
    for wid in ("w1", "w2", "w3"):
        assert "t-c64" in classes(page, wid), wid
    assert output(page) == ["-2+1i"]


def test_un_tableau_de_complexes(app):
    """Une variable « tableau de complexes » : son fil est épais ; « Module » d'un tableau de complexes
    en rend un de flottants ; le panneau des propriétés montre le type et relit la valeur."""
    srv, page = app
    nodes = [rd("r", "v1", 40, 40), node("m", "num.modulus", 240, 40), show("o", 420, 40)]
    wires = [wire(1, ("r", "out"), ("m", "z")), wire(2, ("m", "out"), ("o", "x"))]
    prepared(srv, page, "Tableaux", {"Main": (nodes, wires, [var("v1", "points", "c64[]", "local", [[3, 4], [0, -2]])])})
    expect_no_error(page)
    assert "t-c64" in classes(page, "w1") and "arr" in classes(page, "w1")
    assert "t-f64" in classes(page, "w2") and "arr" in classes(page, "w2")
    assert output(page) == ["[5, 2]"]
    # Le panneau de la variable : son type, et sa valeur telle qu'on la saisit.
    page.locator('.node[data-id="r"]').click()
    panel = page.locator("#inspector")
    expect(panel.get_by_role("combobox", name="Type")).to_have_value("c64")
    expect(panel.get_by_role("combobox", name="Forme")).to_have_value("1")
    expect(panel.get_by_role("textbox", name="Valeur initiale")).to_have_value("3+4i; 0-2i")
