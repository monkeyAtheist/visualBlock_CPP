"""Portes logiques (0.23) : « Non-et », « Non-ou » et « Non-ou exclusif » complètent les blocs booléens.
Les deux premiers ont, comme « Et » et « Ou », autant d'entrées que l'on veut ; tous s'appliquent aussi
à des tableaux de booléens, élément par élément. Le réglage « gates » du workspace les dessine, avec Et,
Ou, Ou exclusif et Non, en portes logiques, ce qu'il fait par défaut depuis la 0.28 ; il ne change que leur
dessin.

    python3 -m pytest tests/test_portes_logiques.py
"""
import itertools
import json
import os
import re

from playwright.sync_api import expect

from test_arrays import strict
from test_comparaisons import Program
from test_core import node, wire
from test_structures import generated
from test_ui import app, browser, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui import run
from test_ui_extraction import prepared
from test_ui_structures import save
from test_variables import const, show


def test_tables_de_verite(tmp_path):
    """Toutes les combinaisons de deux entrées, puis de trois pour Non-et et Non-ou."""
    p = Program()
    for x, y in itertools.product((True, False), repeat=2):
        p.line("bool.nand", [("x", "bool", x), ("y", "bool", y)], not (x and y))
        p.line("bool.nor", [("x", "bool", x), ("y", "bool", y)], not (x or y))
        p.line("bool.xnor", [("x", "bool", x), ("y", "bool", y)], x == y)
    for x, y, z in itertools.product((True, False), repeat=3):
        p.line("bool.nand", [("x", "bool", x), ("y", "bool", y), ("y2", "bool", z)], not (x and y and z), repeat=2)
        p.line("bool.nor", [("x", "bool", x), ("y", "bool", y), ("y2", "bool", z)], not (x or y or z), repeat=2)
    d = p.run(tmp_path)
    cpp = generated(d)
    assert "const bool nand_b0 = !(x0_x && x0_y);" in cpp
    assert "const bool xnor_b2 = x2_x == x2_y;" in cpp
    assert "const bool nor_b13 = !(x13_x || x13_y || x13_y2);" in cpp
    strict(d)


def test_sur_des_tableaux(tmp_path):
    """Élément par élément, de la taille du plus court ; une valeur simple vaut pour chaque élément."""
    t, f = True, False
    p = Program()
    p.line("bool.nand", [("x", "bool[]", [t, t, f, f]), ("y", "bool[]", [t, f, t, f])], [f, t, t, t])
    p.line("bool.nor", [("x", "bool[]", [t, f, f]), ("y", "bool", f), ("y2", "bool[]", [f, f, t])], [f, t, f], repeat=2)
    p.line("bool.xnor", [("x", "bool[][]", [[t, f], [f]]), ("y", "bool", f)], [[f, t], [t]])
    d = p.run(tmp_path)
    assert "flrt::map_n([](bool e0, bool e1) -> bool { return !(e0 && e1); }, x0_x, x0_y)" in generated(d)
    strict(d)


def settings(srv):
    with open(os.path.join(srv.workspace, "filaire.workspace.json"), encoding="utf-8") as f:
        return json.load(f)


def test_dessiner_en_portes_logiques(app):
    srv, page = app
    nodes = [const("a", "bool", True, 40, 40), const("b", "bool", False, 40, 80), node("g", "bool.nand", 160, 40),
             node("n", "bool.not", 160, 160), node("o", "bool.nor", 160, 260, repeat=3), show("s", 320, 40),
             node("e", "cmp.eq", 320, 160)]
    wires = [wire(1, ("a", "out"), ("g", "x")), wire(2, ("b", "out"), ("g", "y")), wire(3, ("g", "out"), ("s", "x")),
             wire(4, ("a", "out"), ("n", "x")), wire(5, ("a", "out"), ("e", "x")), wire(6, ("b", "out"), ("e", "y"))]
    wires += [wire(7 + k, ("b", "out"), ("o", pin)) for k, pin in enumerate(("x", "y", "y2", "y3"))]
    prepared(srv, page, "Portes", {"Main": (nodes, wires)})
    assert program_lines(run(page)) == ["true"]
    # Par défaut (0.28), les blocs booléens se dessinent en portes logiques ; « Égal ? » garde son symbole.
    expect(page.locator(".node.k-gate")).to_have_count(3)
    expect(page.locator('.node[data-id="e"]')).to_have_class(re.compile(r"\bk-operator\b"))   # pas une porte
    expect(page.locator('.node[data-id="g"] > path.body')).to_have_attribute("data-gate", "nand")
    expect(page.locator('.node[data-id="g"] > circle.bubble')).to_have_count(1)
    expect(page.locator('.node[data-id="n"] > circle.bubble')).to_have_count(1)
    expect(page.locator('.node[data-id="o"] > .gate-stub')).to_have_count(4)        # le dos creusé d'un « ou »
    assert "gates" not in settings(srv)   # rien d'enregistré : c'est le défaut

    # Depuis le menu d'un bloc booléen : tous reprennent leur symbole, et le réglage reste au workspace.
    page.locator('.node[data-id="g"]').click(button="right")
    page.locator(".menu-item", has_text="Dessiner les blocs booléens avec leur symbole").click()
    expect(page.locator(".node.k-gate")).to_have_count(0)
    expect(page.locator(".node.k-operator")).to_have_count(4)   # les trois blocs booléens et « Égal ? »
    expect(page.locator('.node[data-id="g"] text.nt-symbol')).to_have_text("NON-ET")
    assert settings(srv)["gates"] is False
    assert program_lines(run(page)) == ["true"]
    # Le dessin seul a changé : le VI enregistré est le même.
    before = saved_vi(srv, "Portes", "Main")
    save(page)
    assert saved_vi(srv, "Portes", "Main")["diagram"] == before["diagram"]

    # Rechargé, l'éditeur garde les symboles ; le menu du workspace revient aux portes.
    page.reload()
    page.wait_for_selector(".tab.active")
    expect(page.locator(".node.k-gate")).to_have_count(0)
    page.locator("#btn-workspace-menu").click()
    page.locator(".menu-item", has_text="Dessiner les blocs booléens en portes logiques").click()
    expect(page.locator(".node.k-gate")).to_have_count(3)
    assert settings(srv)["gates"] is True
