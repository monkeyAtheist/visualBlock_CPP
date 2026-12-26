"""Dans l'éditeur (0.20) : la fiche d'un fil sélectionné, un tunnel remplacé par un registre à décalage, et
un registre qui travaille sur une variable plutôt que sur une copie, par son menu ou par ses propriétés.

    python3 -m pytest tests/test_ui_registres.py
"""
from playwright.sync_api import expect

from test_core import node, wire
from test_structures import struct
from test_ui import app, browser, saved_vi  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_structures import expect_no_error, save, selected, spot, wire_at
from test_variables import const, rd, show, var, wr


def traversee():
    """« total » entre dans une boucle For par un tunnel et ressort par un autre, augmenté de i + 1 : le
    tunnel de sortie ne garde que la dernière valeur."""
    loop = struct("n2", "for", 220, 40, 300, 180, tunnels=[("t1", "in", 60), ("t2", "out", 60)], frames=[(
        [node("a", "num.inc", 40, 110), node("b", "num.add", 150, 50)],
        [wire(10, ("n2", "i"), ("a", "x")), wire(11, ("n2", "t1"), ("b", "x")), wire(12, ("a", "out"), ("b", "y")),
         wire(13, ("b", "out"), ("n2", "t2"))])])
    nodes = [const("k", "i32", 5, 40, 40), rd("r", "v1", 40, 100), loop, wr("w", "v2", 620, 100)]
    wires = [wire(1, ("k", "out"), ("n2", "n")), wire(2, ("r", "out"), ("n2", "t1")), wire(3, ("n2", "t2"), ("w", "in"))]
    return nodes, wires, [var("v1", "total", "i32", "local", 0), var("v2", "somme", "i32", "out", 0)]


def menu_of(page, node, pin, side="outer"):
    """Ouvre le menu d'une borne de structure ; rend le texte de ses entrées."""
    page.mouse.click(*spot(page, node, pin, side), button="right")
    items = page.locator(".menu .menu-item")
    expect(items.first).to_be_visible()
    return items.all_inner_texts()


def loop_of(srv, project):
    return [n for n in saved_vi(srv, project, "Main")["diagram"]["nodes"] if n["id"] == "n2"][0]


def test_un_tunnel_devient_un_registre(app):
    """Le tunnel d'entrée de « total » et le tunnel de sortie qui en dépend deviennent un registre : la
    valeur de chaque tour revient au suivant. Annulé, puis refait sur la variable elle-même : la lecture
    qui l'alimentait s'en va, et la boucle écrit « total »."""
    srv, page = app
    prepared(srv, page, "Registres", {"Main": traversee()})
    assert output(page) == ["somme = 5"]
    items = menu_of(page, "n2", "t1")
    assert "Remplacer par un registre à décalage" in items and "Remplacer par un registre sur « total »" in items
    page.locator(".menu-item", has_text="Remplacer par un registre à décalage").click()
    expect(page.locator(".toast").last).to_contain_text("forment un registre à décalage")
    expect(page.locator('.node[data-id="n2"] .term.shift')).to_have_count(2)
    expect_no_error(page)
    save(page)
    loop = loop_of(srv, "Registres")
    assert loop["tunnels"] == [{"id": "t1", "kind": "shift", "y": 60}]
    assert {"id": "w13", "from": ["b", "out"], "to": ["n2", "t1"]} in loop["frames"][0]["wires"]
    assert output(page) == ["somme = 15"]

    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n2"] .term.tunnel')).to_have_count(2)
    menu_of(page, "n2", "t1")
    page.locator(".menu-item", has_text="Remplacer par un registre sur « total »").click()
    expect(page.locator(".toast").last).to_contain_text("Le registre travaille sur « total »")
    expect(page.locator('.node[data-id="n2"] .term.shift.bound .shift-var')).to_have_text("total")
    expect(page.locator('.node[data-id="r"]')).to_have_count(0)            # la lecture ne servait qu'à cela
    expect(page.locator('.pin[data-node="n2"][data-pin="t1"][data-side="outer"].in')).to_have_count(0)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Registres", "Main")
    assert vi["format"] == 13
    assert loop_of(srv, "Registres")["tunnels"] == [{"id": "t1", "kind": "shift", "y": 60, "var": "v1"}]
    assert [v["name"] for v in vi["variables"]] == ["total", "somme"]      # gardée : le registre s'en sert
    assert output(page) == ["somme = 15"]


