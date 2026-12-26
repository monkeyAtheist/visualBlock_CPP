"""Blocs dans l'éditeur (Playwright + Chromium) : le nombre d'entrées d'un bloc qui en accepte plusieurs
(menu, propriétés, poignée), « Remplacer par… », la conversion d'une boucle, les sous-menus.

    python3 -m pytest tests/test_ui_blocs.py
"""
import re

from playwright.sync_api import expect

from test_ui import app, box_of, browser, center, choose, choose_in, new_project, pin, place, run, saved_vi, wire  # noqa: F401
from test_ui_pose import plate, tile
from test_ui_retrait import undo
from test_ui_structures import at, save, set_value, spot, drag


# --- aides ------------------------------------------------------------------------------------

def block(page, node):
    return page.locator(f'.node[data-id="{node}"]')


def pins_of(page, node):
    """Broches d'un bloc, de haut en bas : les entrées, puis les sorties."""
    return page.evaluate(
        """(id) => [...document.querySelectorAll(`.pin[data-node="${id}"]`)]
            .sort((a, b) => (a.classList.contains('out') - b.classList.contains('out')) || a.getBoundingClientRect().top - b.getBoundingClientRect().top)
            .map((e) => e.dataset.pin)""", node)


def menu(page, node, label):
    block(page, node).click(button="right")
    page.locator(".menu > .menu-item", has_text=label).click()
    page.wait_for_timeout(120)


def node_of(vi, nid):
    return next(n for n in vi["diagram"]["nodes"] if n["id"] == nid)


def wires_into(vi, nid):
    return sorted((w["from"][0], w["to"][1]) for w in vi["diagram"]["wires"] if w["to"][0] == nid)


def constants(page, values, x=80, y=60, step=50):
    """Pose des constantes numériques l'une sous l'autre : n1, n2, …"""
    for k, value in enumerate(values):
        place(page, "Constante numérique", x, y + step * k)
        set_value(page, f"n{k + 1}", str(value))
    page.locator("#palette-search").fill("")


def grip_drag(page, node, dy, back=None):
    """Tire la poignée sous un bloc de dy pixels (puis, s'il est donné, jusqu'à « back » avant de lâcher)."""
    # Le diagramme est redessiné au retour de chaque vérification : la poignée trouvée peut être remplacée
    # avant d'être mesurée (bounding_box rend alors None). On la reprend jusqu'à pouvoir la mesurer.
    box = None
    for _ in range(40):
        box = block(page, node).locator(".count-grip .hit").bounding_box()
        if box:
            break
        page.wait_for_timeout(50)
    assert box, f"poignée de {node} introuvable"
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    block(page, node).hover()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + dy / 2, steps=3)
    page.mouse.move(x, y + dy, steps=3)
    if back is not None:
        page.mouse.move(x, y + back, steps=4)
    page.mouse.up()
    page.wait_for_timeout(150)


# --- nombre d'entrées --------------------------------------------------------------------------------

