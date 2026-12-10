"""Sous-VI à partir d'une sélection (0.10) : les blocs sélectionnés partent dans un nouveau VI, un appel
prend leur place, et le programme fait la même chose avant et après.

    python3 -m pytest tests/test_ui_extraction.py
"""
import os

from playwright.sync_api import expect

from test_core import make_project, node, wire
from test_structures import struct
from test_ui import activate, app, box_of, browser, new_project, open_vi, pin, place, run, saved_vi, wire as pull  # noqa: F401
from test_ui_structures import at, expect_no_error, save, selected, set_value
from test_variables import const, rd, show, var, wr


def block(page, nid):
    return page.locator(f'.node[data-id="{nid}"]')


def lasso(page, ids):
    """Sélectionne des blocs en tirant un cadre autour d'eux, clic gauche enfoncé."""
    boxes = [box_of(block(page, nid)) for nid in ids]
    x0 = min(b["x"] for b in boxes) - 12
    y0 = min(b["y"] for b in boxes) - 12
    x1 = max(b["x"] + b["width"] for b in boxes) + 12
    y1 = max(b["y"] + b["height"] for b in boxes) + 12
    page.mouse.move(x0, y0)
    page.mouse.down()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=3)
    page.mouse.move(x1, y1, steps=3)
    page.mouse.up()
    assert selected(page)[0] == sorted(ids), selected(page)


def extract(page, nid, name):
    """Clic droit sur un bloc de la sélection, « Créer un sous-VI… », puis son nom."""
    block(page, nid).click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill(name)
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog")).to_have_count(0)
    expect(page.locator(".toast", has_text=f"Sous-VI « {name} » créé")).to_be_visible()
    page.wait_for_timeout(200)


def output(page):
    """Ce que le programme affiche : les lignes de la console entre son lancement et sa fin."""
    lines = run(page).splitlines()
    start = max(k for k, line in enumerate(lines) if line.startswith("Exécution de"))
    return [line for line in lines[start + 1:] if line.strip() and not line.startswith("Programme terminé")]


def prepared(srv, page, name, vis, **more):
    """Écrit un projet dans le workspace, recharge l'éditeur et ouvre son VI principal."""
    make_project(srv.workspace, vis, name=name, **more)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != name:
        activate(page, name)                   # c'est le projet actif que F5 exécute
    open_vi(page, "Main", project=name)


def variables(vi):
    return {v["name"]: (v["scope"], v["type"]) for v in vi["variables"]}


# --- tests ------------------------------------------------------------------------------------