def test_le_registre_change_de_mode_dans_ses_proprietes(app):
    """Les propriétés de la boucle disent sur quoi travaille chaque registre. Sur une copie : une lecture de
    la variable vient lui donner sa valeur initiale. De nouveau sur la variable : la lecture repart."""
    srv, page = app
    nodes, wires, variables = traversee()
    loop = nodes[2]
    loop["tunnels"] = [{"id": "t1", "kind": "shift", "y": 60, "var": "v1"}]
    loop["frames"][0]["wires"][-1]["to"] = ["n2", "t1"]
    prepared(srv, page, "Modes", {"Main": ([n for n in nodes if n["id"] != "r"],
                                           [wire(1, ("k", "out"), ("n2", "n")), wire(3, ("n2", "t1"), ("w", "in"))], variables)})
    page.locator('.node[data-id="n2"] > .legend').click()
    panel = page.locator("#inspector")
    field = panel.locator('[data-key="register-t1"]')
    expect(field).to_have_value("v1")
    field.select_option("")
    expect(page.locator(".toast").last).to_contain_text("Le registre travaille sur une copie")
    expect(page.locator('.node.k-var')).to_have_count(2)                    # la lecture, et l'écriture de « somme »
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Modes", "Main")
    assert loop_of(srv, "Modes")["tunnels"] == [{"id": "t1", "kind": "shift", "y": 60}]
    read = [n for n in vi["diagram"]["nodes"] if n["type"] == "var" and n["props"]["access"] == "read"]
    assert len(read) == 1 and read[0]["props"]["var"] == "v1" and read[0]["x"] < 220
    assert {"from": [read[0]["id"], "out"], "to": ["n2", "t1"]} in [{k: w[k] for k in ("from", "to")} for w in vi["diagram"]["wires"]]
    assert output(page) == ["somme = 15"]
    panel.locator('[data-key="register-t1"]').select_option("v1")
    expect(page.locator('.node.k-var')).to_have_count(1)
    save(page)
    assert loop_of(srv, "Modes")["tunnels"] == [{"id": "t1", "kind": "shift", "y": 60, "var": "v1"}]


def test_la_fiche_d_un_fil(app):
    """Un fil sélectionné dit ce qu'il porte, d'où il part, où il arrive, la conversion qu'il subit, les
    autres destinations de sa source, et ce qu'il devient dans le C++."""
    srv, page = app
    nodes, wires, variables = traversee()
    nodes[2]["frames"][0]["nodes"].append(node("c", "num.mul", 150, 130))
    nodes[2]["frames"][0]["nodes"].append(const("h", "f64", 0.5, 40, 150))
    nodes[2]["frames"][0]["wires"] += [wire(14, ("n2", "i"), ("c", "x")), wire(15, ("h", "out"), ("c", "y"))]
    prepared(srv, page, "Fiche", {"Main": (nodes, wires, variables)})
    expect_no_error(page)
    panel = page.locator("#inspector")

    page.mouse.click(*wire_at(page, "w11"))       # du tunnel d'entrée à l'addition
    assert selected(page) == ([], ["w11"])
    expect(panel.locator(".insp-title")).to_have_text("Fil")
    expect(panel.locator(".insp-kind")).to_contain_text("Entier (I32)")
    expect(panel.locator('[data-key="wire-data"]')).to_have_text("la variable « total »")
    expect(panel.locator('[data-key="wire-from"]')).to_have_text("tunnel d'entrée de la boucle For")
    expect(panel.locator('[data-key="wire-to"]')).to_have_text("Additionner, entrée « x »")
    expect(panel.locator('[data-key="wire-cpp"]')).to_have_text("total")

    page.mouse.click(*wire_at(page, "w14", 0.7))  # i, vers une multiplication par un flottant : converti
    assert selected(page) == ([], ["w14"])
    expect(panel.locator('[data-key="wire-from"]')).to_contain_text("de la boucle For")
    expect(panel.locator('[data-key="wire-coerced"]')).to_have_text("en flottant (DBL), à l'arrivée")
    expect(panel.locator('[data-key="wire-others"]')).to_have_text("Incrémenter, entrée « x »")
    expect(panel.locator('[data-key="wire-cpp"]')).to_have_text("i_n2")

    page.mouse.click(*wire_at(page, "w12"))       # une valeur écrite en place, ou dans sa variable
    assert selected(page) == ([], ["w12"])
    expect(panel.locator('[data-key="wire-data"]')).to_have_text("« x + 1 » (Incrémenter)")
    expect(panel.locator('[data-key="wire-cpp"]')).not_to_be_empty()
    expect(panel.locator('[data-key="wire-route"]')).to_have_count(0)   # le tracé automatique : rien à en dire (0.44)