def test_nombre_d_entrees_par_le_menu_et_les_proprietes(app):
    srv, page = app
    new_project(page, "Somme")
    constants(page, [1.5, 2, 4])
    place(page, "Additionner", 300, 80)                # n4
    page.locator("#palette-search").fill("")
    wire(page, ("n1", "out"), ("n4", "x"))
    wire(page, ("n2", "out"), ("n4", "y"))
    assert pins_of(page, "n4") == ["x", "y", "out"]

    # Le menu du bloc : une entrée de plus, à câbler ; la retirer n'est pas proposé sous deux entrées.
    block(page, "n4").click(button="right")
    expect(page.locator(".menu-item", has_text="Retirer la dernière entrée")).to_be_disabled()
    page.locator(".menu-item", has_text="Ajouter une entrée").click()
    assert pins_of(page, "n4") == ["x", "y", "y2", "out"]
    expect(block(page, "n4")).to_have_class(re.compile(r"\berror\b"))          # la nouvelle entrée n'est pas câblée
    wire(page, ("n3", "out"), ("n4", "y2"))
    expect(block(page, "n4")).not_to_have_class(re.compile(r"\berror\b"))
    pin(page, "n4", "out").click(button="right")
    choose(page, "Créer une sortie du VI")
    assert "x + y = 7.5" in run(page)
    vi = saved_vi(srv, "Somme", "Main")
    assert vi["format"] == 9 and node_of(vi, "n4")["props"] == {"repeat": 2}

    # Les propriétés : le compteur et ses deux boutons.
    block(page, "n4").click()
    count = page.locator('#inspector [data-key="inputs"]')
    expect(count).to_have_text("3")
    page.locator('#inspector [data-key="inputs-more"]').click()
    expect(count).to_have_text("4")
    assert pins_of(page, "n4") == ["x", "y", "y2", "y3", "out"]
    expect(page.locator("#inspector .insp-diag.error")).to_contain_text("L'entrée « y3 » de « Additionner » n'est pas câblée.")
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(count).to_have_text("3")
    expect(page.locator(".toast")).to_have_count(0)                             # l'entrée retirée était libre

    # Retirer une entrée câblée emporte son fil, et le dit ; Annuler rend l'un et l'autre.
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(count).to_have_text("2")
    expect(page.locator(".toast.info")).to_contain_text("Un fil n'a pas pu suivre : il a été retiré.")
    expect(page.locator('#inspector [data-key="inputs-less"]')).to_be_disabled()
    assert pins_of(page, "n4") == ["x", "y", "out"]
    save(page)
    vi = saved_vi(srv, "Somme", "Main")
    assert "props" not in node_of(vi, "n4") and vi["format"] == 4                # revenu à deux entrées : plus rien à retenir
    assert wires_into(vi, "n4") == [("n1", "x"), ("n2", "y")]
    undo(page)
    assert pins_of(page, "n4") == ["x", "y", "y2", "out"]
    save(page)
    assert wires_into(saved_vi(srv, "Somme", "Main"), "n4") == [("n1", "x"), ("n2", "y"), ("n3", "y2")]
    assert "x + y = 7.5" in run(page)

    # Le menu s'arrête au maximum du bloc.
    for _ in range(14):
        menu(page, "n4", "Ajouter une entrée")
    assert len(pins_of(page, "n4")) == 18
    block(page, "n4").click(button="right")
    expect(page.locator(".menu-item", has_text="Ajouter une entrée")).to_be_disabled()
    page.keyboard.press("Escape")


def test_poignee_sous_le_bloc(app):
    srv, page = app
    new_project(page, "Poignee")
    constants(page, [1, 2, 3])
    place(page, "Multiplier", 300, 80)                 # n4
    page.locator("#palette-search").fill("")
    wire(page, ("n1", "out"), ("n4", "x"))
    wire(page, ("n2", "out"), ("n4", "y"))
    height = box_of(block(page, "n4").locator(".body"))["height"]

    # Tirer vers le bas : une entrée tous les 20 px, et le bloc grandit d'autant.
    grip_drag(page, "n4", 44)
    assert pins_of(page, "n4") == ["x", "y", "y2", "y3", "out"]
    assert box_of(block(page, "n4").locator(".body"))["height"] > height
    wire(page, ("n3", "out"), ("n4", "y3"))
    save(page)
    vi = saved_vi(srv, "Poignee", "Main")
    assert node_of(vi, "n4")["props"] == {"repeat": 3}

    # Vers le haut : pas en dessous de deux entrées ; les fils des entrées retirées tombent au lâcher.
    grip_drag(page, "n4", -200)
    assert pins_of(page, "n4") == ["x", "y", "out"]
    expect(page.locator(".toast.info")).to_contain_text("Un fil n'a pas pu suivre")
    undo(page)
    assert pins_of(page, "n4") == ["x", "y", "y2", "y3", "out"]
    save(page)
    assert wires_into(saved_vi(srv, "Poignee", "Main"), "n4") == [("n1", "x"), ("n2", "y"), ("n3", "y3")]

    # Un aller-retour dans le même geste ne change rien : ni fil perdu, ni modification à enregistrer.
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    grip_drag(page, "n4", -60, back=0)
    assert pins_of(page, "n4") == ["x", "y", "y2", "y3", "out"]
    expect(page.locator(".toast")).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert wires_into(saved_vi(srv, "Poignee", "Main"), "n4") == [("n1", "x"), ("n2", "y"), ("n3", "y3")]

    # Un bloc sans entrée répétable n'a pas de poignée.
    place(page, "Soustraire", 300, 320)                # n5
    page.locator("#palette-search").fill("")
    expect(block(page, "n5").locator(".count-grip")).to_have_count(0)
    block(page, "n5").click(button="right")
    expect(page.locator(".menu-item", has_text="Ajouter une entrée")).to_have_count(0)
    page.keyboard.press("Escape")


