"""« Afficher » étiré (0.23) : autant d'entrées que l'on veut, chacune de son type (« own » : elle ne
partage pas le type des autres) ; leurs valeurs s'écrivent sur la même ligne, séparées d'une espace.
« Afficher sans retour à la ligne » de même. Un seul exemplaire : le code d'avant, inchangé.

    python3 -m pytest tests/test_afficher_plusieurs.py
"""
import re

from playwright.sync_api import expect

from test_arrays import strict
from test_core import cli, make_project, node, program_output, run_project, wire
from test_structures import generated
from test_ui import app, browser, run, saved_vi  # noqa: F401
from test_ui_blocs import block, grip_drag
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save
from test_variables import const, rd, show, var


def test_des_valeurs_de_types_differents(tmp_path):
    nodes = [const("a", "string", "Tension :", 20, 20), const("b", "f64", 3.25, 20, 60), const("c", "string", "V", 20, 100),
             const("k", "i32", 7, 20, 140), const("t", "bool", True, 20, 180), rd("r", "tab", 20, 220),
             node("p", "console.print", 220, 20, repeat=3), node("q", "console.print", 220, 140, repeat=4),
             node("w", "console.write", 220, 260, repeat=2), show("s", 220, 320)]
    wires = [wire(1, ("a", "out"), ("p", "x")), wire(2, ("b", "out"), ("p", "x2")), wire(3, ("c", "out"), ("p", "x3")),
             wire(4, ("k", "out"), ("q", "x")), wire(5, ("t", "out"), ("q", "x2")), wire(6, ("r", "out"), ("q", "x3")),
             wire(7, ("b", "out"), ("q", "x4")),
             wire(8, ("a", "out"), ("w", "x")), wire(9, ("k", "out"), ("w", "x2")), wire(10, ("c", "out"), ("s", "x"))]
    variables = [var("tab", "mesures", "i32[]", "local", [1, 2])]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, variables)})
    assert code == 0, out
    # « Afficher sans retour à la ligne » laisse la ligne ouverte : « V » vient à sa suite.
    assert program_output(out) == ["Tension : 3.25 V", "7 true [1, 2] 3.25", "Tension : 7V"]
    cpp = generated(d)
    assert 'flrt::print(std::string("Tension :"), 3.25, std::string("V"));' in cpp
    assert 'flrt::write_text(flrt::to_string(std::string("Tension :"), 7));' in cpp
    strict(d)


def test_un_seul_exemplaire_garde_son_code(tmp_path):
    nodes = [const("b", "f64", 1.5, 20, 20), show("s", 200, 20), node("w", "console.write", 200, 80)]
    wires = [wire(1, ("b", "out"), ("s", "x")), wire(2, ("b", "out"), ("w", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0 and program_output(out) == ["1.5", "1.5"], out
    cpp = generated(d)
    assert "flrt::print(1.5);" in cpp and "flrt::write_text(flrt::to_string(1.5));" in cpp


def test_une_entree_non_cablee(tmp_path):
    nodes = [const("b", "f64", 1.5, 20, 20), node("p", "console.print", 200, 20, repeat=2)]
    d = make_project(str(tmp_path / "p"), {"Main": (nodes, [wire(1, ("b", "out"), ("p", "x"))])})
    code, out = cli("check", d)
    assert code != 0 and "L'entrée « valeur 2 » de « Afficher » n'est pas câblée." in out


def test_own_refuse_ailleurs_que_sur_une_entree_generique(tmp_path):
    """Le catalogue d'un projet : « own » sur une entrée de type fixe fait ignorer le bloc, avec un avertissement."""
    blocs = {"format": 1, "library": "essai", "blocks": [{
        "id": "essai.show", "name": "Montrer", "category": "Essai",
        "inputs": [{"id": "x", "name": "x", "type": "f64", "own": True}], "code": ["flrt::print($x);"]}]}
    d = make_project(str(tmp_path / "p"), {"Main": ([], [])}, blocs={"essai.blocks.json": blocs})
    code, out = cli("check", d)
    assert "bloc « essai.show » ignoré — « own » ne vaut que pour une entrée générique" in out


def test_etirer_afficher_dans_l_editeur(app):
    srv, page = app
    nodes = [const("a", "string", "n =", 40, 40), const("k", "i32", 12, 40, 100), show("s", 220, 40)]
    prepared(srv, page, "Etirer", {"Main": (nodes, [wire(1, ("a", "out"), ("s", "x"))])})
    expect(block(page, "s").locator(".count-grip")).to_have_count(1)
    grip_drag(page, "s", 24)
    expect(page.locator('.node[data-id="s"] .pin[data-pin="x2"]')).to_have_count(1)
    save(page)
    assert saved_vi(srv, "Etirer", "Main")["diagram"]["nodes"][2]["props"]["repeat"] == 2
    # La seconde entrée reçoit un entier : la première garde sa chaîne.
    from test_ui import wire as drag_wire
    drag_wire(page, ("k", "out"), ("s", "x2"))
    expect_no_error(page)
    expect(page.locator('.node[data-id="s"] .pin[data-pin="x"]')).to_have_class(re.compile(r"\bt-string\b"))
    expect(page.locator('.node[data-id="s"] .pin[data-pin="x2"]')).to_have_class(re.compile(r"\bt-i32\b"))
    assert program_lines(run(page)) == ["n = 12"]