def test_selection_au_cadre_devient_un_sous_vi(app):
    """(2 × 3) + 4 : la multiplication et l'addition, prises dans un cadre de sélection, deviennent le
    VI « Calcul ». Trois sources entrent, une valeur sort ; le programme affiche toujours 10."""
    srv, page = app
    new_project(page, "Extrait")
    place(page, "Constante numérique", 60, 100)
    set_value(page, "n1", "2")
    place(page, "Constante numérique", 60, 160)
    set_value(page, "n2", "3")
    place(page, "Constante numérique", 60, 240)
    set_value(page, "n3", "4")
    place(page, "Multiplier", 220, 110)           # n4
    place(page, "Additionner", 360, 170)          # n5
    place(page, "Afficher", 520, 170)             # n6
    pull(page, ("n1", "out"), ("n4", "x"))
    pull(page, ("n2", "out"), ("n4", "y"))
    pull(page, ("n4", "out"), ("n5", "x"))
    pull(page, ("n3", "out"), ("n5", "y"))
    pull(page, ("n5", "out"), ("n6", "x"))
    assert output(page) == ["10"]

    # Un seul bloc : le menu le dit. La sélection au cadre : clic gauche enfoncé sur le fond.
    block(page, "n6").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer un sous-VI à partir de ce bloc…")).to_be_visible()
    page.keyboard.press("Escape")
    a, z = at(page, 200, 90), at(page, 440, 240)
    page.mouse.move(*a)
    page.mouse.down()
    page.mouse.move(*z, steps=6)
    page.mouse.up()
    assert selected(page) == (["n4", "n5"], ["w3"])

    # Un nom déjà pris est refusé, et la boîte reste ouverte.
    block(page, "n5").click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI à partir de la sélection…").click()
    expect(page.locator(".dialog h3")).to_have_text("Créer un sous-VI à partir de 2 blocs")
    page.locator(".dialog input").fill("main")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog .field-error")).to_have_text("Un VI porte déjà ce nom dans ce projet.")
    page.locator(".dialog input").fill("Calcul")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Calcul » créé")).to_be_visible()

    # L'appel a pris la place des deux blocs : trois entrées, une sortie, et il est sélectionné.
    expect(page.locator(".node")).to_have_count(5)
    expect(page.locator(".node.k-subvi .nt-pin")).to_have_text(["x", "y", "y 2", "x + y"])
    call = page.locator(".node.k-subvi").get_attribute("data-id")
    assert selected(page) == ([call], [])
    expect(page.locator(".wire")).to_have_count(4)
    expect_no_error(page)
    assert output(page) == ["10"]

    # Le VI est sur disque, sous Main dans l'arborescence ; l'onglet reste celui de Main.
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    expect(page.locator('.tree-row.vi[data-project="Extrait"][data-vi="Calcul"]')).to_be_visible()
    sub = saved_vi(srv, "Extrait", "Calcul")
    assert variables(sub) == {"x": ("in", "f64"), "y": ("in", "f64"), "y 2": ("in", "f64"), "x + y": ("out", "auto")}
    assert sorted(n["type"] for n in sub["diagram"]["nodes"]) == ["num.add", "num.mul", "var", "var", "var", "var"]
    assert len(sub["diagram"]["wires"]) == 5
    main = saved_vi(srv, "Extrait", "Main")
    assert [n["props"]["vi"] for n in main["diagram"]["nodes"] if n["type"] == "subvi"] == ["Calcul"]

    # Une seule annulation rend le diagramme ; le VI créé reste. Rétablir remet l'appel.
    page.locator("#canvas").click(position={"x": 700, "y": 400})
    page.keyboard.press("Control+z")
    expect(page.locator(".node")).to_have_count(6)
    expect(page.locator(".node.k-subvi")).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(5)
    assert output(page) == ["10"]
    expect(page.locator('.tree-row.vi[data-project="Extrait"][data-vi="Calcul"]')).to_be_visible()
    page.keyboard.press("Control+y")
    expect(page.locator(".node.k-subvi")).to_have_count(1)
    assert output(page) == ["10"]

    # Un double-clic sur l'appel ouvre le sous-VI : ses entrées à gauche, sa sortie à droite.
    page.locator(".node.k-subvi").dblclick()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Calcul")
    expect(page.locator(".node.k-var.read")).to_have_count(3)
    expect(page.locator(".node.k-var.write")).to_have_count(1)
    expect_no_error(page)