def test_concatener_et_construire_un_tableau(app):
    srv, page = app
    new_project(page, "Texte")
    for k, text in enumerate(["Banc ", "prêt", " !"]):
        place(page, "Constante chaîne", 80, 60 + 50 * k)
        set_value(page, f"n{k + 1}", text)
    place(page, "Concaténer", 300, 60)                 # n4
    page.locator("#palette-search").fill("")
    menu(page, "n4", "Ajouter une entrée")
    # Les entrées portent leur rang sur le bloc.
    assert block(page, "n4").locator(".nt-pin").evaluate_all("(els) => els.map((e) => e.textContent)")[:3] == ["chaîne 1", "chaîne 2", "chaîne 3"]
    for k, name in enumerate(["a", "b", "b2"]):
        wire(page, (f"n{k + 1}", "out"), ("n4", name))
    pin(page, "n4", "out").click(button="right")
    choose(page, "Créer une sortie du VI")
    assert "résultat = Banc prêt !" in run(page)

    # « Construire un tableau » : deux entrées à la pose, autant que l'on veut ensuite.
    place(page, "Construire un tableau", 300, 260)     # n6
    page.locator("#palette-search").fill("")
    assert pins_of(page, "n6") == ["e", "e2", "out"]
    grip_drag(page, "n6", 20)
    assert pins_of(page, "n6") == ["e", "e2", "e3", "out"]
    for k, name in enumerate(["e", "e2", "e3"]):
        wire(page, (f"n{k + 1}", "out"), ("n6", name))
    pin(page, "n6", "out").click(button="right")
    choose(page, "Créer une sortie du VI")
    assert 'tableau = ["Banc ", "prêt", " !"]' in run(page)
    vi = saved_vi(srv, "Texte", "Main")
    assert node_of(vi, "n4")["props"] == {"repeat": 2} and node_of(vi, "n6")["props"] == {"repeat": 3}
    # Revenu à ses deux entrées d'origine, le bloc ne retient plus rien.
    grip_drag(page, "n6", -20)
    save(page)
    assert "props" not in node_of(saved_vi(srv, "Texte", "Main"), "n6")


# --- remplacer ---------------------------------------------------------------------------------------