def sur_total():
    """La boucle de traversee(), son registre travaillant sur « total »."""
    nodes, wires, variables = traversee()
    loop = nodes[2]
    loop["tunnels"] = [{"id": "t1", "kind": "shift", "y": 60, "var": "v1"}]
    loop["frames"][0]["wires"][-1]["to"] = ["n2", "t1"]
    return ([n for n in nodes if n["id"] != "r"], [wire(1, ("k", "out"), ("n2", "n")), wire(3, ("n2", "t1"), ("w", "in"))], variables)


def test_copier_retirer_extraire(app):
    """Une boucle copiée garde son registre sur la même variable. Retirée, elle laisse les accès qu'elle
    résumait : une lecture au début, une écriture à la fin, une lecture après. Faite sous-VI, elle
    emporte la variable, dont seul le registre se servait : le programme affiche toujours 15."""
    srv, page = app
    prepared(srv, page, "Usages", {"Main": sur_total()})
    page.locator('.node[data-id="n2"] > .legend').click()
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    expect(page.locator(".term.shift.bound .shift-var")).to_have_count(2)
    save(page)
    loops = [n for n in saved_vi(srv, "Usages", "Main")["diagram"]["nodes"] if n["type"] == "for"]
    assert [lp["tunnels"][0].get("var") for lp in loops] == ["v1", "v1"]
    page.keyboard.press("Control+z")
    expect(page.locator(".term.shift.bound .shift-var")).to_have_count(1)

    page.locator('.node[data-id="n2"] > .legend').click(button="right")
    page.locator(".menu-item", has_text="Retirer la boucle, garder son contenu").click()
    expect(page.locator('.node[data-id="n2"]')).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Usages", "Main")
    accesses = sorted((n["props"]["access"], n["x"]) for n in vi["diagram"]["nodes"] if n["type"] == "var" and n["props"]["var"] == "v1")
    assert [a for a, _ in accesses] == ["read", "read", "write"]
    by_id = {n["id"]: n for n in vi["diagram"]["nodes"]}
    links = {(by_id[w["from"][0]]["type"], w["to"][0]) for w in vi["diagram"]["wires"] if w["from"][0] in by_id}
    assert ("var", "b") in links and ("var", "w") in links                 # lu avant l'addition, lu après pour « somme »
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)

    page.locator('.node[data-id="n2"] > .legend').click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Boucle")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Boucle » créé")).to_be_visible()
    save(page)
    sub = saved_vi(srv, "Usages", "Boucle")
    assert [(v["name"], v["scope"]) for v in sub["variables"]][0] == ("total", "local")
    sub_loop = [n for n in sub["diagram"]["nodes"] if n["type"] == "for"][0]
    assert sub_loop["tunnels"][0]["var"] == sub["variables"][0]["id"]
    assert output(page) == ["somme = 15"]


def test_l_ordre_d_une_boucle_qui_travaille_sur_une_variable(app):
    """La boucle lit et écrit « total » : à côté d'une autre écriture de « total » dans le même cadre, l'ordre
    compte, et les deux portent leur rang. La variable est listée parmi les usages de la boucle."""
    from test_ui_variables import order_marks
    srv, page = app
    nodes, wires, variables = sur_total()
    nodes += [const("c", "i32", 99, 560, 200), wr("w2", "v1", 640, 200)]
    wires += [wire(4, ("c", "out"), ("w2", "in"))]
    prepared(srv, page, "Ordre", {"Main": (nodes, wires, variables)})
    expect_no_error(page)
    marks = order_marks(page, 2)
    assert set(marks) == {"n2", "w2"} and marks["n2"] < marks["w2"]
    page.locator('.node[data-id="w2"]').click()
    rows = page.locator("#inspector .insp-pin .pin-name")
    expect(rows).to_have_text(["Écriture (ce bloc)", "Registre de la boucle For"])