def test_dans_une_boucle_les_bornes_sont_l_exterieur(app):
    """Dans une boucle For : l'indice et le registre à décalage sont de l'autre côté des fils. Ils
    deviennent des entrées du sous-VI, et sa sortie retourne au registre."""
    srv, page = app
    loop = struct("n2", "for", 180, 40, 380, 200, tunnels=[("t1", "shift", 80)], frames=[([
        const("n4", "f64", 2, 50, 70), node("n3", "num.mul", 140, 40), node("n5", "num.add", 240, 60),
    ], [
        wire(10, ("n2", "i"), ("n3", "x")), wire(11, ("n4", "out"), ("n3", "y")),
        wire(12, ("n3", "out"), ("n5", "x")), wire(13, ("n2", "t1"), ("n5", "y")), wire(14, ("n5", "out"), ("n2", "t1")),
    ])])
    nodes = [const("n1", "i32", 5, 60, 40), const("n6", "f64", 0, 60, 120), loop, show("n7", 640, 110)]
    wires = [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n6", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("n7", "x"))]
    prepared(srv, page, "Boucle", {"Main": (nodes, wires)})
    assert output(page) == ["20"]                       # 0 + 2 + 4 + 6 + 8

    lasso(page, ["n3", "n4", "n5"])
    extract(page, "n5", "Pas")
    expect_no_error(page)
    assert output(page) == ["20"]
    save(page)
    sub = saved_vi(srv, "Boucle", "Pas")
    assert variables(sub) == {"x": ("in", "i32"), "y": ("in", "f64"), "x + y": ("out", "auto")}
    inside = saved_vi(srv, "Boucle", "Main")["diagram"]["nodes"][2]["frames"][0]
    assert [n["type"] for n in inside["nodes"]] == ["subvi"]
    call = inside["nodes"][0]["id"]
    ids = {v["name"]: v["id"] for v in sub["variables"]}
    assert sorted((w["from"], w["to"]) for w in inside["wires"]) == sorted([
        (["n2", "i"], [call, ids["x"]]), (["n2", "t1"], [call, ids["y"]]), ([call, ids["x + y"]], ["n2", "t1"]),
    ])
    assert [t["kind"] for t in saved_vi(srv, "Boucle", "Main")["diagram"]["nodes"][2]["tunnels"]] == ["shift"]


def test_une_boucle_entiere_et_ses_tableaux(app):
    """Une structure part avec son contenu : le tableau entre par l'appel, le tableau construit en sort."""
    srv, page = app
    loop = struct("n2", "for", 200, 60, 260, 140, tunnels=[("t1", "in", 60, "index"), ("t2", "out", 60, "index")], frames=[([
        const("n4", "f64", 2, 50, 90), node("n3", "num.mul", 130, 40),
    ], [
        wire(10, ("n2", "t1"), ("n3", "x")), wire(11, ("n4", "out"), ("n3", "y")), wire(12, ("n3", "out"), ("n2", "t2")),
    ])])
    nodes = [node("n1", "const.f64_array", 40, 110, value=[1, 2, 3]), loop, show("n5", 560, 100)]
    wires = [wire(1, ("n1", "out"), ("n2", "t1")), wire(2, ("n2", "t2"), ("n5", "x"))]
    prepared(srv, page, "Tableau", {"Main": (nodes, wires)})
    assert output(page) == ["[2, 4, 6]"]

    frame = box_of(page.locator('.node[data-id="n2"] > .frame'))
    edge = (frame["x"] + frame["width"] - 40, frame["y"] + 1)    # le bord du haut, à l'écart de la légende et des bornes
    page.mouse.click(*edge)                                      # le bord de la boucle la sélectionne
    assert selected(page)[0] == ["n2"]
    page.mouse.click(*edge, button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI à partir de ce bloc…").click()
    page.locator(".dialog input").fill("Doubler")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Doubler » créé")).to_be_visible()
    expect(page.locator(".node")).to_have_count(3)
    expect_no_error(page)
    assert output(page) == ["[2, 4, 6]"]
    sub = saved_vi(srv, "Tableau", "Doubler")
    assert variables(sub) == {"entrée": ("in", "f64[]"), "sortie": ("out", "auto")}
    assert [n["type"] for n in sub["diagram"]["nodes"]] == ["for", "var", "var"]
    assert [(t["kind"], t.get("mode")) for t in sub["diagram"]["nodes"][0]["tunnels"]] == [("in", "index"), ("out", "index")]


def test_variable_lue_et_ecrite_dans_une_boucle(app):
    """Un compteur lu puis écrit à chaque tour : il reste dans le VI, où sa valeur passe d'un tour à
    l'autre. Le sous-VI en reçoit la valeur et la rend ; emporté avec la sélection, il repartirait de
    sa valeur initiale à chaque appel."""
    srv, page = app
    loop = struct("n1", "while", 100, 40, 400, 240, frames=[([
        rd("n2", "v1", 40, 40), const("n3", "f64", 1, 60, 80), node("n4", "num.add", 160, 40), wr("n5", "v1", 250, 50),
        node("n6", "cmp.ge", 160, 150), const("n7", "i32", 2, 80, 170),
    ], [
        wire(10, ("n2", "out"), ("n4", "x")), wire(11, ("n3", "out"), ("n4", "y")), wire(12, ("n4", "out"), ("n5", "in")),
        wire(13, ("n1", "i"), ("n6", "x")), wire(14, ("n7", "out"), ("n6", "y")), wire(15, ("n6", "out"), ("n1", "stop")),
    ])])
    nodes = [loop, rd("n8", "v1", 560, 100), show("n9", 680, 100)]
    wires = [wire(1, ("n8", "out"), ("n9", "x"))]
    prepared(srv, page, "Compteur", {"Main": (nodes, wires, [var("v1", "compteur", "f64", "local", 10)])})
    assert output(page) == ["13"]

    lasso(page, ["n2", "n3", "n4", "n5"])
    extract(page, "n4", "Incrémente")
    expect_no_error(page)
    assert output(page) == ["13"]
    save(page)
    sub = saved_vi(srv, "Compteur", "Incrémente")
    # Le sous-VI la reçoit et la rend sous le même nom : une entrée et sortie.
    assert variables(sub) == {"compteur": ("inout", "f64")}
    assert sub["format"] == 12
    assert sorted(n["props"]["access"] for n in sub["diagram"]["nodes"] if n["type"] == "var") == ["read", "write"]
    # Dans la boucle : une lecture du compteur devant l'appel, une écriture derrière, en face de la
    # broche de même nom, des deux côtés de l'appel.
    main = saved_vi(srv, "Compteur", "Main")
    assert main["variables"] == [var("v1", "compteur", "f64", "local", 10)]
    inside = main["diagram"]["nodes"][0]["frames"][0]
    assert sorted((n["type"], n.get("props", {}).get("access", "")) for n in inside["nodes"]) == [
        ("cmp.ge", ""), ("const.i32", ""), ("subvi", ""), ("var", "read"), ("var", "write")]
    call = next(n for n in inside["nodes"] if n["type"] == "subvi")
    pin = sub["variables"][0]["id"]
    assert sorted((w["from"][1] if w["from"][0] == call["id"] else w["to"][1], w["from"][0] == call["id"]) for w in inside["wires"]
                  if call["id"] in (w["from"][0], w["to"][0])) == [(pin, False), (pin, True)]
    accesses = {n["props"]["access"]: n for n in inside["nodes"] if n["type"] == "var"}
    assert accesses["read"]["y"] == accesses["write"]["y"]


def test_variables_qui_partent_qui_entrent_et_qui_sortent(app):
    """Au niveau du VI. « brouillon », que seule la sélection touche, part avec elle. « résultat », écrite à
    coup sûr, devient une sortie. « seuil », lue aussi ailleurs, une entrée. « état », écrite dans un seul
    cas d'une condition, entre et ressort : le cas qui ne l'écrit pas doit lui laisser sa valeur. La
    globale « gain » se lit du sous-VI comme d'ici."""
    srv, page = app
    case = struct("n9", "case", 240, 170, 200, 100, frames=[
        ([const("n11", "i32", 1, 30, 40), wr("n12", "v4", 100, 40)], [wire(20, ("n11", "out"), ("n12", "in"))]),
        ([], []),
    ])
    nodes = [
        const("n1", "f64", 5, 40, 40), wr("n2", "v1", 120, 40),
        rd("n3", "v1", 240, 40), rd("n4", "g1", 240, 80), node("n5", "num.mul", 370, 40),
        rd("n6", "v3", 370, 110), node("n7", "num.add", 480, 60), wr("n8", "v2", 580, 70),
        case, const("n10", "bool", False, 150, 210),
        rd("n13", "v3", 760, 40), show("n14", 860, 40), rd("n15", "v4", 760, 140), show("n16", 860, 140),
    ]
    wires = [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n5", "x")), wire(3, ("n4", "out"), ("n5", "y")),
        wire(4, ("n5", "out"), ("n7", "x")), wire(5, ("n6", "out"), ("n7", "y")), wire(6, ("n7", "out"), ("n8", "in")),
        wire(7, ("n10", "out"), ("n9", "sel")), wire(8, ("n13", "out"), ("n14", "x")), wire(9, ("n15", "out"), ("n16", "x")),
    ]
    declared = [var("v1", "brouillon"), var("v2", "résultat", "auto", "out"), var("v3", "seuil", "f64", "local", 3),
                var("v4", "état", "i32", "local", 7)]
    prepared(srv, page, "Portées", {"Main": (nodes, wires, declared)}, globals=[{"id": "g1", "name": "gain", "type": "f64", "default": 4}])
    before = output(page)
    assert before == ["3", "7", "résultat = 23"]            # 5 × 4 + 3 ; « état » n'a pas bougé

    lasso(page, ["n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8", "n9", "n10"])
    extract(page, "n5", "Traitement")
    expect_no_error(page)
    assert output(page) == before
    save(page)
    sub = saved_vi(srv, "Portées", "Traitement")
    assert variables(sub) == {
        "brouillon": ("local", "auto"), "résultat": ("out", "auto"), "seuil": ("in", "f64"), "état": ("inout", "i32"),
    }
    assert any(n["type"] == "var" and n["props"]["var"] == "g1" for n in sub["diagram"]["nodes"])
    main = saved_vi(srv, "Portées", "Main")
    assert sorted(v["name"] for v in main["variables"]) == ["résultat", "seuil", "état"]      # « brouillon » est parti
    names = {v["id"]: v["name"] for v in main["variables"]}
    accesses = sorted((names[n["props"]["var"]], n["props"]["access"]) for n in main["diagram"]["nodes"] if n["type"] == "var")
    assert accesses == [("résultat", "write"), ("seuil", "read"), ("seuil", "read"), ("état", "read"), ("état", "read"), ("état", "write")]
    assert sum(n["type"] == "subvi" for n in main["diagram"]["nodes"]) == 1


def test_ce_qui_ne_peut_pas_devenir_un_sous_vi(app):
    """Un type que l'analyse n'a pas pu établir, un commentaire seul : rien n'est créé, et on dit pourquoi."""
    srv, page = app
    nodes = [rd("n1", "v1", 60, 60), node("n2", "num.add", 200, 50), const("n3", "f64", 1, 100, 110), show("n4", 320, 60),
             node("n5", "comment", 60, 200, text="à reprendre")]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n4", "x"))]
    prepared(srv, page, "Refus", {"Main": (nodes, wires, [var("v1", "jamais écrite")])})

    block(page, "n2").click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_contain_text("n'est pas encore connu")
    expect(page.locator(".dialog")).to_have_count(0)
    block(page, "n5").click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error", has_text="Sélectionnez au moins un bloc")).to_be_visible()
    expect(page.locator(".node")).to_have_count(5)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert sorted(f for f in os.listdir(os.path.join(srv.workspace, "Refus")) if f.endswith(".vi.json")) == ["Main.vi.json"]


def pick(page, ids):
    """Sélectionne des blocs un à un : un clic, puis Maj+clic sur les suivants."""
    block(page, ids[0]).click()
    page.keyboard.down("Shift")
    for nid in ids[1:]:
        block(page, nid).click()
    page.keyboard.up("Shift")
    assert selected(page)[0] == sorted(ids)


def test_bloc_reste_dehors_entre_deux_blocs_de_la_selection(app):
    """Carré → Racine carrée → Inverse : sans la racine, la sélection lui donnerait une valeur et en
    recevrait une de lui. Réduite à un appel, ce serait une boucle de câblage : elle est refusée."""
    srv, page = app
    nodes = [const("n1", "f64", 4, 40, 60), node("n2", "num.square", 140, 50), node("n3", "num.sqrt", 260, 50),
             node("n4", "num.inv", 380, 50), show("n5", 500, 50)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n3", "out"), ("n4", "x")),
             wire(4, ("n4", "out"), ("n5", "x"))]
    prepared(srv, page, "Entre", {"Main": (nodes, wires)})
    assert output(page) == ["0.25"]

    pick(page, ["n2", "n4"])
    block(page, "n4").click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_contain_text("« Racine carrée » reçoit une valeur de la sélection et lui en renvoie une")
    expect(page.locator(".dialog")).to_have_count(0)
    expect(page.locator(".node")).to_have_count(5)
    # Avec la racine, les trois blocs se suivent : plus rien ne s'y oppose.
    pick(page, ["n2", "n3", "n4"])
    extract(page, "n3", "Chaîne")
    expect_no_error(page)
    assert output(page) == ["0.25"]


def test_ordre_d_execution_qui_change_est_signale(app):
    """Trois affichages sans fil entre eux s'exécutent de gauche à droite : a, b, c. Le premier et le
    dernier réunis dans un sous-VI s'exécutent ensemble, et « b » passe après eux. L'éditeur le dit, et
    montre les repères d'ordre. Une constante qui se trouve au milieu, elle, ne change rien."""
    srv, page = app
    nodes = [const("n1", "string", "a", 40, 40), show("n2", 130, 40), const("n3", "string", "b", 250, 120), show("n4", 340, 120),
             const("n5", "string", "c", 460, 200), show("n6", 550, 200)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x")), wire(3, ("n5", "out"), ("n6", "x"))]
    prepared(srv, page, "Ordre", {"Main": (nodes, wires)})
    assert output(page) == ["a", "b", "c"]

    # « b » et sa constante, à eux deux : la constante « c », qui s'exécute plus tard, n'y change rien.
    pick(page, ["n4"])
    extract(page, "n4", "Milieu")
    expect(page.locator(".toast.warning")).to_have_count(0)
    assert output(page) == ["a", "b", "c"]
    page.keyboard.press("Control+z")
    expect(page.locator(".node.k-subvi")).to_have_count(0)

    pick(page, ["n1", "n2", "n5", "n6"])
    block(page, "n2").click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Bouts")
    page.locator(".dialog button[type=submit]").click()
    told = page.locator(".toast.warning")
    expect(told).to_contain_text("Sous-VI « Bouts » créé, mais l'ordre d'exécution a changé.")
    expect(told).to_contain_text("« Afficher » s'exécutait avant « Afficher », qui est maintenant dans « Bouts »")
    expect(page.locator("#canvas g.order").first).to_be_visible()         # les repères d'ordre se sont affichés
    # Le message passe ; la console le garde, jusqu'à la compilation suivante.
    page.locator('button[data-tab="console"]').click()
    expect(page.locator("#console-out")).to_contain_text("Sous-VI « Bouts » créé, mais l'ordre d'exécution a changé.")
    assert output(page) == ["a", "c", "b"]
    # Annuler rend le diagramme, et son ordre.
    page.locator("#canvas").click(position={"x": 700, "y": 420})
    page.keyboard.press("Control+z")
    expect(page.locator(".node")).to_have_count(6)
    assert output(page) == ["a", "b", "c"]


def test_les_sorties_du_vi_gardent_leur_ordre(app):
    """Les sorties d'un VI se rangent de haut en bas, d'après la place de leurs accès. L'appel se pose
    en haut de la feuille, là où était le premier bloc de la sélection : alignée sur lui, l'écriture
    de « bas » passerait au-dessus de celle de « haut ». Elle reprend donc la hauteur de l'écriture
    qu'elle remplace, et le programme affiche toujours « haut » avant « bas »."""
    srv, page = app
    nodes = [const("n1", "i32", 2, 40, 40), node("n2", "num.inc", 140, 200), wr("n3", "v2", 260, 200),
             const("n4", "i32", 1, 300, 120), wr("n5", "v1", 400, 120)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "in")), wire(3, ("n4", "out"), ("n5", "in"))]
    prepared(srv, page, "Rangs", {"Main": (nodes, wires, [var("v1", "haut", "i32", "out"), var("v2", "bas", "i32", "out")])})
    assert output(page) == ["haut = 1", "bas = 3"]

    pick(page, ["n1", "n2", "n3"])
    extract(page, "n2", "Calcul")
    expect(page.locator(".toast.warning")).to_have_count(0)
    expect_no_error(page)
    assert output(page) == ["haut = 1", "bas = 3"]
    main = saved_vi(srv, "Rangs", "Main")
    call = next(n for n in main["diagram"]["nodes"] if n["type"] == "subvi")
    after = next(n for n in main["diagram"]["nodes"] if n["type"] == "var" and n["props"]["var"] == "v2")
    assert (call["x"], call["y"]) == (40, 40)                    # à la place du premier bloc exécuté
    assert after["y"] == 200 and after["x"] > call["x"]          # à la hauteur de l'écriture d'origine


def test_ordre_des_sorties_qui_change_est_signale(app):
    """Deux écritures à la même hauteur : la plus à gauche donne la première sortie. Celle que la
    sélection emporte revient à gauche de l'autre, quoi qu'on fasse : l'éditeur le dit."""
    srv, page = app
    nodes = [const("n1", "i32", 5, 40, 40), wr("n2", "v1", 360, 100),
             const("n3", "i32", 7, 150, 170), wr("n4", "v2", 240, 100)]
    wires = [wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n4", "in"))]
    prepared(srv, page, "Cote", {"Main": (nodes, wires, [var("v1", "gauche", "i32", "out"), var("v2", "droite", "i32", "out")])})
    assert output(page) == ["droite = 7", "gauche = 5"]

    pick(page, ["n1", "n2"])
    extract(page, "n1", "Cinq")
    told = page.locator(".toast.warning")
    expect(told).to_contain_text("Sous-VI « Cinq » créé, mais les sorties de « Main » ne sont plus dans le même ordre")
    expect_no_error(page)
    assert output(page) == ["gauche = 5", "droite = 7"]


def test_erreur_levee_dans_le_sous_vi_et_variable_deja_ecrite(app):
    """Dans « Essayer », une variable est écrite puis une erreur est levée : après la gestion d'erreur, la
    variable a sa nouvelle valeur. Devenus un sous-VI, les mêmes blocs rendraient cette valeur à la
    fin de l'appel, que l'erreur interrompt : elle ne ressort pas. L'éditeur le dit à la création."""
    srv, page = app
    body = ([const("n2", "i32", 5, 30, 40), wr("n3", "v1", 140, 40),
             const("n4", "i32", 7, 30, 100), const("n5", "string", "panne", 30, 140), node("n6", "err.raise", 260, 100)],
            [wire(1, ("n2", "out"), ("n3", "in")), wire(2, ("n4", "out"), ("n6", "code")), wire(3, ("n5", "out"), ("n6", "message"))])
    caught = ([const("n7", "string", "attrapée", 30, 40), show("n8", 200, 40)], [wire(4, ("n7", "out"), ("n8", "x"))])
    nodes = [struct("n1", "try", 40, 40, 480, 220, frames=[body, caught, ([], [])]), rd("n9", "v1", 600, 60), show("n10", 720, 60)]
    wires = [wire(5, ("n9", "out"), ("n10", "x"))]
    prepared(srv, page, "Panne", {"Main": (nodes, wires, [var("v1", "étape", "i32")])})
    assert output(page) == ["attrapée", "5"]

    pick(page, ["n2", "n3", "n4", "n5", "n6"])
    extract(page, "n6", "Risque")
    told = page.locator(".toast.warning")
    expect(told).to_contain_text("Sous-VI « Risque » créé, mais une erreur n'y aura plus le même effet.")
    expect(told).to_contain_text("ce qu'il aura déjà écrit dans « étape » ne ressortira pas")
    expect_no_error(page)
    assert output(page) == ["attrapée", "0"]
    # Sans gestion d'erreur autour, rien ne permet de voir la différence : pas de remarque.
    nodes = [const("n2", "i32", 5, 40, 40), wr("n3", "v1", 150, 40), const("n4", "i32", 7, 40, 100),
             const("n5", "string", "panne", 40, 140), node("n6", "err.raise", 270, 100)]
    prepared(srv, page, "Panne2", {"Main": (nodes, body[1], [var("v1", "étape", "i32")])})
    pick(page, ["n2", "n3", "n4", "n5", "n6"])
    extract(page, "n6", "Risque")
    expect(page.locator(".toast.warning")).to_have_count(0)