def test_remplacer_un_bloc(app):
    srv, page = app
    new_project(page, "Remplace")
    constants(page, [2, 3, 4])
    place(page, "Additionner", 300, 80)                # n4
    page.locator("#palette-search").fill("")
    menu(page, "n4", "Ajouter une entrée")
    for k, name in enumerate(["x", "y", "y2"]):
        wire(page, (f"n{k + 1}", "out"), ("n4", name))
    pin(page, "n4", "out").click(button="right")
    choose(page, "Créer une sortie du VI")
    assert "x + y = 9" in run(page)

    # « Remplacer par… » ouvre le menu de pose sur la famille du bloc, sans lui.
    menu(page, "n4", "Remplacer par…")
    pose = page.locator(".pose")
    expect(pose.locator(".pose-title")).to_have_text("Remplacer « Additionner » par")
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Numérique")
    names = plate(page).locator(".pose-name").all_inner_texts()
    assert "Additionner" not in names and "Multiplier" in names
    assert "Variables" not in pose.locator(".pose-tile-name").all_inner_texts()      # ni variable ni structure à cette place
    assert "Structures" not in pose.locator(".pose-tile-name").all_inner_texts()

    # Même place, mêmes fils, même nombre d'entrées.
    before = box_of(block(page, "n4"))
    plate(page).locator('.pose-item[title="Multiplier"]').click()
    expect(page.locator(".pose")).to_have_count(0)
    expect(page.locator(".toast")).to_have_count(0)
    assert pins_of(page, "n4") == ["x", "y", "y2", "out"]
    after = box_of(block(page, "n4"))
    assert (after["x"], after["y"]) == (before["x"], before["y"])
    assert "x + y = 24" in run(page)                                           # la sortie créée garde son nom
    vi = saved_vi(srv, "Remplace", "Main")
    assert node_of(vi, "n4")["type"] == "num.mul" and node_of(vi, "n4")["props"] == {"repeat": 2}
    assert wires_into(vi, "n4") == [("n1", "x"), ("n2", "y"), ("n3", "y2")]

    # Un bloc à deux entrées n'a pas de place pour le troisième fil : il tombe, et l'éditeur le dit.
    menu(page, "n4", "Remplacer par…")
    plate(page).locator('.pose-item[title="Soustraire"]').click()
    expect(page.locator(".toast.info")).to_contain_text("Un fil n'a pas pu suivre : il a été retiré.")
    assert pins_of(page, "n4") == ["x", "y", "out"]
    assert "x + y = -1" in run(page)
    undo(page)
    assert pins_of(page, "n4") == ["x", "y", "y2", "out"]
    assert "x + y = 24" in run(page)

    # Par la recherche, vers un bloc d'une autre forme : les sorties se suivent dans l'ordre.
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    menu(page, "n4", "Remplacer par…")
    page.keyboard.type("max et")
    page.keyboard.press("Enter")
    assert pins_of(page, "n4") == ["x", "y", "y2", "max", "min"]
    assert "x + y = 4" in run(page)                                            # la plus grande des trois entrées
    vi = saved_vi(srv, "Remplace", "Main")
    assert node_of(vi, "n4")["type"] == "num.minmax"
    assert [w["from"] for w in vi["diagram"]["wires"] if w["from"][0] == "n4"] == [["n4", "max"]]

    # Vers une autre famille, par sa tuile ; Échap referme sans rien changer.
    menu(page, "n4", "Remplacer par…")
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)
    assert pins_of(page, "n4") == ["x", "y", "y2", "max", "min"]
    menu(page, "n4", "Remplacer par…")
    tile(page, "Tableau").click()
    plate(page).locator('.pose-item[title="Construire un tableau"]').click()
    assert pins_of(page, "n4") == ["e", "e2", "e3", "out"]
    assert "x + y = [2, 3, 4]" in run(page)


def test_remplacer_un_sous_vi_et_une_constante_reste_une_constante(app):
    srv, page = app
    # Dans l'exemple, « Main » appelle le sous-VI « Moyenne » (a, b → moyenne) : un bloc le remplace.
    page.locator('.tree-row.vi[data-vi="Main"]').first.click()
    expect(page.locator(".node.k-subvi")).to_have_count(1)
    sub = page.locator(".node.k-subvi").get_attribute("data-id")
    page.locator(".node.k-subvi").click(button="right")
    page.locator(".menu > .menu-item", has_text="Remplacer par…").click()
    expect(page.locator(".pose .pose-title")).to_have_text("Remplacer « Moyenne » par")
    page.keyboard.type("additionner")
    page.keyboard.press("Enter")
    expect(page.locator(".node.k-subvi")).to_have_count(0)
    assert pins_of(page, sub) == ["x", "y", "out"]
    expect(page.locator(".toast")).to_have_count(0)                             # deux entrées, une sortie : tout suit
    expect(page.locator(".cart-cell.good .cart-val")).to_have_text("Exécutable")

    # Une variable ou une structure ne se remplace pas ainsi.
    page.locator(".node.k-var").first.click(button="right")
    expect(page.locator(".menu-item", has_text="Remplacer par…")).to_have_count(0)
    page.keyboard.press("Escape")


