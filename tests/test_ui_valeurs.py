"""Valeurs attendues dans l'éditeur (0.14) : la constante créée sur une entrée qui attend certaines
valeurs (les cas d'une condition, de près ou de loin) prend la première et ouvre leur liste ; un
chevron la rouvre ; une autre valeur reste permise.

    python3 -m pytest tests/test_ui_valeurs.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_structures import struct
from test_ui import app, browser, center, pin, saved_vi  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save, spot
from test_variables import const, rd, show, var


def cases(values, prefix, kind):
    """Cadres d'une condition : un cas par liste de valeurs, puis le cas par défaut ; chacun affiche
    son nom, ou « autre »."""
    frames = []
    for k, vals in enumerate([*values, None]):
        a, b = f"{prefix}c{k}", f"{prefix}s{k}"
        text = "autre" if vals is None else str(vals[0])
        attrs = {"default": True} if vals is None else {"values": vals}
        frames.append(([const(a, "string", text, 30, 30), show(b, 160, 30)], [wire(f"{prefix}{k}", (a, "out"), (b, "x"))], attrs))
    return frames


def choix():
    """Sous-VI « Choix » : son entrée « cond » pilote une condition à trois cas et un cas par défaut."""
    return ([rd("n1", "v1", 40, 60), struct("n2", "case", 200, 20, 320, 140, frames=cases([["1erCas"], ["2emeCas"], ["3emeCas"]], "n2", "string"), selector="string")],
            [wire(1, ("n1", "out"), ("n2", "sel"))], [var("v1", "cond", "string", "in", "1erCas")])


def rows(page):
    return page.locator(".value-picker .menu-item .var-name").all_inner_texts()


def active(page):
    return page.locator(".value-picker .menu-item.active .var-name").inner_text()


def test_creer_une_constante_sur_l_appel(app):
    """« Créer une constante » sur l'entrée d'un sous-VI qui pilote une condition : la constante prend le
    premier cas, sa liste s'ouvre aussitôt, et un clic en choisit un autre."""
    srv, page = app
    prepared(srv, page, "Valeurs", {"Choix": choix(), "Main": ([node("n1", "subvi", 400, 200, vi="Choix")], [])})
    page.mouse.click(*center(pin(page, "n1", "v1")), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()
    expect(page.locator(".value-picker")).to_have_count(1)
    assert rows(page) == ['"1erCas"', '"2emeCas"', '"3emeCas"']
    expect(page.locator(".value-picker .menu-item.current .var-name")).to_have_text('"1erCas"')
    expect(page.locator(".value-picker .picker-input")).to_have_value("1erCas")
    expect(page.locator('.node[data-id="n2"] .value-pick')).to_have_count(1)

    page.locator(".value-picker .menu-item", has_text="2emeCas").click()
    expect(page.locator(".value-picker")).to_have_count(0)
    expect(page.locator('.node[data-id="n2"] .nt-value')).to_have_text('"2emeCas"')
    # Assez loin de l'appel : la constante, même élargie, ne recouvre pas l'entrée.
    right = page.locator('.node[data-id="n2"] > .body').bounding_box()
    entry = page.locator('.node[data-id="n1"] > .body').bounding_box()
    assert right["x"] + right["width"] < entry["x"]
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Valeurs", "Main")
    assert [(n["type"], n.get("props")) for n in vi["diagram"]["nodes"]] == [("subvi", {"vi": "Choix"}), ("const.string", {"value": "2emeCas"})]
    assert output(page) == ["2emeCas"]


def test_une_autre_valeur(app):
    """Le double-clic rouvre la liste. Une saisie qui n'y est pas se propose en dernière ligne, active :
    Entrée la prend, et la condition l'envoie au cas par défaut. Une saisie qui en filtre une la laisse
    choisir aux flèches ; Échap ne change rien."""
    srv, page = app
    main = ([const("n2", "string", "1erCas", 200, 200), node("n1", "subvi", 400, 200, vi="Choix")], [wire(1, ("n2", "out"), ("n1", "v1"))])
    prepared(srv, page, "Valeurs", {"Choix": choix(), "Main": main})
    expect(page.locator('.node[data-id="n2"] .value-pick')).to_have_count(1)

    page.locator('.node[data-id="n2"] .nt-value').dblclick()
    expect(page.locator(".value-picker")).to_have_count(1)
    expect(page.locator(".inline-edit")).to_have_count(0)
    page.locator(".value-picker .picker-input").fill("hors liste")
    assert rows(page) == ["Utiliser « hors liste »"]
    assert active(page) == "Utiliser « hors liste »"
    page.keyboard.press("Enter")
    expect(page.locator('.node[data-id="n2"] .nt-value')).to_have_text('"hors liste"')
    assert output(page) == ["autre"]

    # Le chevron rouvre la liste ; la valeur actuelle n'y est pas, aucune ligne n'est active : Entrée la garde.
    page.locator('.node[data-id="n2"] .value-pick').click()
    expect(page.locator(".value-picker")).to_have_count(1)
    expect(page.locator(".value-picker .menu-item.current")).to_have_count(0)
    expect(page.locator(".value-picker .menu-item.active")).to_have_count(0)
    page.keyboard.press("Enter")
    expect(page.locator(".value-picker")).to_have_count(0)
    expect(page.locator('.node[data-id="n2"] .nt-value')).to_have_text('"hors liste"')

    page.locator('.node[data-id="n2"] .value-pick').click()
    expect(page.locator(".value-picker")).to_have_count(1)
    page.locator(".value-picker .picker-input").fill("2em")
    assert rows(page) == ['"2emeCas"', "Utiliser « 2em »"]
    assert active(page) == "Utiliser « 2em »"
    page.keyboard.press("ArrowUp")
    assert active(page) == '"2emeCas"'
    page.keyboard.press("Escape")
    expect(page.locator(".value-picker")).to_have_count(0)
    expect(page.locator('.node[data-id="n2"] .nt-value')).to_have_text('"hors liste"')

    page.locator('.node[data-id="n2"] .value-pick').click()
    expect(page.locator(".value-picker")).to_have_count(1)
    page.locator(".value-picker .picker-input").fill("3em")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    expect(page.locator('.node[data-id="n2"] .nt-value')).to_have_text('"3emeCas"')
    assert output(page) == ["3emeCas"]


def test_condition_tunnel_et_entier(app):
    """Une constante câblée sur le sélecteur d'une condition du même VI a son chevron. Sur le tunnel
    d'entrée d'une boucle, la constante créée prend le premier cas de la condition entière qu'il
    alimente ; les flèches en choisissent un autre. Sur une entrée qui n'attend rien, la constante
    reste ordinaire."""
    srv, page = app
    loop = struct("n3", "while", 60, 200, 460, 200, tunnels=[("t1", "in", 40)], frames=[(
        [struct("n4", "case", 80, 20, 300, 120, frames=cases([[10], [20, 30]], "n4", "int"), selector="int"), const("n5", "bool", True, 400, 160)],
        [wire(2, ("n3", "t1"), ("n4", "sel")), wire(3, ("n5", "out"), ("n3", "stop"))],
    )])
    main = ([
        const("n1", "string", "b", 40, 40), struct("n2", "case", 200, 20, 300, 120, frames=cases([["a"], ["b"]], "n2", "string"), selector="string"),
        loop, show("n6", 640, 460),
    ], [wire(1, ("n1", "out"), ("n2", "sel"))])
    prepared(srv, page, "Valeurs", {"Main": main})
    expect(page.locator('.node[data-id="n1"] .value-pick')).to_have_count(1)
    page.locator('.node[data-id="n1"] .value-pick').click()
    expect(page.locator(".value-picker")).to_have_count(1)
    assert rows(page) == ['"a"', '"b"']
    page.keyboard.press("Escape")

    page.mouse.click(*spot(page, "n3", "t1"), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()
    expect(page.locator(".value-picker")).to_have_count(1)
    assert rows(page) == ["10", "20", "30"]
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    created = page.locator('.node.selected')
    expect(created.locator(".nt-value")).to_have_text("30")
    expect(created.locator(".value-pick")).to_have_count(1)

    page.mouse.click(*spot(page, "n6", "x"), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()
    page.wait_for_timeout(200)
    expect(page.locator(".value-picker")).to_have_count(0)
    expect(page.locator(".node.selected .value-pick")).to_have_count(0)
    expect_no_error(page)
    assert sorted(output(page)) == ["0", "20", "b"]
