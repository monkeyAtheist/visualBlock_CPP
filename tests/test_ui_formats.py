"""Nœuds de format dans l'éditeur (0.24) : posés depuis la palette avec un format de départ ; le format se
modifie d'un double-clic sur sa bande ou dans les propriétés, et les broches suivent ses conversions ;
les fils des broches qui disparaissent tombent ; un format faux est dit.

    python3 -m pytest tests/test_ui_formats.py
"""
import re

from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, run, saved_vi  # noqa: F401
from test_ui import wire as drag_wire
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save
from test_variables import const, show


def place_exact(page, label, x, y):
    """Comme place(), mais le bloc dont le nom est exactement label (« Formater », pas « Formater un nombre »)."""
    page.locator("#palette-search").fill(label)
    page.locator(".pal-item").filter(has=page.locator(".pal-name", has_text=re.compile(f"^{re.escape(label)}$"))).first.click()
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + x, box["y"] + y)
    page.locator("#palette-search").fill("")
    page.wait_for_timeout(60)


def pins(page, nid, side):
    return page.locator(f'.node[data-id="{nid}"] > .pin.{side}')


def test_formater_dans_l_editeur(app):
    srv, page = app
    nodes = [const("a", "f64", 3.256, 40, 40), const("t", "string", "V", 40, 120), show("s", 560, 40)]
    prepared(srv, page, "Formats", {"Main": (nodes, [])})
    place_exact(page, "Formater", 260, 40)                               # n1
    expect(page.locator('.node[data-id="n1"] .nt-format')).to_have_text("Valeur : %d")
    expect(pins(page, "n1", "in")).to_have_count(1)

    # Double-clic sur la bande : le format se modifie sur place ; ses deux conversions font deux entrées.
    page.locator('.node[data-id="n1"] .format-strip').dblclick()
    edit = page.locator(".inline-edit.format-edit")
    expect(edit).to_have_value("Valeur : %d")
    edit.fill("Tension : %.2f %s")
    edit.press("Enter")
    expect(pins(page, "n1", "in")).to_have_count(2)
    expect(page.locator('.node[data-id="n1"] > .pin.in[data-pin="v1"]')).to_have_class(re.compile(r"\bt-f64\b"))
    expect(page.locator('.node[data-id="n1"] > .pin.in[data-pin="v2"]')).to_have_class(re.compile(r"\bt-string\b"))
    drag_wire(page, ("a", "out"), ("n1", "v1"))
    drag_wire(page, ("t", "out"), ("n1", "v2"))
    drag_wire(page, ("n1", "out"), ("s", "x"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["Tension : 3.26 V"]

    # Dans les propriétés : la liste des conversions ; un format sans la seconde fait tomber son fil.
    page.locator('.node[data-id="n1"] .nt-title').click()
    panel = page.locator("#inspector")
    expect(panel.locator('[data-key="format-help"] dt').first).to_have_text("%d")
    field = panel.locator('[data-key="format"]')
    field.fill("%.1f")
    field.press("Enter")
    expect(page.locator(".toast")).to_contain_text("Un fil n'a pas pu suivre")
    expect(pins(page, "n1", "in")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Formats", "Main")
    assert vi["format"] == 16
    assert [n for n in vi["diagram"]["nodes"] if n["id"] == "n1"][0]["props"] == {"format": "%.1f"}
    assert sorted((w["from"][0], w["to"][0], w["to"][1]) for w in vi["diagram"]["wires"]) == [("a", "n1", "v1"), ("n1", "s", "x")]

    # Un format faux : la faute est dite ; la conversion lue avant elle garde sa broche et son fil.
    field = panel.locator('[data-key="format"]')
    field.fill("%.1f puis %q")
    field.press("Enter")
    expect(panel.get_by_text("Ce format n'est pas valable : « %q » n'est pas une conversion connue")).to_be_visible()
    expect(pins(page, "n1", "in")).to_have_count(1)
    expect(page.locator('.node[data-id="n1"].error')).to_have_count(1)


def test_lire_et_afficher_selon_un_format(app):
    srv, page = app
    nodes = [const("t", "string", "U=3.3;I=12", 40, 40), node("k", "scan", 240, 40, format="U=%f;I=%d"),
             node("p", "printf", 520, 40, format="%.2f V, %d mA\\n")]
    wires = [wire(1, ("t", "out"), ("k", "s")), wire(2, ("k", "v1"), ("p", "v1")), wire(3, ("k", "v2"), ("p", "v2"))]
    prepared(srv, page, "Lire", {"Main": (nodes, wires)})
    expect_no_error(page)
    expect(pins(page, "k", "out")).to_have_count(4)                       # %f, %d, lus, reste
    assert page.locator('.node[data-id="k"] > .pin.out').evaluate_all("(els) => els.map((e) => e.dataset.pin)") == ["v1", "v2", "n", "rest"]
    assert program_lines(run(page)) == ["3.30 V, 12 mA"]
    # « Afficher selon un format » se trouve dans la famille Console de la palette, « Lire » dans Chaîne.
    page.locator("#palette-search").fill("selon un format")
    names = page.locator(".pal-item .pal-name").all_inner_texts()
    assert "Afficher selon un format" in names and "Lire selon un format" in names