def test_remplacer_une_boucle_par_une_autre(app):
    srv, page = app
    new_project(page, "Boucle")
    place(page, "Constante entière", 60, 100)          # n1
    set_value(page, "n1", "3")
    place(page, "Boucle For", 200, 60)                 # n2
    place(page, "Afficher", 280, 110)                  # n3, dans la boucle
    page.locator("#palette-search").fill("")
    drag(page, center(pin(page, "n1", "out")), spot(page, "n2", "n"))
    drag(page, spot(page, "n2", "i", "inner"), center(pin(page, "n3", "x")))
    out = run(page)
    assert [l for l in out.splitlines() if l.strip() in ("0", "1", "2")] == ["0", "1", "2"]

    # For → While : le contenu reste, le fil de N n'a plus de borne et tombe.
    border = box_of(block(page, "n2").locator("> .frame"))
    page.mouse.click(border["x"] + 1, border["y"] + 60, button="right")
    choose_in(page, "Remplacer par", "Une boucle while")
    expect(page.locator(".toast.info")).to_contain_text("Un fil n'a pas pu suivre")
    save(page)
    vi = saved_vi(srv, "Boucle", "Main")
    loop = node_of(vi, "n2")
    assert loop["type"] == "while" and [n["id"] for n in loop["frames"][0]["nodes"]] == ["n3"]
    assert [w["from"] for w in loop["frames"][0]["wires"]] == [["n2", "i"]]         # i existe dans les deux boucles
    assert vi["diagram"]["wires"] == []
    expect(page.locator("#inspector .insp-title")).to_have_text("Boucle While")

    # Annuler rend la boucle For et son fil ; While → cadencée garde la condition d'arrêt.
    undo(page)
    save(page)
    vi = saved_vi(srv, "Boucle", "Main")
    assert node_of(vi, "n2")["type"] == "for" and len(vi["diagram"]["wires"]) == 1
    page.mouse.click(border["x"] + 1, border["y"] + 60, button="right")
    expect(page.locator(".menu > .menu-item.has-sub", has_text="Remplacer par")).to_have_count(1)
    choose_in(page, "Remplacer par", "Une boucle cadencée")
    save(page)
    assert node_of(saved_vi(srv, "Boucle", "Main"), "n2")["type"] == "timed"

    # Une condition ou une séquence ne se convertit pas.
    place(page, "Condition", 200, 320)
    page.locator("#palette-search").fill("")
    cond = page.locator(".node.k-structure").last
    box = box_of(cond.locator("> .frame"))
    page.mouse.click(box["x"] + 1, box["y"] + 40, button="right")
    expect(page.locator(".menu > .menu-item.has-sub", has_text="Remplacer par")).to_have_count(0)
    page.keyboard.press("Escape")


# --- sous-menus --------------------------------------------------------------------------------------

