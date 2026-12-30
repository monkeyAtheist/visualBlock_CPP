"""Tests des structures dans l'éditeur (Playwright + Chromium) : tout se fait à la souris.

    python3 -m pytest tests/test_ui_structures.py
"""
from playwright.sync_api import expect

from test_ui import activate, app, box_of, browser, center, choose, name_variable, new_project, open_vi, pin, place, run, saved_vi, wire, wrap_in  # noqa: F401


# --- aides ------------------------------------------------------------------------------------

def spot(page, node, name, side="outer", direction=None):
    """Centre d'une broche. Une borne de structure a une broche par face (side) ; un registre à
    décalage en a deux par face : direction « out » (la donnée en sort) ou « in » (elle y entre)."""
    sel = f'.pin{"." + direction if direction else ""}[data-node="{node}"][data-pin="{name}"][data-side="{side}"] .hit'
    return page.evaluate(
        """(sel) => {
            const all = document.querySelectorAll(sel);
            if (all.length !== 1) throw new Error(all.length + ' broche(s) pour ' + sel);
            const r = all[0].getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2];
        }""", sel)


def drag(page, a, b):
    """Glisse de a à b (coordonnées de la page)."""
    page.mouse.move(*a)
    page.mouse.down()
    page.mouse.move((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, steps=4)
    page.mouse.move(*b, steps=4)
    page.mouse.up()
    page.wait_for_timeout(80)


def at(page, x, y):
    """Point de la feuille, en coordonnées de la page."""
    box = page.locator("#canvas").bounding_box()
    return [box["x"] + x, box["y"] + y]


def set_value(page, node, text):
    page.locator(f'.node[data-id="{node}"]').dblclick()
    page.locator(".inline-edit").fill(text)
    page.keyboard.press("Enter")


def border(page, node, dy=100):
    """Point du bord gauche d'une structure."""
    box = box_of(page.locator(f'.node[data-id="{node}"] > .frame'))
    return [box["x"] + 1, box["y"] + dy]


def click_wire(page, wire_id):
    """Clique un fil près de son arrivée : là, il ne partage son tracé avec aucun autre."""
    x, y = page.evaluate(
        """(id) => {
            const path = document.querySelector(`.wire[data-id="${id}"] .line`);
            const p = path.getPointAtLength(path.getTotalLength() - 8).matrixTransform(path.getScreenCTM());
            return [p.x, p.y];
        }""", wire_id)
    page.mouse.click(x, y)


def wire_at(page, wire_id, t=0.5):
    """Point d'un fil, à la fraction t de sa longueur (coordonnées de la page)."""
    return page.evaluate(
        """([id, t]) => {
            const path = document.querySelector(`.wire[data-id="${id}"] .line`);
            const p = path.getPointAtLength(path.getTotalLength() * t).matrixTransform(path.getScreenCTM());
            return [p.x, p.y];
        }""", [wire_id, t])


def selected(page):
    """(nœuds, fils) sélectionnés sur la feuille."""
    ids = "els => els.map(e => e.dataset.id).sort()"
    return page.locator(".node.selected").evaluate_all(ids), page.locator(".wire.selected").evaluate_all(ids)


def save(page):
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)


def all_ids(diagram):
    out = []
    for n in diagram["nodes"]:
        out.append(n["id"])
        for frame in n.get("frames", []):
            out += all_ids(frame)
    return out


def expect_no_error(page):
    expect(page.locator(".cart-cell.good .cart-val")).to_have_text("Exécutable")


# --- tests ------------------------------------------------------------------------------------

