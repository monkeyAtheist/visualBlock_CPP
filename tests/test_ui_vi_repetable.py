"""Entrée répétable d'un VI dans l'éditeur (0.18) : la case « Entrée répétable » d'une entrée du VI en fait
un tableau ; l'appel du VI montre alors une entrée par valeur, deux d'abord, et s'étire comme Additionner,
par le compteur de ses propriétés ; le programme reçoit les valeurs câblées. Rouvert, le VI garde sa case.

    python3 -m pytest tests/test_ui_vi_repetable.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, open_vi, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_variables import const, rd, show, var, wr


def test_une_entree_qui_devient_repetable(app):
    srv, page = app
    somme = ([rd("a", "vals", 20, 20), node("s", "arr.sum", 160, 20), wr("b", "tot", 300, 20)],
             [wire(1, ("a", "out"), ("s", "a")), wire(2, ("s", "out"), ("b", "in"))],
             [var("vals", "valeurs", "f64", "in", 0), var("tot", "total", "f64", "out", 0)])
    main = ([const("c1", "f64", 1.5, 40, 40), const("c2", "f64", 2, 40, 100), const("c3", "f64", 4, 40, 160),
             node("s", "subvi", 240, 60, vi="Somme"), show("o", 460, 60)],
            [wire(1, ("c1", "out"), ("s", "vals")), wire(2, ("s", "tot"), ("o", "x"))])
    prepared(srv, page, "Repetable", {"Main": main, "Somme": somme})
    # Dans le VI appelé : la case fait de l'entrée un tableau répétable.
    open_vi(page, "Somme", "Repetable")
    page.locator('.node[data-id="a"]').click()
    panel = page.locator("#inspector")
    panel.locator('[data-key="var-repeat"]').check()
    expect(panel.get_by_role("combobox", name="Forme")).to_have_value("1")
    expect_no_error(page)
    save(page)
    variable = [v for v in saved_vi(srv, "Repetable", "Somme")["variables"] if v["id"] == "vals"][0]
    assert variable["repeat"] is True and variable["type"] == "f64[]"
    # Dans l'appelant : deux entrées d'abord, une troisième par le compteur.
    open_vi(page, "Main", "Repetable")
    call = page.locator('.node[data-id="s"]')
    expect(call.locator(".pin.in")).to_have_count(2)
    call.click()
    expect(panel.locator('[data-key="inputs"]')).to_have_text("2")
    panel.locator('[data-key="inputs-more"]').click()
    expect(call.locator(".pin.in")).to_have_count(3)
    pull(page, ("c2", "out"), ("s", "vals2"))
    pull(page, ("c3", "out"), ("s", "vals3"))
    expect_no_error(page)
    save(page)
    assert [n for n in saved_vi(srv, "Repetable", "Main")["diagram"]["nodes"] if n["id"] == "s"][0]["props"]["repeat"] == 3
    assert output(page) == ["7.5"]
    # Rouvert, le VI appelé garde sa case, et l'enregistrer ne la retire pas (corrigé en 0.22).
    page.reload()
    page.wait_for_selector(".tab.active")
    open_vi(page, "Somme", "Repetable")
    page.locator('.node[data-id="a"]').click()
    expect(panel.locator('[data-key="var-repeat"]')).to_be_checked()
    page.locator('.node[data-id="b"]').click()
    panel.locator('[data-key="var-name"]').fill("somme")
    panel.locator('[data-key="var-name"]').press("Enter")
    save(page)
    variable = [v for v in saved_vi(srv, "Repetable", "Somme")["variables"] if v["id"] == "vals"][0]
    assert variable["repeat"] is True
