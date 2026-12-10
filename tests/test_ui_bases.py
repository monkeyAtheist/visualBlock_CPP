"""Entiers en hexadécimal et en binaire, dans l'éditeur (0.11) : une constante entière, une variable
entière, une globale entière s'affichent dans la base choisie, et un entier se saisit dans l'une ou
l'autre. Les familles Bits et Fichiers, dans le menu de pose.

    python3 -m pytest tests/test_ui_bases.py
"""
from playwright.sync_api import expect

from test_ui import app, browser, choose, new_project, pin, place, run, saved_vi  # noqa: F401
from test_ui_structures import save
from test_ui_variables import add_global, expect_globals, gfield, open_globals


def node_text(page, nid):
    return page.locator(f'.node[data-id="{nid}"] .nt-value')


def test_constante_entiere_dans_sa_base(app):
    srv, page = app
    new_project(page, "Bases")
    place(page, "Constante entière", 200, 150)                       # n1, sélectionnée
    value = page.locator('#inspector [data-key="value"]')
    value.fill("0x1F")                                               # saisie en hexadécimal, affichage décimal
    value.press("Enter")
    expect(node_text(page, "n1")).to_have_text("31")
    page.locator('#inspector [data-key="int-base"]').select_option("hex")
    expect(node_text(page, "n1")).to_have_text("0x1F")
    expect(value).to_have_value("0x1F")
    # Sur le diagramme, la saisie en place part du texte affiché.
    page.locator('.node[data-id="n1"]').dblclick()
    expect(page.locator(".inline-edit")).to_have_value("0x1F")
    page.locator(".inline-edit").fill("0b1111_0000")
    page.keyboard.press("Enter")
    expect(node_text(page, "n1")).to_have_text("0xF0")
    page.locator('.node[data-id="n1"]').click()
    page.locator('#inspector [data-key="int-base"]').select_option("bin")
    expect(node_text(page, "n1")).to_have_text("0b1111_0000")
    page.locator('#inspector [data-key="value"]').fill("-1")
    page.locator('#inspector [data-key="value"]').press("Enter")
    expect(node_text(page, "n1")).to_contain_text("0b1111_1111_1111")      # le motif de 32 bits, tronqué à l'affichage
    page.locator('#inspector [data-key="value"]').fill("0x1_0000_0000")    # trop grand : refusé, la valeur reste
    page.locator('#inspector [data-key="value"]').press("Enter")
    expect(page.locator('#inspector [data-key="value"]')).to_have_value("0b1111_1111_1111_1111_1111_1111_1111_1111")
    save(page)
    props = saved_vi(srv, "Bases", "Main")["diagram"]["nodes"][0]["props"]
    assert props == {"value": -1, "base": "bin"}
    page.locator('#inspector [data-key="int-base"]').select_option("")
    expect(node_text(page, "n1")).to_have_text("-1")
    save(page)
    assert saved_vi(srv, "Bases", "Main")["diagram"]["nodes"][0]["props"] == {"value": -1}


def test_sortie_entiere_affichee_en_hexadecimal(app):
    srv, page = app
    new_project(page, "Masque")
    place(page, "Sortie du VI", 200, 150, "masque")                  # n1
    page.locator('#inspector [data-key="dataType"]').select_option("i32")
    base = page.locator('#inspector [data-key="var-base"]')
    base.select_option("hex")
    page.locator('#inspector [data-key="var-default"]').fill("65535")
    page.locator('#inspector [data-key="var-default"]').press("Enter")
    expect(page.locator('#inspector [data-key="var-default"]')).to_have_value("0xFFFF")
    # Le programme y écrit une constante, saisie en binaire.
    pin(page, "n1", "in").click(button="right")
    choose(page, "Créer une constante")                               # n2
    page.locator('.node[data-id="n2"]').click()
    page.locator('#inspector [data-key="value"]').fill("0b1010_0101")
    page.locator('#inspector [data-key="value"]').press("Enter")
    expect(node_text(page, "n2")).to_have_text("165")
    page.locator('.node[data-id="n1"]').click()
    save(page)
    vi = saved_vi(srv, "Masque", "Main")
    assert vi["format"] == 11
    assert vi["variables"][0] == {"id": "v1", "name": "masque", "type": "i32", "scope": "out", "default": 65535, "base": "hex"}
    assert "masque = 0xA5" in run(page)
    # Un flottant n'a pas de base : le choix disparaît, et la base avec lui.
    page.locator('#inspector [data-key="dataType"]').select_option("f64")
    expect(page.locator('#inspector [data-key="var-base"]')).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Masque", "Main")
    assert "base" not in vi["variables"][0] and vi["format"] == 4


def test_globale_entiere_en_binaire(app):
    srv, page = app
    new_project(page, "Registres")
    open_globals(page, "Registres")
    g = add_global(page, "registre", "i32", "10")
    expect(gfield(page, "base", g)).to_have_value("")
    gfield(page, "base", g).select_option("bin")
    expect(gfield(page, "default", g)).to_have_value("0b1010")
    expect_globals(srv, "Registres", [{"id": g, "name": "registre", "type": "i32", "default": 10, "base": "bin"}])
    gfield(page, "default", g).fill("0xFF")
    gfield(page, "default", g).press("Enter")
    expect(gfield(page, "default", g)).to_have_value("0b1111_1111")
    gfield(page, "type", g).select_option("string")
    expect(gfield(page, "base", g)).to_have_count(0)
    expect_globals(srv, "Registres", [{"id": g, "name": "registre", "type": "string", "default": "255"}])