def test_boucle_for_et_registre_a_la_souris(app):
    """Somme de 1 à N : boucle For, borne i, registre à décalage créé par le menu du bord."""
    srv, page = app
    new_project(page, "Boucle")
    place(page, "Boucle For", 300, 120)               # n1 : cadre de 240 × 160
    place(page, "Constante entière", 150, 150)        # n2, dehors
    place(page, "Incrémenter", 360, 200)              # n3, dedans
    place(page, "Additionner", 440, 160)              # n4, dedans
    place(page, "Sortie du VI", 640, 180)             # n5, dehors
    assert page.locator('.node[data-id="n1"] .node').count() == 2      # deux blocs sont dans le cadre
    set_value(page, "n2", "5")

    drag(page, spot(page, "n2", "out"), spot(page, "n1", "n"))                       # constante -> N
    drag(page, spot(page, "n1", "i", "inner"), spot(page, "n3", "x"))                # i -> incrémenter
    wire(page, ("n3", "out"), ("n4", "y"))

    page.mouse.click(*border(page, "n1"), button="right")
    page.locator(".menu-item", has_text="Ajouter un registre à décalage").click()
    expect(page.locator(".term.shift")).to_have_count(2)                             # une borne par bord
    drag(page, spot(page, "n1", "t1", "inner", "out"), spot(page, "n4", "x"))        # valeur précédente -> addition
    drag(page, spot(page, "n4", "out"), spot(page, "n1", "t1", "inner", "in"))       # addition -> valeur suivante
    drag(page, spot(page, "n1", "t1", "outer", "out"), spot(page, "n5", "in"))       # valeur finale -> sortie du VI
    expect_no_error(page)
    assert page.locator(".term.tunnel").count() == 0                                 # aucun tunnel : tout passe par des bornes

    out = run(page)
    assert "Sortie = 15" in out

    vi = saved_vi(srv, "Boucle", "Main")
    loop = [n for n in vi["diagram"]["nodes"] if n["type"] == "for"][0]
    assert vi["format"] == 4                          # le VI a une variable : sa sortie
    assert loop["tunnels"] == [{"id": "t1", "kind": "shift", "y": loop["tunnels"][0]["y"]}]
    assert sorted(n["id"] for n in loop["frames"][0]["nodes"]) == ["n3", "n4"]
    assert len(loop["frames"][0]["wires"]) == 4 and len(vi["diagram"]["wires"]) == 2

    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("for (int32_t i_n1 = 0; i_n1 < 5; ++i_n1) {")


def test_tunnels_crees_au_passage_du_bord(app):
    """Un fil tiré à travers le bord d'une boucle crée le tunnel ; le même tunnel resserre à la même source."""
    srv, page = app
    new_project(page, "Tunnels")
    place(page, "Boucle While", 300, 120)             # n1
    place(page, "Constante numérique", 150, 160)      # n2, dehors
    place(page, "Multiplier", 400, 160)               # n3, dedans
    place(page, "Sortie du VI", 650, 180)             # n4, dehors
    place(page, "Constante booléenne", 420, 230)      # n5, dedans
    set_value(page, "n2", "3")
    page.locator('.node[data-id="n5"]').dblclick()                                   # FAUX -> VRAI : une seule itération
    expect(page.locator('.node[data-id="n5"] .nt-value')).to_have_text("VRAI")

    wire(page, ("n2", "out"), ("n3", "x"))
    expect(page.locator(".term.tunnel")).to_have_count(1)
    wire(page, ("n2", "out"), ("n3", "y"))
    expect(page.locator(".term.tunnel")).to_have_count(1)                            # même source : même tunnel
    wire(page, ("n3", "out"), ("n4", "in"))
    expect(page.locator(".term.tunnel")).to_have_count(2)
    drag(page, spot(page, "n5", "out"), spot(page, "n1", "stop", "inner"))
    expect_no_error(page)
    assert "Sortie = 9" in run(page)

    vi = saved_vi(srv, "Tunnels", "Main")
    loop = [n for n in vi["diagram"]["nodes"] if n["type"] == "while"][0]
    assert [t["kind"] for t in loop["tunnels"]] == ["in", "out"]
    assert len(vi["diagram"]["wires"]) == 2 and len(loop["frames"][0]["wires"]) == 4

    # Sans son fil extérieur, le tunnel d'entrée reste (il alimente encore le bloc) et l'erreur le désigne.
    outer = [w["id"] for w in vi["diagram"]["wires"] if w["to"][0] == "n1"][0]
    click_wire(page, outer)
    page.keyboard.press("Delete")
    expect(page.locator(".term.tunnel.bad")).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("n'est pas câblé à l'extérieur")

    # Quand plus aucun fil ne le touche, il disparaît de lui-même.
    for w in [w["id"] for w in loop["frames"][0]["wires"] if w["from"] == ["n1", "t1"]]:
        click_wire(page, w)
        page.keyboard.press("Delete")
    expect(page.locator(".term.tunnel")).to_have_count(1)

    # Clic droit sur un tunnel : le supprimer, avec ses fils des deux côtés.
    page.mouse.click(*spot(page, "n1", "t2", "outer"), button="right")
    page.locator(".menu-item", has_text="Supprimer le tunnel").click()
    expect(page.locator(".term.tunnel")).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(1)                                   # reste la condition d'arrêt

    page.locator("#canvas").focus()
    for _ in range(4):
        page.keyboard.press("Control+z")
    expect(page.locator(".term.tunnel")).to_have_count(2)
    expect_no_error(page)