def test_sous_menus(app):
    srv, page = app
    new_project(page, "Menus")
    place(page, "Constante numérique", 120, 120)       # n1
    page.locator("#palette-search").fill("")

    # Au survol : le sous-menu s'ouvre à côté de son entrée ; il se referme quand on s'attarde ailleurs.
    block(page, "n1").click(button="right")
    parent = page.locator(".menu > .menu-item.has-sub", has_text="Placer dans")
    expect(page.locator(".menu.sub")).to_have_count(0)
    parent.hover()
    sub = page.locator(".menu.sub")
    expect(sub).to_be_visible()
    assert sub.locator(".menu-item").all_inner_texts() == ["Une boucle While", "Une boucle For", "Une boucle cadencée", "Une condition", "Une séquence", "Une gestion d'erreur", "Une désactivation",
                                                           "Une tâche",   # en même temps que le reste (0.29)
                                                           "Une section exclusive",   # sous un verrou (0.33)
                                                           "#ifdef…", "#ifndef…", "#if…",   # compilation conditionnelle (0.28)
                                                           "Une spécialisation"]   # un cadre par sorte de type (0.57)
    assert sub.bounding_box()["x"] >= parent.bounding_box()["x"] + parent.bounding_box()["width"] - 8
    page.locator(".menu > .menu-item", has_text="Dupliquer").hover()
    expect(page.locator(".menu.sub")).to_have_count(0)

    # Au clavier : les flèches parcourent le menu, droite ouvre, gauche referme, Entrée choisit.
    page.keyboard.press("Escape")
    block(page, "n1").click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Remplacer par…")).to_be_focused()      # la première entrée du menu
    page.keyboard.press("ArrowUp")                         # de la première à la dernière, et retour
    expect(page.locator(".menu > .menu-item", has_text="Supprimer")).to_be_focused()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(parent).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(page.locator(".menu > .menu-item", has_text="Désactiver ce code")).to_be_focused()
    page.keyboard.press("ArrowUp")
    page.keyboard.press("ArrowRight")
    expect(sub.locator(".menu-item").first).to_be_focused()
    page.keyboard.press("ArrowLeft")
    expect(page.locator(".menu.sub")).to_have_count(0)
    expect(parent).to_be_focused()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")                           # « Une boucle For »
    expect(page.locator(".menu")).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Menus", "Main")
    assert [n["type"] for n in vi["diagram"]["nodes"]] == ["for"]
    assert [n["id"] for n in vi["diagram"]["nodes"][0]["frames"][0]["nodes"]] == ["n1"]

    # Contre le bord droit de la fenêtre, le sous-menu s'ouvre à gauche, et reste dans la fenêtre.
    canvas = page.locator("#canvas").bounding_box()
    page.set_viewport_size({"width": 900, "height": 640})
    page.wait_for_timeout(150)
    place(page, "Constante numérique", 560, 300)       # n3
    page.locator("#palette-search").fill("")
    page.locator(".node.k-const").last.click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Placer dans").hover()
    expect(sub).to_be_visible()
    size = page.viewport_size
    for box in (page.locator(".menu").first.bounding_box(), sub.bounding_box()):
        assert box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= size["width"] and box["y"] + box["height"] <= size["height"], box
    sub.locator(".menu-item", has_text="Une séquence").click()
    expect(page.locator(".node.k-structure")).to_have_count(2)


# --- blocs à exemplaires (0.12) ------------------------------------------------------------------

def test_indexer_un_tableau_a_plusieurs_indices(app):
    """« Indexer un tableau » gagne des indices par sa poignée, son menu ou ses propriétés : chacun a sa
    sortie, en face de lui. Un indice non câblé prend celui qui suit le précédent ; retirer un indice
    retire aussi le fil qui partait de sa sortie."""
    from test_ui_extraction import output, prepared
    from test_core import node, wire as link
    from test_variables import show

    srv, page = app
    nodes = [node("n1", "const.f64_array", 40, 40, value=[10, 11, 12, 13]), node("n2", "arr.index", 220, 40),
             node("n3", "const.i32", 100, 140, value=1), show("n4", 460, 40), show("n5", 460, 120), show("n6", 460, 200)]
    wires = [link(1, ("n1", "out"), ("n2", "a")), link(2, ("n3", "out"), ("n2", "i")), link(3, ("n2", "out"), ("n4", "x"))]
    prepared(srv, page, "Indices", {"Main": (nodes, wires)})
    assert pins_of(page, "n2") == ["a", "i", "out"]

    grip_drag(page, "n2", 45)                         # deux indices de plus : un tous les 20 px
    assert pins_of(page, "n2") == ["a", "i", "i2", "i3", "out", "out2", "out3"]
    # Chaque sortie est en face de son indice.
    for k in ("", "2", "3"):
        assert box_of(pin(page, "n2", "i" + k))["y"] == box_of(page.locator(f'.pin.out[data-node="n2"][data-pin="out{k}"] .dot'))["y"]
    wire(page, ("n2", "out2"), ("n5", "x"))
    wire(page, ("n2", "out3"), ("n6", "x"))
    assert output(page) == ["11", "12", "13"]

    block(page, "n2").locator("> text").first.click()
    expect(page.locator('#inspector .insp-label', has_text="Nombre d'indices")).to_have_count(1)
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("3")
    block(page, "n2").click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Ajouter un indice")).to_have_count(1)
    page.locator(".menu > .menu-item", has_text="Retirer le dernier indice").click()
    expect(page.locator(".toast", has_text="Un fil n'a pas pu suivre")).to_be_visible()
    assert pins_of(page, "n2") == ["a", "i", "i2", "out", "out2"]
    save(page)
    vi = saved_vi(srv, "Indices", "Main")
    assert vi["format"] == 12 and node_of(vi, "n2")["props"] == {"repeat": 2}
    assert not any(w["from"] == ["n2", "out3"] for w in vi["diagram"]["wires"])
    undo(page)
    assert pins_of(page, "n2") == ["a", "i", "i2", "i3", "out", "out2", "out3"]


