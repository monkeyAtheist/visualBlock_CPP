"""Sortie répétable d'un VI dans l'éditeur (0.21) : la case « Sortie répétable » d'une sortie du VI ; l'appel
qui montre alors une sortie par élément, deux d'abord, et s'étire par son compteur ou par son menu ; avec
une entrée répétable, une sortie en face de chaque entrée ; la fiche d'un fil qui part de l'une d'elles.

    python3 -m pytest tests/test_ui_vi_sorties_repetables.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, box_of, browser, open_vi, pin, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save, wire_at
from test_ui_time_errors import right_click
from test_ui import center
from test_variables import const, rd, show, var, wr


def stats(repeat=False):
    """Le minimum, le maximum et la moyenne d'un tableau, réunis dans la sortie « résultats »."""
    res = var("res", "résultats", "f64[]", "out", [])
    if repeat:
        res["repeat"] = True
    return ([rd("a", "vals", 20, 20), node("mm", "arr.minmax", 160, 20), node("me", "arr.mean", 160, 140),
             node("bd", "arr.build", 320, 20, repeat=3), wr("b", "res", 460, 20)],
            [wire(1, ("a", "out"), ("mm", "a")), wire(2, ("a", "out"), ("me", "a")), wire(3, ("mm", "min"), ("bd", "e")),
             wire(4, ("mm", "max"), ("bd", "e2")), wire(5, ("me", "out"), ("bd", "e3")), wire(6, ("bd", "out"), ("b", "in"))],
            [var("vals", "valeurs", "f64[]", "in", [1, 2, 6]), res])


def test_une_sortie_qui_devient_repetable(app):
    srv, page = app
    main = ([node("t", "subvi", 240, 60, vi="Stats"), show("o1", 460, 60), show("o3", 460, 180)],
            [wire(1, ("t", "res"), ("o1", "x"))])
    prepared(srv, page, "SortiesRep", {"Main": main, "Stats": stats()})
    # Dans le VI appelé : la case fait de la sortie une sortie répétable.
    open_vi(page, "Stats", "SortiesRep")
    page.locator('.node[data-id="b"]').click()
    panel = page.locator("#inspector")
    expect(panel.get_by_text("Sortie répétable")).to_be_visible()
    panel.locator('[data-key="var-repeat"]').check()
    expect_no_error(page)
    save(page)
    saved = saved_vi(srv, "SortiesRep", "Stats")
    assert saved["format"] == 14
    variable = [v for v in saved["variables"] if v["id"] == "res"][0]
    assert variable["repeat"] is True and variable["type"] == "f64[]"
    # Dans l'appelant : deux sorties d'abord, une troisième par le compteur ; le fil de la première reste.
    open_vi(page, "Main", "SortiesRep")
    call = page.locator('.node[data-id="t"]')
    expect(call.locator(".pin.out")).to_have_count(2)
    call.click()
    expect(panel.get_by_text("Nombre de sorties « résultats »")).to_be_visible()
    expect(panel.locator('[data-key="inputs"]')).to_have_text("2")
    panel.locator('[data-key="inputs-more"]').click()
    expect(call.locator(".pin.out")).to_have_count(3)
    pull(page, ("t", "res3"), ("o3", "x"))
    expect_no_error(page)
    save(page)
    assert [n for n in saved_vi(srv, "SortiesRep", "Main")["diagram"]["nodes"] if n["id"] == "t"][0]["props"]["repeat"] == 3
    assert output(page) == ["1", "3"]
    # Le menu de l'appel en retire une : le fil qui en partait tombe, et le dit.
    right_click(page, center(call.locator(".nt-title").first))
    page.locator(".menu-item", has_text="Retirer la dernière sortie « résultats »").click()
    expect(call.locator(".pin.out")).to_have_count(2)
    expect(page.locator(".toast")).to_contain_text("Un fil n'a pas pu suivre : il a été retiré.")


def test_une_sortie_en_face_de_chaque_entree(app):
    srv, page = app
    carres = ([rd("a", "vals", 20, 20), node("m", "num.mul", 160, 20), wr("b", "car", 300, 20)],
              [wire(1, ("a", "out"), ("m", "x")), wire(2, ("a", "out"), ("m", "y")), wire(3, ("m", "out"), ("b", "in"))],
              [dict(var("vals", "valeurs", "f64[]", "in", []), repeat=True), dict(var("car", "carrés", "f64[]", "out", []), repeat=True),
               var("tot", "total", "f64", "out", 0)])
    main = ([const("c1", "f64", 1.5, 40, 40), const("c2", "f64", 3, 40, 100),
             node("s", "subvi", 240, 40, vi="Carres"), show("o", 480, 100)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("c2", "out"), ("s", "vals2")), wire(3, ("s", "car2"), ("o", "x"))])
    prepared(srv, page, "Paires", {"Main": main, "Carres": carres})
    expect_no_error(page)
    call = page.locator('.node[data-id="s"]')
    expect(call.locator(".pin.in")).to_have_count(2)
    expect(call.locator(".pin.out")).to_have_count(3)
    # Chaque sortie « carrés » en face de son entrée « valeurs » ; « total » sous elles.
    for k in ("", "2"):
        assert abs(center(pin(page, "s", "vals" + k))[1] - center(pin(page, "s", "car" + k))[1]) < 1
    assert center(pin(page, "s", "tot"))[1] > center(pin(page, "s", "car2"))[1]
    # Le menu de l'appel ajoute une entrée, et sa sortie avec elle.
    right_click(page, center(call.locator(".nt-title").first))
    page.locator(".menu-item", has_text="Ajouter une entrée « valeurs »").click()
    expect(call.locator(".pin.in")).to_have_count(3)
    expect(call.locator(".pin.out")).to_have_count(4)
    assert abs(center(pin(page, "s", "vals3"))[1] - center(pin(page, "s", "car3"))[1]) < 1
    expect_no_error(page)
    # La fiche du fil qui part de la deuxième sortie : son nom, et l'élément du tableau dans le C++.
    page.mouse.click(*wire_at(page, "w3"))
    panel = page.locator("#inspector")
    expect(panel.locator('[data-key="wire-from"]')).to_contain_text("carrés 2")
    expect(panel.locator('[data-key="wire-cpp"]')).to_have_text("Carres_s_carres_2")
    save(page)
    assert output(page) == ["9"]
