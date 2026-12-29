"""La matrice, une classe, dans l'éditeur (0.19) : son fil, une variable de type matrice, et les nœuds de
propriétés et de méthodes, posés depuis la famille Algèbre, réglés dans leurs propriétés et étirés comme
un bloc à plusieurs entrées.

    python3 -m pytest tests/test_ui_matrices.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_ui import app, browser, new_project, place, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save
from test_ui_variables import add_global, expect_globals, gfield, open_globals
from test_variables import show


def classes_of(page, selector):
    return (page.locator(selector).get_attribute("class") or "").split()


def test_un_noeud_de_proprietes_pose_regle_et_etire(app):
    """« Propriétés d'une matrice » se pose depuis la palette avec deux propriétés ; l'une se change dans
    ses propriétés, une troisième s'ajoute par le compteur ; le programme les lit."""
    srv, page = app
    new_project(page, "Proprietes")
    place(page, "Constante matrice", 120, 120)
    place(page, "Propriétés d'une matrice", 360, 100)
    member = page.locator('.node[data-id="n2"]')
    expect(member.locator(".pin.out")).to_have_count(2)
    expect(member.locator(".nt-pin.end")).to_have_text(["Lignes", "Colonnes"])
    assert "k-member" in classes_of(page, '.node[data-id="n2"]')
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("4 7\n2 6")
    page.keyboard.press("Control+Enter")
    pull(page, ("n1", "out"), ("n2", "o"))
    # La deuxième propriété devient le déterminant ; une troisième s'ajoute : la première qui manque.
    member.click()
    panel = page.locator("#inspector")
    expect(panel.locator(".insp-title")).to_have_text("Nœud de propriétés")
    panel.locator('[data-key="prop-1"]').select_option("det")
    expect(member.locator(".nt-pin.end")).to_have_text(["Lignes", "Déterminant"])
    panel.locator('[data-key="inputs-more"]').click()
    expect(member.locator(".nt-pin.end")).to_have_text(["Lignes", "Déterminant", "Colonnes"])
    expect(panel.locator('[data-key="inputs"]')).to_have_text("3")
    for k, (out, y) in enumerate([("rows", 60), ("det", 120), ("cols", 180)]):
        place(page, "Afficher", 620, y)
        pull(page, ("n2", out), (f"n{3 + k}", "x"))
    expect_no_error(page)
    save(page)
    saved = [n for n in saved_vi(srv, "Proprietes", "Main")["diagram"]["nodes"] if n["id"] == "n2"][0]
    assert saved["type"] == "prop" and saved["props"] == {"class": "mat", "items": ["rows", "det", "cols"]}
    # Le fil d'une matrice : sa couleur, et le trait d'un tableau à deux dimensions.
    wire_classes = classes_of(page, '.wire[data-id="w1"]')
    assert "t-mat" in wire_classes and "arr2" in wire_classes
    assert output(page) == ["2", "10", "2"]
    # Une croix à côté de chaque propriété : celle du milieu s'en va, avec son fil ; les deux autres gardent le leur.
    member.click()
    panel.locator('[data-key="item-remove-1"]').click()
    expect(member.locator(".nt-pin.end")).to_have_text(["Lignes", "Colonnes"])
    expect(page.locator(".toast.info")).to_have_text("Un fil n'a pas pu suivre : il a été retiré.")
    save(page)
    saved = saved_vi(srv, "Proprietes", "Main")["diagram"]
    assert [n["props"]["items"] for n in saved["nodes"] if n["id"] == "n2"] == [["rows", "cols"]]
    assert sorted(w["from"][1] for w in saved["wires"] if w["from"][0] == "n2") == ["cols", "rows"]


def test_un_noeud_de_methode_qui_change_de_methode(app):
    """Le nœud de méthode d'une matrice : choisir « Résoudre » lui donne l'entrée b ; le fil de la sortie
    reste, celui d'une entrée qui disparaît tombe."""
    srv, page = app
    nodes = [node("A", "alg.matrix", 40, 40, value=[[2, 1], [1, 3]]), node("b", "const.f64_array", 40, 140, value=[3, 5]),
             node("m", "method", 240, 60, **{"class": "mat", "method": "transpose"}), show("o", 460, 60)]
    wires = [wire(1, ("A", "out"), ("m", "o")), wire(2, ("m", "out"), ("o", "x"))]
    prepared(srv, page, "Methode", {"Main": (nodes, wires)})
    member = page.locator('.node[data-id="m"]')
    expect(member.locator(".nt-title")).to_have_text("Transposer")
    expect(member.locator(".pin.in")).to_have_count(1)
    member.click()
    panel = page.locator("#inspector")
    panel.locator('[data-key="member-method"]').select_option("solve")
    expect(member.locator(".nt-title")).to_have_text("Résoudre")
    expect(member.locator(".pin.in")).to_have_count(2)
    pull(page, ("b", "out"), ("m", "b"))
    expect_no_error(page)
    save(page)
    saved = [n for n in saved_vi(srv, "Methode", "Main")["diagram"]["nodes"] if n["id"] == "m"][0]
    assert saved["props"] == {"class": "mat", "method": "solve"}
    assert output(page) == ["[0.8, 1.4]"]


def test_une_variable_de_type_matrice(app):
    """Une variable peut être une matrice : le type « Matrice (DBL) », sans forme à choisir ; sa valeur
    initiale se saisit une rangée par ligne, toutes de même longueur."""
    srv, page = app
    new_project(page, "Variables")
    place(page, "Variable", 160, 120, name="m")
    page.locator('.node[data-id="n1"]').click()
    panel = page.locator("#inspector")
    panel.get_by_role("combobox", name="Type").select_option("mat")
    expect(panel.get_by_role("combobox", name="Forme")).to_have_count(0)
    box = panel.locator('[data-key="var-default"]')
    box.fill("1 2\n3 4")
    box.blur()
    page.wait_for_timeout(300)
    save(page)
    v = saved_vi(srv, "Variables", "Main")["variables"][0]
    assert v["type"] == "mat" and v["default"] == [[1, 2], [3, 4]]


def test_une_globale_de_type_matrice(app):
    """Sur la page des variables globales, une globale devient une matrice : la forme disparaît, la valeur
    se saisit une rangée par ligne ; des rangées de longueurs différentes ne sont pas retenues."""
    srv, page = app
    new_project(page, "GlobMat")
    open_globals(page, "GlobMat")
    g = add_global(page, "gain", "f64", "1 2", shape="1")
    gfield(page, "type", g).select_option("mat")
    expect(gfield(page, "shape", g)).to_have_count(0)
    expect_globals(srv, "GlobMat", "mat", lambda gs: gs[0]["type"])
    box = gfield(page, "default", g)
    box.fill("2 0\n0 2")
    box.blur()
    expect_globals(srv, "GlobMat", [[2, 0], [0, 2]], lambda gs: gs[0]["default"])
    box = gfield(page, "default", g)
    box.fill("1 2\n3")
    box.blur()
    page.wait_for_timeout(400)
    expect_globals(srv, "GlobMat", [[2, 0], [0, 2]], lambda gs: gs[0]["default"])