def test_glisser_un_bloc_dans_une_boucle_puis_dehors(app):
    """Le bloc change de cadre ; ses fils passent par des tunnels, puis redeviennent directs."""
    srv, page = app
    new_project(page, "Glisser")
    place(page, "Constante numérique", 150, 120)      # n1
    place(page, "Incrémenter", 320, 120)              # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    pin(page, "n2", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n3
    set_value(page, "n1", "4")
    place(page, "Boucle For", 300, 300)               # n4
    page.mouse.click(*spot(page, "n4", "n"), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()               # n5 : constante entière reliée à N
    set_value(page, "n5", "3")
    expect_no_error(page)

    # Pendant le déplacement, le cadre d'arrivée est mis en évidence.
    start = center(page.locator('.node[data-id="n2"] > .body'))
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(*at(page, 400, 360), steps=6)
    expect(page.locator('.node[data-id="n4"].drop')).to_have_count(1)
    page.mouse.up()
    expect(page.locator('.node[data-id="n4"] .node[data-id="n2"]')).to_have_count(1)
    expect(page.locator(".term.tunnel")).to_have_count(2)                            # un tunnel d'entrée, un de sortie
    expect_no_error(page)
    # Déplacer un bloc ne change pas le type de ses fils : les tunnels créés au passage n'indexent pas.
    expect(page.locator(".term.tunnel.indexed")).to_have_count(0)
    assert "x + 1 = 5" in run(page)

    # Retour dehors : les fils redeviennent directs et les tunnels, devenus inutiles, disparaissent.
    drag(page, center(page.locator('.node[data-id="n2"] > .body')), at(page, 340, 130))
    expect(page.locator('.node[data-id="n4"] .node')).to_have_count(0)
    expect(page.locator(".term.tunnel")).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(3)
    expect_no_error(page)
    assert "= 5" in run(page)
    vi = saved_vi(srv, "Glisser", "Main")
    assert sorted((w["from"][0], w["to"][0]) for w in vi["diagram"]["wires"]) == [("n1", "n2"), ("n2", "n3"), ("n5", "n4")]


def test_condition_a_deux_cas(app):
    srv, page = app
    new_project(page, "Cas")
    place(page, "Condition", 300, 120)                # n1
    place(page, "Entrée du VI", 120, 150, "actif")    # n2
    page.locator('#inspector [data-key="dataType"]').select_option("bool")
    drag(page, spot(page, "n2", "out"), spot(page, "n1", "sel"))
    place(page, "Constante chaîne", 360, 190)         # n3, dans le cas Vrai
    set_value(page, "n3", "oui")
    place(page, "Sortie du VI", 660, 190)             # n4, dehors
    wire(page, ("n3", "out"), ("n4", "in"))
    expect(page.locator(".term.tunnel")).to_have_count(1)

    # Le tunnel de sortie n'est câblé que dans le cas Vrai.
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("câblé dans les deux cas")

    # Cas Faux : un autre diagramme, le même tunnel.
    expect(page.locator('.node[data-id="n1"] .frame-switch text')).to_have_text("Vrai")
    page.locator('.node[data-id="n1"] .frame-switch').click()
    expect(page.locator('.node[data-id="n1"] .frame-switch text')).to_have_text("Faux")
    expect(page.locator('.node[data-id="n3"]')).to_have_count(0)
    expect(page.locator(".term.tunnel")).to_have_count(1)
    place(page, "Constante chaîne", 360, 190)         # n5, dans le cas Faux
    set_value(page, "n5", "non")
    drag(page, spot(page, "n5", "out"), spot(page, "n1", "t1", "inner"))
    expect_no_error(page)

    assert "Sortie = non" in run(page)
    page.locator(".field.args").fill("--actif=true")
    assert "Sortie = oui" in run(page)

    vi = saved_vi(srv, "Cas", "Main")
    case = [n for n in vi["diagram"]["nodes"] if n["type"] == "case"][0]
    assert [[n["id"] for n in f["nodes"]] for f in case["frames"]] == [["n3"], ["n5"]]
    assert case["props"]["shown"] == 1

    # Une erreur dans le cas masqué est signalée sur le sélecteur de cas, et la liste d'erreurs y mène.
    page.locator('.node[data-id="n1"] .frame-switch').click()
    page.locator('.node[data-id="n1"] .frame-switch').click()                        # retour au cas Faux
    place(page, "Racine carrée", 420, 230)            # n6, non câblé
    page.locator('.node[data-id="n1"] .frame-switch').click()                        # cas Vrai : n6 est masqué
    expect(page.locator('.node[data-id="n1"] .frame-switch.has-error')).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    page.locator(".diag.error").first.click()
    expect(page.locator('.node[data-id="n6"].selected')).to_have_count(1)
    expect(page.locator('.node[data-id="n1"] .frame-switch text')).to_have_text("Faux")


def test_entourer_redimensionner_dupliquer(app):
    srv, page = app
    new_project(page, "Entourer")
    place(page, "Constante numérique", 150, 150)      # n1
    place(page, "Multiplier", 330, 150)               # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    wire(page, ("n1", "out"), ("n2", "y"))
    pin(page, "n2", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n3
    set_value(page, "n1", "2")

    # Clic droit sur le bloc : le placer dans une boucle. Ses trois fils passent par deux tunnels.
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une boucle For")        # n4
    expect(page.locator('.node[data-id="n4"] .node[data-id="n2"]')).to_have_count(1)
    expect(page.locator(".term.tunnel")).to_have_count(2)
    page.mouse.click(*spot(page, "n4", "n"), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()               # n5
    set_value(page, "n5", "1")
    expect_no_error(page)
    assert "x × y = 4" in run(page)

    # Redimensionner par le coin : la taille suit la grille et ne descend pas sous le contenu.
    before = saved_vi(srv, "Entourer", "Main")["diagram"]["nodes"]
    loop = [n for n in before if n["id"] == "n4"][0]
    corner = box_of(page.locator('.node[data-id="n4"] > .resize .hit'))
    grip = [corner["x"] + corner["width"] / 2, corner["y"] + corner["height"] / 2]
    drag(page, grip, [grip[0] + 63, grip[1] + 41])
    save(page)
    after = saved_vi(srv, "Entourer", "Main")["diagram"]["nodes"]
    bigger = [n for n in after if n["id"] == "n4"][0]
    assert (bigger["w"], bigger["h"]) == (loop["w"] + 60, loop["h"] + 40)
    # La sortie, à un pas de grille de la boucle, a glissé d'autant pour garder cet écart ; le reste n'a pas bougé.
    x = lambda nodes, i: [n["x"] for n in nodes if n["id"] == i][0]
    assert x(after, "n3") == x(before, "n3") + 60 and x(after, "n1") == x(before, "n1")
    corner = box_of(page.locator('.node[data-id="n4"] > .resize .hit'))
    grip = [corner["x"] + corner["width"] / 2, corner["y"] + corner["height"] / 2]
    drag(page, grip, [grip[0] - 600, grip[1] - 600])
    save(page)
    small = [n for n in saved_vi(srv, "Entourer", "Main")["diagram"]["nodes"] if n["id"] == "n4"][0]
    inner = small["frames"][0]["nodes"][0]
    assert small["w"] >= inner["x"] + 40 + 20 and small["h"] >= inner["y"] + 40 + 20 and small["w"] < bigger["w"]

    # Dupliquer la boucle : son contenu et ses fils intérieurs suivent, avec des identifiants neufs.
    page.locator('.node[data-id="n4"] > .legend').click()
    expect(page.locator('.node[data-id="n4"].selected')).to_have_count(1)
    page.keyboard.press("Control+d")
    expect(page.locator(".node.k-structure")).to_have_count(2)
    expect(page.locator(".node.k-operator")).to_have_count(2)
    save(page)
    vi = saved_vi(srv, "Entourer", "Main")
    ids = all_ids(vi["diagram"])
    assert len(ids) == len(set(ids)) == 7
    copy = [n for n in vi["diagram"]["nodes"] if n["type"] == "for" and n["id"] != "n4"][0]
    assert len(copy["frames"][0]["nodes"]) == 1 and len(copy["frames"][0]["wires"]) == 3
    assert all(w["from"][0] in (copy["id"], copy["frames"][0]["nodes"][0]["id"]) for w in copy["frames"][0]["wires"])

    # Supprimer la copie emporte son contenu.
    page.keyboard.press("Delete")
    expect(page.locator(".node.k-structure")).to_have_count(1)
    expect(page.locator(".node.k-operator")).to_have_count(1)


def test_capture_imbrication_et_edition_dans_un_cadre(app):
    """Une structure posée sur des blocs les fait entrer ; une structure posée sur une autre l'englobe."""
    srv, page = app
    new_project(page, "Imbrique")
    place(page, "Constante entière", 120, 140)        # n1
    place(page, "Incrémenter", 330, 140)              # n2
    place(page, "Sortie du VI", 700, 150)             # n3, à l'écart
    wire(page, ("n1", "out"), ("n2", "x"))
    wire(page, ("n2", "out"), ("n3", "in"))
    set_value(page, "n1", "3")

    # La boucle For est posée par-dessus « Incrémenter » : le bloc y entre, ses fils prennent des tunnels.
    place(page, "Boucle For", 300, 100)               # n4
    expect(page.locator('.node[data-id="n4"] .node[data-id="n2"]')).to_have_count(1)
    expect(page.locator(".term.tunnel")).to_have_count(2)
    page.mouse.click(*spot(page, "n4", "n"), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()               # n5
    set_value(page, "n5", "2")
    expect_no_error(page)
    assert "Sortie = 4" in run(page)

    # La boucle While est posée par-dessus la boucle For : elle l'englobe et s'agrandit pour la contenir.
    place(page, "Boucle While", 250, 60)              # n6
    expect(page.locator('.node[data-id="n6"] .node[data-id="n4"] .node[data-id="n2"]')).to_have_count(1)
    expect(page.locator(".term.tunnel")).to_have_count(5)                            # While : 2 entrées, 1 sortie ; For : 1 et 1
    page.mouse.click(*spot(page, "n6", "stop", "inner"), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()               # n7, dans la boucle While
    page.locator('.node[data-id="n7"]').dblclick()                                   # VRAI : une seule itération
    expect(page.locator('.node[data-id="n7"] .nt-value')).to_have_text("VRAI")
    expect_no_error(page)
    assert "Sortie = 4" in run(page)

    vi = saved_vi(srv, "Imbrique", "Main")
    root = {n["id"]: n for n in vi["diagram"]["nodes"]}
    assert sorted(root) == ["n1", "n3", "n5", "n6"]
    inner = {n["id"]: n for n in root["n6"]["frames"][0]["nodes"]}
    assert sorted(inner) == ["n4", "n7"]
    assert [n["id"] for n in inner["n4"]["frames"][0]["nodes"]] == ["n2"]
    # Le cadre extérieur contient entièrement le cadre intérieur.
    assert inner["n4"]["x"] >= 20 and inner["n4"]["x"] + inner["n4"]["w"] <= root["n6"]["w"] - 20
    assert inner["n4"]["y"] >= 20 and inner["n4"]["y"] + inner["n4"]["h"] <= root["n6"]["h"] - 20

    # Ctrl+A ne sélectionne que le cadre survolé ; coller dépose dans le cadre survolé.
    box = box_of(page.locator('.node[data-id="n4"] > .frame'))
    page.mouse.click(box["x"] + box["width"] - 30, box["y"] + box["height"] - 30)    # fond de la boucle For
    page.keyboard.press("Control+a")
    assert page.locator(".node.selected").count() == 1
    expect(page.locator('.node[data-id="n2"].selected')).to_have_count(1)
    page.keyboard.press("Control+c")
    outer = box_of(page.locator('.node[data-id="n6"] > .frame'))
    page.mouse.move(outer["x"] + 40, outer["y"] + outer["height"] - 50)              # dans la boucle While, hors de la boucle For
    page.keyboard.press("Control+v")
    expect(page.locator('.node[data-id="n6"] .node.k-operator')).to_have_count(2)
    expect(page.locator('.node[data-id="n4"] .node.k-operator')).to_have_count(1)

    # Supprimer la boucle extérieure emporte tout son contenu ; annuler le rend.
    page.locator('.node[data-id="n6"] > .legend').click()
    page.keyboard.press("Delete")
    expect(page.locator(".node")).to_have_count(3)
    expect(page.locator(".wire")).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(page.locator(".node.k-structure")).to_have_count(2)
    page.keyboard.press("Control+z")                                                 # retire le bloc collé
    expect_no_error(page)


def test_exemple_boucles_dans_l_editeur(app):
    srv, page = app
    activate(page, "DemoBoucles")                      # F5 compile le projet actif, pas celui de l'onglet affiché
    open_vi(page, "Main", project="DemoBoucles")
    expect(page.locator(".node.k-structure")).to_have_count(3)
    expect(page.locator(".term.shift")).to_have_count(4)                             # un registre par boucle, une borne par bord
    expect(page.locator(".term.tunnel")).to_have_count(8)
    expect_no_error(page)
    # Les deux cas de la condition ont chacun leur diagramme.
    expect(page.locator('.node[data-id="n41"] .nt-value')).to_have_text('"Montée trop lente"')
    page.locator('.node[data-id="n40"] .frame-switch').click()
    expect(page.locator('.node[data-id="n43"] .nt-value')).to_have_text('"Montée conforme"')
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)                  # changer de cas ne modifie pas le VI

    out = run(page)
    assert "1.1310953125" in out and "Montée conforme" in out and "pas nécessaires = 59" in out

    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("for (int32_t i_n10 = 0; i_n10 < points; ++i_n10) {")
    expect(code).to_contain_text("if (ge_n22) break;")
    expect(code).to_contain_text("} else {")


def rect(page, selector):
    return page.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }", selector)


def test_selection_et_edition_dans_un_cadre(app):
    srv, page = app
    open_vi(page, "Main", project="DemoBoucles")
    loop = rect(page, '.node[data-id="n10"] > .frame')
    sub = rect(page, '.node[data-id="n11"] > .body')
    prt = rect(page, '.node[data-id="n12"] > .body')

    # Rectangle de sélection tracé dans la boucle For : seuls les blocs de ce cadre sont pris.
    drag(page, [sub[0] - 12, sub[1] - 12], [prt[0] + prt[2] + 8, prt[1] + prt[3] + 8])
    assert sorted(page.locator(".node.selected").evaluate_all("els => els.map(e => e.dataset.id)")) == ["n11", "n12"]
    assert page.locator(".wire.selected").count() == 1                               # le fil qui les relie
    expect(page.locator("#inspector .insp-title")).to_have_text("Sélection")

    # Les flèches déplacent la sélection dans son cadre ; la boucle s'agrandit plutôt que de la laisser dépasser.
    page.locator("#canvas").focus()
    for _ in range(4):
        page.keyboard.press("ArrowRight")
    moved = rect(page, '.node[data-id="n11"] > .body')
    grown = rect(page, '.node[data-id="n10"] > .frame')
    assert round(moved[0] - sub[0]) > 0 and round(moved[1] - sub[1]) == 0
    assert grown[2] > loop[2] and round(grown[0] - loop[0]) == 0
    assert rect(page, '.node[data-id="n12"] > .body')[0] + prt[2] < grown[0] + grown[2]
    for _ in range(4):
        page.keyboard.press("Control+z")
    assert [round(v) for v in rect(page, '.node[data-id="n10"] > .frame')] == [round(v) for v in loop]

    # Une sélection tient dans un seul cadre : Maj+clic sur un bloc d'un autre cadre en commence une nouvelle.
    page.locator('.node[data-id="n11"]').click()
    page.locator('.node[data-id="n30"]').click(modifiers=["Shift"])
    assert page.locator(".node.selected").evaluate_all("els => els.map(e => e.dataset.id)") == ["n30"]

    # Décrocher un fil à l'intérieur d'un cadre : tirer depuis l'entrée câblée et lâcher dans le vide.
    before = page.locator(".wire").count()
    drag(page, spot(page, "n12", "x"), [prt[0] + 20, prt[1] + 70])
    expect(page.locator(".wire")).to_have_count(before - 1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("« valeur » de « Afficher » n'est pas câblée")
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    expect_no_error(page)

    # Une variable posée dans la boucle While : la liste des variables s'ouvre juste sous elle, où qu'elle soit.
    wl = rect(page, '.node[data-id="n20"] > .frame')
    page.locator("#palette-search").fill("Entrée du VI")
    page.locator(".pal-item", has_text="Entrée du VI").first.click()
    page.mouse.click(wl[0] + wl[2] * 0.2, wl[1] + wl[3] * 0.78)                      # la vue est réduite : en proportion du cadre
    page.locator("#palette-search").fill("")
    new = page.locator('.node[data-id="n20"] .node.k-var')
    expect(new).to_have_count(1)
    body = box_of(new.locator(".body"))
    picker = box_of(page.locator(".var-picker"))
    assert abs(picker["x"] - body["x"]) < 6 and 0 <= picker["y"] - (body["y"] + body["height"]) < 12
    name_variable(page, "gain")
    expect(new.locator(".nt-var")).to_have_text("gain")
    expect(page.locator(".insp-code")).to_have_count(0)                              # l'inspecteur montre la variable
    page.locator("#canvas").click(position={"x": 20, "y": 20})
    expect(page.locator(".insp-code")).to_contain_text("double gain")                # devenue paramètre du VI


def test_fil_dans_une_structure_se_selectionne(app):
    """Un fil tiré dans une boucle se saisit par n'importe quel point de son tracé : le clic le
    sélectionne, lui, et non la boucle qui l'entoure ; Suppr et le clic droit n'agissent que sur lui."""
    srv, page = app
    new_project(page, "FilDedans")
    place(page, "Boucle While", 300, 120)             # n1
    place(page, "Constante entière", 340, 170)        # n2, dedans
    place(page, "Incrémenter", 440, 220)              # n3, dedans
    wire(page, ("n2", "out"), ("n3", "x"))            # w1, dans le cadre de la boucle
    assert page.locator('.node[data-id="n1"] .wire').count() == 1

    # Au milieu du fil, loin de toute broche.
    page.mouse.click(*wire_at(page, "w1"))
    assert selected(page) == ([], ["w1"])
    expect(page.locator("#inspector .insp-title")).not_to_have_text("Boucle While")

    # Clic droit : le menu du fil, pas celui de la boucle.
    page.mouse.click(*wire_at(page, "w1", 0.3), button="right")
    assert [t.split("\n")[0] for t in page.locator(".menu-item").all_inner_texts()] == [
        "Brancher un fil ici", "Tracé automatique", "Poser une sonde", "Poser un point d'arrêt", "Supprimer le fil"]
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)

    # Maj+clic ajoute un second fil du même cadre à la sélection.
    place(page, "Incrémenter", 440, 170)              # n4, dedans
    wire(page, ("n2", "out"), ("n4", "x"))            # w2
    page.mouse.click(*wire_at(page, "w1", 0.8))       # sur le tronçon qui n'appartient qu'à lui
    page.keyboard.down("Shift")
    page.mouse.click(*wire_at(page, "w2", 0.75))
    page.keyboard.up("Shift")
    assert selected(page) == ([], ["w1", "w2"])

    # Suppr retire les fils et rien d'autre : la boucle et ses blocs restent.
    page.keyboard.press("Delete")
    expect(page.locator(".wire")).to_have_count(0)
    assert page.locator(".node").evaluate_all("els => els.map(e => e.dataset.id).sort()") == ["n1", "n2", "n3", "n4"]
    page.keyboard.press("Control+z")
    expect(page.locator(".wire")).to_have_count(2)

    # Le bord de la boucle, lui, saisit toujours la boucle.
    page.mouse.click(*border(page, "n1"))
    assert selected(page) == (["n1"], [])
