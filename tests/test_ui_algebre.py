"""Vecteurs, matrices et tableaux entiers dans l'éditeur (0.15) : la famille Algèbre de la palette, la
constante matrice saisie rangée par rangée, et un bloc numérique qui reçoit un tableau : sa sortie en est
un, et le fil s'épaissit.

    python3 -m pytest tests/test_ui_algebre.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, new_project, pin, place, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_variables import const, show


def test_une_matrice_saisie_et_son_determinant(app):
    """La constante matrice se pose depuis la palette, se saisit une rangée par ligne, et se câble sur
    « Déterminant » et « Matrice inverse » : les fils d'une matrice sont doubles."""
    srv, page = app
    new_project(page, "Matrices")
    place(page, "Constante matrice", 120, 120)
    place(page, "Déterminant", 360, 100)
    place(page, "Matrice inverse", 360, 220)
    place(page, "Afficher", 600, 100)
    place(page, "Afficher", 600, 220)
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("4 7\n2; 6")
    page.keyboard.press("Control+Enter")
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("[[4; 7] [2; 6]]")
    pull(page, ("n1", "out"), ("n2", "a"))
    pull(page, ("n1", "out"), ("n3", "a"))
    pull(page, ("n2", "out"), ("n4", "x"))
    pull(page, ("n3", "out"), ("n5", "x"))
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Matrices", "Main")
    assert vi["diagram"]["nodes"][0]["props"]["value"] == [[4, 7], [2, 6]]
    # Une matrice passe par un fil double, un nombre par un fil simple.
    assert "arr2" in (page.locator('.wire[data-id="w1"]').get_attribute("class") or "").split()
    assert output(page) == ["10", "[[0.6, -0.7], [-0.2, 0.4]]"]


def test_un_tableau_dans_un_bloc_numerique(app):
    """Un tableau câblé sur « Multiplier » avec un nombre : la sortie est un tableau, son fil épais, et
    « Sinus » derrière lui aussi."""
    srv, page = app
    nodes = [node("c1", "const.f64_array", 40, 40, value=[0, 1.5707963267948966, 3]), const("k", "f64", 2, 40, 120),
             node("m", "num.mul", 240, 60), node("s", "num.sin", 420, 60), show("o", 600, 60)]
    wires = [wire(1, ("c1", "out"), ("m", "x")), wire(2, ("k", "out"), ("m", "y")), wire(3, ("m", "out"), ("s", "x")),
             wire(4, ("s", "out"), ("o", "x"))]
    prepared(srv, page, "Tableaux", {"Main": (nodes, wires)})
    expect_no_error(page)
    for wid in ("w3", "w4"):
        assert "arr" in (page.locator(f'.wire[data-id="{wid}"]').get_attribute("class") or "").split(), wid
    assert "arr" not in (page.locator('.wire[data-id="w2"]').get_attribute("class") or "").split()
    assert output(page) == ["[0, 1.22464679914735e-16, -0.279415498198926]"]
