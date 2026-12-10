"""Câbler au clic (0.12) : un clic sur une broche démarre le fil, qui suit la souris ; un clic dans le
vide pose un point d'ancrage par où il passera ; un clic sur une broche le termine. Échap ou le clic
droit l'abandonnent, Retour arrière retire le dernier point. Depuis une entrée, un clic sur un fil s'y
branche ; un Ctrl+clic sur un fil en fait partir un autre.

    python3 -m pytest tests/test_ui_cablage.py
"""
from playwright.sync_api import expect

from test_core import node, wire as link
from test_ui import app, box_of, browser, center, pin, saved_vi  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_fils import corners, junctions, routes
from test_ui_structures import at, expect_no_error, save
from test_variables import const, show


def press(page, xy, **kw):
    """Un clic, sans bouger entre l'appui et le relâchement."""
    page.mouse.move(*xy)
    page.mouse.down(**kw)
    page.mouse.up(**kw)
    page.wait_for_timeout(60)


def to_world(page, xy):
    """Point de la page, en coordonnées de la feuille (celles des tracés)."""
    return page.evaluate(
        """([x, y]) => {
            const m = document.querySelector('#canvas .node').parentNode.getScreenCTM().inverse();
            const p = new DOMPoint(x, y).matrixTransform(m);
            return [p.x, p.y];
        }""", list(xy))


def snapped(page, xy):
    x, y = to_world(page, xy)
    return [round(x / 10) * 10, round(y / 10) * 10]


def rubber(page):
    return page.locator("#canvas .rubber")


def projet(srv, page, nom):
    """Deux constantes, une addition et un affichage, rien de câblé."""
    nodes = [const("n1", "f64", 2, 40, 40), const("n2", "f64", 3, 40, 240), node("n3", "num.add", 360, 120), show("n4", 560, 120)]
    prepared(srv, page, nom, {"Main": (nodes, [link(1, ("n3", "out"), ("n4", "x"))])})


def test_cabler_au_clic(app):
    """Un clic sur la sortie, un clic sur l'entrée : le fil est posé, et se trace seul."""
    srv, page = app
    projet(srv, page, "Clic")
    press(page, center(pin(page, "n1", "out")))
    expect(rubber(page)).to_have_count(1)                     # le fil suit la souris, sans bouton enfoncé
    page.mouse.move(*at(page, 250, 300), steps=4)
    expect(rubber(page)).to_have_count(1)
    press(page, center(pin(page, "n3", "x")))
    expect(rubber(page)).to_have_count(0)
    # Et de l'entrée vers la sortie : le même geste.
    press(page, center(pin(page, "n3", "y")))
    press(page, center(pin(page, "n2", "out")))
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Clic", "Main")
    assert sorted((w["from"], w["to"]) for w in vi["diagram"]["wires"]) == [
        (["n1", "out"], ["n3", "x"]), (["n2", "out"], ["n3", "y"]), (["n3", "out"], ["n4", "x"])]
    assert routes(vi) == {}
    assert output(page) == ["5"]


def test_points_d_ancrage(app):
    """Chaque clic dans le vide pose un point d'ancrage : le fil y passe, et tourne là. Le tracé
    s'enregistre avec le fil, comme un tracé tiré à la main."""
    srv, page = app
    projet(srv, page, "Ancres")
    press(page, center(pin(page, "n1", "out")))
    a1 = at(page, 200, 60)
    a2 = at(page, 200, 400)
    a3 = at(page, 300, 400)
    for a in (a1, a2, a3):
        page.mouse.move(*a, steps=3)
        press(page, a)
    expect(page.locator("#canvas .anchor-mark")).to_have_count(3)
    press(page, center(pin(page, "n3", "y")))
    expect(page.locator("#canvas .anchor-mark")).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Ancres", "Main")
    wid = next(w["id"] for w in vi["diagram"]["wires"] if w["to"] == ["n3", "y"])
    assert wid in routes(vi)
    pts = corners(page, wid)
    for a in (a2, a3):
        assert snapped(page, a) in pts, (snapped(page, a), pts)
    # Le premier point est sur la ligne de la broche : le fil y tourne, vers le bas.
    x1, y1 = snapped(page, a1)
    assert [x1, pts[0][1]] in pts
    press(page, center(pin(page, "n2", "out")))
    press(page, center(pin(page, "n3", "x")))
    assert output(page) == ["5"]