def test_remplacer_garde_les_exemplaires(app):
    """« Remplacer par… » d'un bloc à exemplaires vers un autre : le nouveau en prend autant qu'il en faut
    pour garder les fils, entrées et sorties."""
    from test_ui_extraction import prepared
    from test_core import node, wire as link
    from test_variables import show

    srv, page = app
    nodes = [node("n1", "const.i32", 40, 40, value=0xA5), node("n2", "bits.test", 220, 40, repeat=3),
             show("n3", 460, 40), show("n4", 460, 120), show("n5", 460, 200)]
    wires = [link(1, ("n1", "out"), ("n2", "x")), link(2, ("n2", "out"), ("n3", "x")), link(3, ("n2", "out2"), ("n4", "x")),
             link(4, ("n2", "out3"), ("n5", "x"))]
    prepared(srv, page, "Champs", {"Main": (nodes, wires)})
    menu(page, "n2", "Remplacer par…")
    plate(page).locator('.pose-item[title="Extraire un champ"]').click()
    expect(page.locator(".pose")).to_have_count(0)
    assert pins_of(page, "n2") == ["x", "pos", "width", "pos2", "width2", "pos3", "width3", "out", "out2", "out3"]
    save(page)
    vi = saved_vi(srv, "Champs", "Main")
    assert node_of(vi, "n2") == {"id": "n2", "type": "bits.field", "x": 220, "y": 40, "props": {"repeat": 3}}
    assert sorted(w["from"][1] for w in vi["diagram"]["wires"] if w["from"][0] == "n2") == ["out", "out2", "out3"]


def test_ajouter_plusieurs_elements(app):
    """« Ajouter un élément » parle de ses éléments, et non de ses entrées : « Nombre d'éléments » dans les
    propriétés, « Ajouter un élément » dans le menu. Sa sortie reste en face du tableau ; les éléments
    viennent à la fin dans l'ordre de leurs entrées."""
    from test_ui_extraction import output, prepared
    from test_core import node, wire as link
    from test_variables import show

    srv, page = app
    nodes = [node("n1", "const.f64_array", 40, 40, value=[1, 2]), node("n2", "arr.append", 220, 40),
             node("n3", "const.f64", 100, 120, value=3), node("n4", "const.f64", 100, 170, value=4), show("n5", 460, 40)]
    wires = [link(1, ("n1", "out"), ("n2", "a")), link(2, ("n3", "out"), ("n2", "x")), link(3, ("n2", "out"), ("n5", "x"))]
    prepared(srv, page, "Ajouts", {"Main": (nodes, wires)})
    assert pins_of(page, "n2") == ["a", "x", "out"]
    block(page, "n2").click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Retirer le dernier élément")).to_be_disabled()
    page.locator(".menu > .menu-item", has_text="Ajouter un élément").click()
    page.wait_for_timeout(120)
    assert pins_of(page, "n2") == ["a", "x", "x2", "out"]
    assert box_of(pin(page, "n2", "a"))["y"] == box_of(page.locator('.pin.out[data-node="n2"][data-pin="out"] .dot'))["y"]
    wire(page, ("n4", "out"), ("n2", "x2"))
    assert output(page) == ["[1, 2, 3, 4]"]
    block(page, "n2").locator("> text").first.click()
    expect(page.locator('#inspector .insp-label', has_text="Nombre d'éléments")).to_have_count(1)
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("2")
    save(page)
    vi = saved_vi(srv, "Ajouts", "Main")
    assert vi["format"] == 12 and node_of(vi, "n2")["props"] == {"repeat": 2}
