"""Comparaisons de tableaux dans l'éditeur (0.16) : « Égal élément par élément ? », pris dans la palette,
rend un tableau de booléens, que son fil épais mène à « Tous vrais ? » ; « Inférieur ? » compare deux
tableaux en entier, et son fil reste simple.

    python3 -m pytest tests/test_ui_comparaisons.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, new_project, place, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_variables import show


def classes(page, wid):
    return (page.locator(f'.wire[data-id="{wid}"]').get_attribute("class") or "").split()


def test_egal_element_par_element_depuis_la_palette(app):
    """Deux constantes tableaux saisies, comparées élément par élément : le résultat, un tableau de
    booléens à la taille du plus court, passe par des fils épais ; « Tous vrais ? » le résume."""
    srv, page = app
    new_project(page, "Comparaisons")
    place(page, "Constante tableau", 120, 100)
    place(page, "Constante tableau", 120, 220)
    place(page, "Égal élément par élément ?", 360, 160)
    place(page, "Tous vrais ?", 560, 280)
    place(page, "Afficher", 620, 160)
    place(page, "Afficher", 780, 280)
    for nid, text, shown in (("n1", "1; 2; 3", "[1; 2; 3]"), ("n2", "1; 5; 3; 9", "[1; 5; 3; 9]")):
        page.locator(f'.node[data-id="{nid}"]').dblclick()
        page.locator(".inline-edit").fill(text)
        page.keyboard.press("Control+Enter")
        expect(page.locator(f'.node[data-id="{nid}"] .nt-value')).to_have_text(shown)
    pull(page, ("n1", "out"), ("n3", "x"))
    pull(page, ("n2", "out"), ("n3", "y"))
    pull(page, ("n3", "out"), ("n5", "x"))
    pull(page, ("n3", "out"), ("n4", "a"))
    pull(page, ("n4", "out"), ("n6", "x"))
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Comparaisons", "Main")
    assert [n["type"] for n in vi["diagram"]["nodes"]][:4] == ["const.f64_array", "const.f64_array", "cmp.eq_each", "bool.all"]
    for wid in ("w3", "w4"):
        assert "arr" in classes(page, wid), wid
    assert "arr" not in classes(page, "w5")
    assert output(page) == ["[true, false, true]", "false"]


def test_deux_tableaux_sur_inferieur(app):
    """« Inférieur ? » et « Égal ? » sur deux tableaux : un booléen chacun, sur un fil simple."""
    srv, page = app
    nodes = [node("a", "const.f64_array", 40, 40, value=[1, 2, 3]), node("b", "const.f64_array", 40, 140, value=[1, 2.5]),
             node("g", "cmp.lt", 240, 60), node("e", "cmp.eq", 240, 160), show("o1", 420, 60), show("o2", 420, 160)]
    wires = [wire(1, ("a", "out"), ("g", "x")), wire(2, ("b", "out"), ("g", "y")), wire(3, ("g", "out"), ("o1", "x")),
             wire(4, ("a", "out"), ("e", "x")), wire(5, ("b", "out"), ("e", "y")), wire(6, ("e", "out"), ("o2", "x"))]
    prepared(srv, page, "Ordre", {"Main": (nodes, wires)})
    expect_no_error(page)
    assert "arr" in classes(page, "w1")
    assert "arr" not in classes(page, "w3") and "arr" not in classes(page, "w6")
    assert output(page) == ["true", "false"]