def test_retour_arriere_echap_et_clic_droit(app):
    """Retour arrière retire le dernier point ; Échap abandonne le fil, sans rien changer ; le clic
    droit aussi, sans ouvrir de menu."""
    srv, page = app
    projet(srv, page, "Abandon")
    press(page, center(pin(page, "n1", "out")))
    for xy in (at(page, 200, 60), at(page, 200, 300)):
        page.mouse.move(*xy, steps=2)
        press(page, xy)
    expect(page.locator("#canvas .anchor-mark")).to_have_count(2)
    page.keyboard.press("Backspace")
    expect(page.locator("#canvas .anchor-mark")).to_have_count(1)
    expect(page.locator(".node")).to_have_count(4)                  # Retour arrière n'a rien supprimé d'autre
    page.keyboard.press("Escape")
    expect(rubber(page)).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)

    press(page, center(pin(page, "n2", "out")))
    page.mouse.move(*at(page, 250, 300), steps=2)
    page.mouse.click(*at(page, 250, 300), button="right")
    expect(rubber(page)).to_have_count(0)
    expect(page.locator(".menu, .pose")).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)

    # Un clic sur la palette l'abandonne aussi.
    press(page, center(pin(page, "n2", "out")))
    page.locator("#palette-search").click()
    expect(rubber(page)).to_have_count(0)


def test_brancher_sur_un_fil(app):
    """Depuis une entrée, un clic sur un fil : l'entrée prend la source de ce fil, et le nouveau fil
    se détache de l'autre là où on a cliqué, d'un point de dérivation. Un Ctrl+clic sur un fil en
    fait partir un autre, de ce point."""
    srv, page = app
    nodes = [const("n1", "f64", 2, 40, 40), node("n3", "num.add", 360, 40), show("n4", 560, 40), node("n5", "num.mul", 360, 240), show("n6", 560, 240)]
    prepared(srv, page, "Branche", {"Main": (nodes, [link(1, ("n1", "out"), ("n3", "x")), link(2, ("n3", "out"), ("n4", "x")),
                                                     link(3, ("n5", "out"), ("n6", "x"))])})
    assert junctions(page) == []
    press(page, center(pin(page, "n3", "y")))
    # Un point du fil w1, sur son premier segment horizontal.
    x, y = page.evaluate("""() => {
        const path = document.querySelector('.wire[data-id="w1"] .line');
        const p = path.getPointAtLength(30).matrixTransform(path.getScreenCTM());
        return [p.x, p.y];
    }""")
    page.mouse.move(x, y, steps=3)
    expect(page.locator("#canvas .rubber.ok")).to_have_count(1)
    press(page, (x, y))
    expect(rubber(page)).to_have_count(0)
    expect(page.locator("#canvas .junction")).to_have_count(1)

    # Ctrl+clic sur w1, puis clic sur l'entrée x de la multiplication.
    x, y = page.evaluate("""() => {
        const path = document.querySelector('.wire[data-id="w1"] .line');
        const p = path.getPointAtLength(path.getTotalLength() - 20).matrixTransform(path.getScreenCTM());
        return [p.x, p.y];
    }""")
    page.keyboard.down("Control")
    press(page, (x, y))
    page.keyboard.up("Control")
    expect(rubber(page)).to_have_count(1)
    press(page, center(pin(page, "n5", "x")))
    press(page, center(pin(page, "n5", "y")))
    press(page, center(pin(page, "n1", "out")))
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Branche", "Main")
    feeds = sorted(tuple(w["to"]) for w in vi["diagram"]["wires"] if w["from"] == ["n1", "out"])
    assert feeds == [("n3", "x"), ("n3", "y"), ("n5", "x"), ("n5", "y")]
    assert output(page) == ["4", "4"]


