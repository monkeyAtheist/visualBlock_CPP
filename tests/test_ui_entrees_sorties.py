"""Entrées et sorties d'un VI dans l'éditeur (0.12) : la portée « Entrée et sortie », l'appel qui a
les deux broches sur la même ligne, la remarque quand un VI écrit dans son entrée.

    python3 -m pytest tests/test_ui_entrees_sorties.py
"""
import re

from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, name_variable, new_project, place, saved_vi  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_ui_variables import inspector, select, var_node
from test_variables import const, rd, show, var, wr


def ajout():
    """Ajoute x à la fin de Xtab, qu'il reçoit et rend ; fait de même avec Q et q."""
    return ([
        rd("n1", "v1", 40, 40), rd("n2", "v2", 40, 80), node("n3", "arr.append", 200, 40), wr("n4", "v1", 360, 40),
        rd("n5", "v3", 40, 160), rd("n6", "v4", 40, 200), node("n7", "arr.append", 200, 160), wr("n8", "v3", 360, 160),
    ], [
        wire(1, ("n1", "out"), ("n3", "a")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n3", "out"), ("n4", "in")),
        wire(4, ("n5", "out"), ("n7", "a")), wire(5, ("n6", "out"), ("n7", "x")), wire(6, ("n7", "out"), ("n8", "in")),
    ], [var("v1", "Xtab", "f64[]", "inout"), var("v2", "x", "f64", "in", 1), var("v3", "Q", "f64[]", "inout"), var("v4", "q", "f64", "in")])


def pin_y(page, nid, pid, side):
    transform = page.locator(f'.pin.{side}[data-node="{nid}"][data-pin="{pid}"]').get_attribute("transform")
    return float(re.match(r"translate\(([-\d.]+) ([-\d.]+)\)", transform).group(2))


def test_appels_a_la_suite(app):
    """Chaque entrée et sortie a ses deux broches sur la même ligne : deux appels à la suite se relient
    par des fils droits, et le tableau revient à la variable du VI principal."""
    srv, page = app
    main = ([
        rd("n1", "v1", 40, 40), rd("n2", "v2", 40, 120),
        node("n3", "subvi", 160, 40, vi="Ajout"), node("n4", "subvi", 400, 40, vi="Ajout"),
        wr("n5", "v1", 640, 40), show("n6", 640, 120), const("n7", "f64", 2, 100, 200),
    ], [
        wire(1, ("n1", "out"), ("n3", "v1")), wire(2, ("n2", "out"), ("n3", "v3")), wire(3, ("n7", "out"), ("n3", "v4")),
        wire(4, ("n3", "v1"), ("n4", "v1")), wire(5, ("n3", "v3"), ("n4", "v3")),
        wire(6, ("n4", "v1"), ("n5", "in")), wire(7, ("n4", "v3"), ("n6", "x")),
    ], [var("v1", "X", "f64[]", "inout", [5]), var("v2", "Q", "f64[]", "local", [9])])
    prepared(srv, page, "Charges", {"Ajout": ajout(), "Main": main})
    expect_no_error(page)

    for pid in ("v1", "v3"):
        assert pin_y(page, "n3", pid, "in") == pin_y(page, "n3", pid, "out")
    assert page.locator('.pin.out[data-node="n3"][data-pin="v2"]').count() == 0
    # Les fils d'un appel à l'autre sont droits : un seul segment horizontal.
    for wid in ("w4", "w5"):
        expect(page.locator(f'.wire[data-id="{wid}"] .seg')).to_have_count(1)
    # Le signe de la portée : une flèche qui traverse une barre.
    expect(var_node(page, "n1")).to_have_class(re.compile(r"\bs-inout\b"))
    assert output(page) == ["[9, 2, 0]", "X = [5, 1, 1]"]

    # Les propriétés du sous-VI disent la fonction générée.
    page.locator('.tree-row.vi[data-vi="Ajout"]').first.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Ajout")
    expect(page.locator("#inspector .insp-code")).to_have_text("void vi_Ajout(std::vector<double>& Xtab, double x, std::vector<double>& Q, double q)")


def test_poser_une_entree_et_sortie(app):
    """La palette propose la portée ; la variable a toujours un type déclaré, et le VI passe au format 12."""
    srv, page = app
    new_project(page, "Poser")
    place(page, "Entrée et sortie du VI", 200, 150, "mesures")
    expect(var_node(page, "n1")).to_have_class(re.compile(r"\bs-inout\b"))
    select(page, "n1")
    expect(inspector(page, "var-scope")).to_have_value("inout")
    expect(inspector(page, "var-scope")).to_have_attribute("title", re.compile("^Fournie par le VI appelant, et rendue à la fin"))   # au survol (0.44)
    # Pas de type « Automatique » : comme une entrée, elle reçoit une valeur avant qu'on y écrive.
    assert "auto" not in page.locator('#inspector [data-key="dataType"] option').evaluate_all("(os) => os.map((o) => o.value)")
    save(page)
    vi = saved_vi(srv, "Poser", "Main")
    assert vi["format"] == 12
    assert vi["variables"] == [{"id": "v1", "name": "mesures", "type": "f64", "scope": "inout", "default": 0}]


def test_ecrire_dans_une_entree(app):
    """Un VI qui écrit dans son entrée : le panneau dit que l'appelant ne le verra pas, et propose
    d'en faire une entrée et sortie. Un clic, et l'appel gagne la broche de sortie."""
    srv, page = app
    sub = ([rd("n1", "v1", 40, 40), node("n2", "num.inc", 160, 40), wr("n3", "v1", 280, 40)],
           [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "in"))],
           [var("v1", "n", "i32", "in", 4)])
    main = ([node("n1", "subvi", 60, 60, vi="Plus un")], [])
    prepared(srv, page, "Ecrire", {"Plus un": sub, "Main": main})
    assert page.locator('.pin.out[data-node="n1"]').count() == 0

    page.locator('.tree-row.vi[data-vi="Plus un"]').first.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Plus un")
    page.wait_for_timeout(250)
    select(page, "n1")
    expect(page.locator("#inspector .insp-note")).to_have_count(0)        # une lecture : rien à dire
    select(page, "n3")
    note = page.locator("#inspector .insp-note")
    expect(note).to_contain_text("l'appelant ne le voit pas")
    inspector(page, "make-inout").click()
    expect(var_node(page, "n3")).to_have_class(re.compile(r"\bs-inout\b"))
    expect(page.locator("#inspector .insp-note")).to_have_count(0)
    save(page)
    assert saved_vi(srv, "Ecrire", "Plus un")["variables"][0]["scope"] == "inout"

    page.locator('.tab[title="Ecrire / Main"]').click()
    expect(page.locator('.pin.out[data-node="n1"][data-pin="v1"]')).to_have_count(1)
    assert pin_y(page, "n1", "v1", "in") == pin_y(page, "n1", "v1", "out")


def test_la_base_d_affichage_reste(app):
    """Un entier affiché en hexadécimal le reste quand on rouvre le VI, qu'on le modifie et
    qu'on l'enregistre (la 0.11 l'oubliait à l'ouverture)."""
    srv, page = app
    main = ([rd("n1", "v1", 40, 40), show("n2", 200, 40)], [wire(1, ("n1", "out"), ("n2", "x"))],
            [dict(var("v1", "masque", "i32", "local", 255), base="hex")])
    prepared(srv, page, "Base", {"Main": main})
    select(page, "n1")
    expect(inspector(page, "var-base")).to_have_value("hex")
    page.locator('.node[data-id="n2"] > text').first.click()
    page.keyboard.press("ArrowDown")
    save(page)
    assert saved_vi(srv, "Base", "Main")["variables"][0]["base"] == "hex"
