"""La famille « Analyse » dans l'éditeur (0.26) : sa tuile du menu de pose, ses quatre groupes, les mots qui
mènent à ses blocs, et un bloc posé, câblé et exécuté.

    python3 -m pytest tests/test_ui_analyse.py
"""
import re

from playwright.sync_api import expect

from test_ui import app, browser, new_project, place, run, wire  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_pose import names, open_pose, plate, tile
from test_ui_structures import expect_no_error
from test_core import node
from test_variables import const, show

BLOCKS = [
    "Écarts successifs", "Somme cumulée", "Dérivée", "Dérivée selon des abscisses", "Intégrale", "Intégrale selon des abscisses",
    "Intégrale de Simpson", "Intégrale cumulée",
    "Gradient d'un champ", "Divergence d'un champ", "Rotationnel d'un champ", "Laplacien d'un champ",
    "Écart type et variance", "Médiane", "Centile", "Valeur efficace", "Histogramme", "Covariance et corrélation",
    "Interpoler", "Interpoler par une spline", "Ajustement linéaire", "Ajustement polynomial", "Évaluer un polynôme", "Ajustement exponentiel",
]


def test_la_famille_analyse_dans_le_menu_de_pose(app):
    srv, page = app
    new_project(page, "Mesures")
    open_pose(page)
    tile(page, "Analyse").click()
    expect(plate(page)).to_be_visible()
    assert plate(page).locator(".pose-head").all_inner_texts() == ["Dérivées et intégrales", "Champs sur une grille", "Statistiques", "Interpolation et ajustement"]
    assert names(plate(page)) == BLOCKS
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)
    # Les mots d'un banc de mesure mènent aux blocs.
    for word, block in (("rms", "Valeur efficace"), ("régression", "Ajustement linéaire"), ("trapèzes", "Intégrale"), ("quartile", "Centile"),
                        ("étalonnage", "Interpoler"), ("vitesse", "Dérivée"), ("condensateur", "Ajustement exponentiel")):
        pose = open_pose(page)
        page.keyboard.type(word)
        expect(pose.locator(".pose-item .pose-name").first).to_have_text(block)
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")


def test_interpoler_un_tableau_de_mesures(app):
    """« Interpoler » posé depuis le menu, sa courbe et ses x câblés : un tableau de x donne un tableau de y,
    et la fiche du fil de sortie le dit."""
    srv, page = app
    nodes = [node("xs", "const.f64_array", 40, 40, value=[0, 10, 20]), node("ys", "const.f64_array", 40, 100, value=[0, 1, 4]),
             node("xq", "const.f64_array", 40, 160, value=[5, 15, 25]), const("x1", "f64", 2.5, 40, 220),
             show("s1", 520, 60), show("s2", 520, 180)]
    prepared(srv, page, "Etalon", {"Main": (nodes, [])})
    for y, x, out in ((60, "xq", "s1"), (180, "x1", "s2")):
        place(page, "Interpoler", 300, y)
        nid = page.eval_on_selector_all(".node", "els => els.map(e => e.dataset.id)")[-1]
        wire(page, ("xs", "out"), (nid, "xs"))
        wire(page, ("ys", "out"), (nid, "ys"))
        wire(page, (x, "out"), (nid, "x"))
        wire(page, (nid, "out"), (out, "x"))
    expect_no_error(page)
    # La sortie du premier est un tableau (fil épais), celle du second un nombre : les fils w4 et w8.
    expect(page.locator('.wire[data-id="w4"]')).to_have_class(re.compile(r"\bt-f64 arr\b"))
    expect(page.locator('.wire[data-id="w8"]')).not_to_have_class(re.compile(r"\barr\b"))
    assert program_lines(run(page)) == ["[0.5, 2.5, 4]", "0.25"]