def test_fil_decroche_au_clic(app):
    """Un clic sur une entrée déjà câblée décroche son fil, qui suit la souris : un clic sur une autre
    entrée l'y rebranche ; Échap le remet où il était."""
    srv, page = app
    projet(srv, page, "Decroche")
    press(page, center(pin(page, "n1", "out")))
    press(page, center(pin(page, "n3", "x")))
    press(page, center(pin(page, "n3", "x")))                # décroché
    expect(page.locator('.wire[data-id] .line')).to_have_count(1)    # seul n3 → n4 reste dessiné
    page.keyboard.press("Escape")
    expect(page.locator('.wire[data-id] .line')).to_have_count(2)
    press(page, center(pin(page, "n3", "x")))
    press(page, center(pin(page, "n3", "y")))                # rebranché sur y
    save(page)
    vi = saved_vi(srv, "Decroche", "Main")
    assert sorted((w["from"], w["to"]) for w in vi["diagram"]["wires"]) == [(["n1", "out"], ["n3", "y"]), (["n3", "out"], ["n4", "x"])]


def test_une_source_posee_sur_un_fil(app):
    """Depuis une sortie, un clic sur un fil lui donne cette source, à partir du point visé : l'entrée
    où il arrive la reçoit, et celles des autres fils de la même sortie qui passent par ce point aussi.
    Les nouveaux fils suivent le tracé des anciens à partir de ce point."""
    srv, page = app
    nodes = [const("n1", "f64", 2, 40, 40), show("n2", 600, 200), show("n3", 600, 400), const("n4", "f64", 5, 40, 500),
             const("n5", "f64", 7, 40, 600), show("n6", 600, 600)]
    prepared(srv, page, "Reprise", {"Main": (nodes, [link(1, ("n1", "out"), ("n2", "x")), link(2, ("n1", "out"), ("n3", "x")),
                                                     link(3, ("n5", "out"), ("n6", "x"))])})
    assert output(page) == ["2", "2", "7"]
    # Le tronc commun de w1 et w2, sur leur premier segment.
    x, y = page.evaluate("""() => {
        const path = document.querySelector('.wire[data-id="w1"] .line');
        const p = path.getPointAtLength(60).matrixTransform(path.getScreenCTM());
        return [p.x, p.y];
    }""")
    press(page, center(pin(page, "n4", "out")))
    page.mouse.move(x, y, steps=5)
    expect(page.locator("#canvas .rubber.ok")).to_have_count(3)      # le fil, et la suite des deux fils repris
    press(page, (x, y))
    expect(rubber(page)).to_have_count(0)
    expect_no_error(page)
    assert output(page) == ["5", "5", "7"]
    save(page)
    vi = saved_vi(srv, "Reprise", "Main")
    feeds = sorted((tuple(w["from"]), tuple(w["to"])) for w in vi["diagram"]["wires"])
    assert feeds == [(("n4", "out"), ("n2", "x")), (("n4", "out"), ("n3", "x")), (("n5", "out"), ("n6", "x"))]
    # Les deux fils repris partent ensemble : un point de dérivation là où ils se séparent.
    expect(page.locator("#canvas .junction")).to_have_count(1)

    # Depuis une sortie, son propre fil n'est pas une cible : le clic y pose un point d'ancrage.
    x, y = page.evaluate("""() => {
        const path = document.querySelector('.wire[data-id="w3"] .line');
        const p = path.getPointAtLength(100).matrixTransform(path.getScreenCTM());
        return [p.x, p.y];
    }""")
    press(page, center(pin(page, "n5", "out")))
    press(page, (x, y + 30))
    press(page, (x, y))
    expect(page.locator("#canvas .anchor-mark")).to_have_count(2)
    page.keyboard.press("Escape")
    expect(rubber(page)).to_have_count(0)


def test_cadre_de_selection(app):
    """Le cadre de sélection se dessine pendant qu'on le tire (la 0.12.0 ne le montrait plus), et
    sélectionne ce qu'il entoure."""
    srv, page = app
    projet(srv, page, "Cadre")
    a = box_of(page.locator('.node[data-id="n1"]'))
    b = box_of(page.locator('.node[data-id="n3"]'))
    page.mouse.move(a["x"] - 20, a["y"] - 20)
    page.mouse.down()
    page.mouse.move(b["x"] + b["width"] + 20, b["y"] + b["height"] + 20, steps=6)
    expect(page.locator("#canvas .marquee")).to_have_count(1)
    page.mouse.up()
    expect(page.locator("#canvas .marquee")).to_have_count(0)
    expect(page.locator(".node.selected")).to_have_count(2)
    assert sorted(page.locator(".node.selected").evaluate_all("els => els.map(e => e.dataset.id)")) == ["n1", "n3"]
