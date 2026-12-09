"""Tests des tableaux dans l'éditeur (Playwright + Chromium) : tunnels indexés, saisie des valeurs, fils épais.

    python3 -m pytest tests/test_ui_arrays.py
"""
from playwright.sync_api import expect

from test_arrays import table
from test_ui import app, browser, choose, new_project, open_vi, pin, place, run, saved_vi, wire  # noqa: F401
from test_ui_structures import drag, expect_no_error, save, set_value, spot


def inspector(page, key):
    return page.locator(f'#inspector [data-key="{key}"]')


def tunnel(page, node, direction, side="outer"):
    """Identifiant du tunnel d'une structure : direction « in » (bord gauche) ou « out » (bord droit)."""
    sel = f'.pin.{direction}[data-node="{node}"][data-side="{side}"]'
    ids = page.evaluate("(sel) => [...document.querySelectorAll(sel)].map((e) => e.dataset.pin).filter((p) => /^t\\d+$/.test(p))", sel)
    assert len(ids) == 1, ids
    return ids[0]


def loop_of(vi, node_id):
    return [n for n in vi["diagram"]["nodes"] if n["id"] == node_id][0]


def brackets(page, node):
    """Crochets dessinés autour du nom d'une variable : une paire par dimension de tableau."""
    return page.locator(f'.node[data-id="{node}"] > .brackets')


def variable_of(vi, node_id):
    """Variable à laquelle accède un nœud du diagramme du VI."""
    node = [n for n in vi["diagram"]["nodes"] if n["id"] == node_id][0]
    return [v for v in vi["variables"] if v["id"] == node["props"]["var"]][0]


def test_boucle_for_indexee_a_la_souris(app):
    """Carré de chaque mesure : les tunnels créés au passage du bord indexent d'eux-mêmes."""
    srv, page = app
    new_project(page, "Carres")
    place(page, "Entrée du VI", 140, 170, "mesures")  # n1
    inspector(page, "shape").select_option("1")
    expect(page.locator('.node[data-id="n1"]')).to_have_class("node k-var t-f64 arr selected read s-in")
    expect(brackets(page, "n1")).to_have_count(1)     # un tableau : son nom entre crochets
    inspector(page, "var-default").fill("1; 2,5; 4")  # la virgule décimale est acceptée
    inspector(page, "var-default").press("Enter")

    place(page, "Boucle For", 300, 120)               # n2
    place(page, "Multiplier", 400, 170)               # n3, dedans
    place(page, "Sortie du VI", 680, 180)             # n4, dehors

    # Un tableau câblé sur une entrée qui attend un nombre : le tunnel d'entrée indexe.
    wire(page, ("n1", "out"), ("n3", "x"))
    expect(page.locator(".term.tunnel.indexed")).to_have_count(1)
    t_in = tunnel(page, "n2", "in")
    drag(page, spot(page, "n2", t_in, "inner"), spot(page, "n3", "y"))
    # La sortie d'une boucle For indexe par défaut : la variable reçoit le tableau des résultats, et en prend le type.
    wire(page, ("n3", "out"), ("n4", "in"))
    expect(page.locator(".term.tunnel.indexed")).to_have_count(2)
    t_out = tunnel(page, "n2", "out")
    expect_no_error(page)                             # N reste libre : le tableau fixe le nombre d'itérations
    expect(page.locator('.node[data-id="n4"]')).to_have_class("node k-var t-f64 arr selected write s-out")
    expect(brackets(page, "n4")).to_have_count(1)
    # Dehors, des fils épais (tableaux) ; dedans, des fils fins (un élément à la fois).
    assert page.locator(".wire.arr").count() == 2 and page.locator(".wire:not(.arr)").count() == 3
    assert "Sortie = [1, 6.25, 16]" in run(page)

    vi = saved_vi(srv, "Carres", "Main")
    assert vi["format"] == 4
    loop = loop_of(vi, "n2")
    assert [(t["kind"], t.get("mode")) for t in loop["tunnels"]] == [("in", "index"), ("out", "index")]
    assert vi["variables"] == [
        {"id": "v1", "name": "mesures", "type": "f64[]", "scope": "in", "default": [1, 2.5, 4]},
        {"id": "v2", "name": "Sortie", "type": "auto", "scope": "out"},
    ]

    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("const double elem_n2_t1 = flrt::at(mesures, i_n2);")
    expect(page.locator("#pane-code .code")).to_contain_text("tunnel_n2_t2.push_back(mul_n3);")

    # Clic droit sur le tunnel de sortie : ne garder que la dernière valeur.
    page.mouse.click(*spot(page, "n2", t_out, "outer"), button="right")
    page.locator(".menu-item", has_text="Garder la dernière valeur").click()
    expect(page.locator(".term.tunnel.indexed")).to_have_count(1)
    expect(brackets(page, "n4")).to_have_count(0)     # la variable suit : ce n'est plus un tableau
    assert "Sortie = 16" in run(page)

    # L'inspecteur de la boucle offre le même réglage, tunnel par tunnel.
    page.locator('.node[data-id="n2"] > .legend').click()
    box = inspector(page, "index-" + t_out)
    expect(box).not_to_be_checked()
    box.check()
    expect(page.locator(".term.tunnel.indexed")).to_have_count(2)
    expect(inspector(page, "index-" + t_in)).to_be_checked()

    # Sans indexation en entrée, le tableau entier arrive sur la multiplication et plus rien ne fixe
    # le nombre d'itérations : deux erreurs, annulables d'un geste.
    page.mouse.click(*spot(page, "n2", t_in, "outer"), button="right")
    page.locator(".menu-item", has_text="Passer le tableau entier").click()
    expect(page.locator(".term.tunnel.indexed")).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg")).to_have_count(3)
    messages = " ".join(page.locator(".diag.error .diag-msg").all_inner_texts())
    assert "Le nombre d'itérations (N) de la boucle For n'est pas câblé." in messages
    assert "attendu numérique, reçu tableau de flottants (DBL)" in messages
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    expect(page.locator(".term.tunnel.indexed")).to_have_count(2)
    expect_no_error(page)


def test_choix_de_l_indexation_selon_les_types(app):
    """Le tunnel créé par un nouveau fil indexe ou non selon ce que la destination attend."""
    srv, page = app
    new_project(page, "Choix")
    place(page, "Constante tableau", 120, 150)        # n1
    set_value(page, "n1", "1 2 3")                    # l'espace sépare aussi les valeurs
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("[1; 2; 3]")
    place(page, "Boucle For", 300, 100)               # n2
    place(page, "Somme des éléments", 380, 150)       # n3, dedans : attend un tableau
    place(page, "Incrémenter", 400, 210)              # n4, dedans : attend un nombre

    wire(page, ("n1", "out"), ("n3", "a"))            # le tableau entre entier
    expect(page.locator(".term.tunnel")).to_have_count(1)
    expect(page.locator(".term.tunnel.indexed")).to_have_count(0)
    wire(page, ("n1", "out"), ("n4", "x"))            # même source, autre besoin : un second tunnel, indexé
    expect(page.locator(".term.tunnel")).to_have_count(2)
    expect(page.locator(".term.tunnel.indexed")).to_have_count(1)

    # Vers une entrée qui attend un nombre, la sortie d'une boucle For n'est pas réunie en tableau.
    place(page, "Racine carrée", 640, 140)            # n5, dehors
    wire(page, ("n3", "out"), ("n5", "x"))
    expect(page.locator(".term.tunnel.indexed")).to_have_count(1)
    # Vers une entrée qui attend un tableau, elle l'est.
    place(page, "Moyenne", 640, 220)                  # n6, dehors
    wire(page, ("n4", "out"), ("n6", "a"))
    expect(page.locator(".term.tunnel.indexed")).to_have_count(2)
    expect_no_error(page)

    pin(page, "n5", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n7
    pin(page, "n6", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n8
    out = run(page)
    assert "√x = 2.44948974278318" in out             # racine de 1 + 2 + 3
    assert "moyenne = 3" in out                       # moyenne de [2, 3, 4]

    # Boucle While : rien n'est indexé par défaut, sauf si la destination l'exige.
    place(page, "Boucle While", 300, 380)             # n9
    place(page, "Décrémenter", 400, 430)              # n10, dedans
    place(page, "Taille du tableau", 380, 480)        # n11, dedans
    wire(page, ("n1", "out"), ("n10", "x"))
    expect(page.locator('.node[data-id="n9"] > .term.tunnel.indexed')).to_have_count(1)
    wire(page, ("n1", "out"), ("n11", "a"))
    expect(page.locator('.node[data-id="n9"] > .term.tunnel')).to_have_count(2)
    expect(page.locator('.node[data-id="n9"] > .term.tunnel.indexed')).to_have_count(1)
    place(page, "Afficher", 660, 440)                 # n12, dehors : accepte tout
    wire(page, ("n10", "out"), ("n12", "x"))
    expect(page.locator('.node[data-id="n9"] > .term.tunnel.indexed')).to_have_count(1)   # dernière valeur

    save(page)
    vi = saved_vi(srv, "Choix", "Main")
    assert [t.get("mode") for t in loop_of(vi, "n2")["tunnels"]] == [None, "index", None, "index"]
    assert [(t["kind"], t.get("mode")) for t in loop_of(vi, "n9")["tunnels"]] == [("in", "index"), ("in", None), ("out", None)]


def test_constantes_tableau(app):
    srv, page = app
    new_project(page, "Constantes")
    place(page, "Constante tableau", 140, 120)        # n1
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("[ ]")
    set_value(page, "n1", "3; 1,5; 2")
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("[3; 1.5; 2]")
    set_value(page, "n1", "3; x")                     # saisie invalide : la valeur est conservée
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("[3; 1.5; 2]")

    place(page, "Trier", 330, 110)                    # n2
    wire(page, ("n1", "out"), ("n2", "a"))
    pin(page, "n2", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n3
    expect(page.locator(".wire.arr")).to_have_count(2)

    # Tableau de chaînes : une chaîne par ligne, validé par Ctrl+Entrée.
    place(page, "Constante tableau de chaînes", 140, 220)                            # n4
    page.locator('.node[data-id="n4"]').dblclick()
    page.locator("textarea.inline-edit").fill("alpha\nbêta gamma")
    page.keyboard.press("Control+Enter")
    expect(page.locator('.node[data-id="n4"] .nt-value')).to_have_text('["alpha"; "bêta gamma"]')
    pin(page, "n4", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n5

    # Tableau de booléens, saisi dans l'inspecteur.
    place(page, "Constante tableau de booléens", 140, 320)                           # n6
    inspector(page, "value").fill("V F vrai 0")
    inspector(page, "value").press("Enter")
    expect(page.locator('.node[data-id="n6"] .nt-value')).to_have_text("[V; F; V; F]")

    # Clic droit sur une entrée qui attend un tableau : la constante et la variable créées sont des tableaux.
    place(page, "Somme des éléments", 420, 400)       # n7
    pin(page, "n7", "a").click(button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()               # n8
    expect(page.locator('.node[data-id="n8"]')).to_have_class("node k-const t-f64 arr selected")
    set_value(page, "n8", "10; 20")
    place(page, "Taille du tableau", 420, 480)        # n9
    pin(page, "n9", "a").click(button="right")
    choose(page, "Créer une entrée du VI")                                           # n10
    expect(page.locator('.node[data-id="n10"]')).to_have_class("node k-var t-f64 arr selected read s-in")
    for node in ("n7", "n9"):
        pin(page, node, "out").click(button="right")
        choose(page, "Créer une sortie du VI")                                       # n11, n12
    expect_no_error(page)

    out = run(page)
    assert "tableau trié = [1.5, 2, 3]" in out and 'valeur = ["alpha", "bêta gamma"]' in out
    assert "somme = 30" in out and "taille = 0" in out

    vi = saved_vi(srv, "Constantes", "Main")
    props = {n["id"]: n.get("props", {}) for n in vi["diagram"]["nodes"]}
    assert props["n1"] == {"value": [3, 1.5, 2]} and props["n4"] == {"value": ["alpha", "bêta gamma"]}
    assert props["n6"] == {"value": [True, False, True, False]} and props["n8"] == {"value": [10, 20]}
    assert variable_of(vi, "n10") == {"id": "v3", "name": "tableau", "type": "f64[]", "scope": "in", "default": []}
    assert vi["format"] == 4


def test_tableau_a_deux_dimensions_dans_l_editeur(app):
    srv, page = app
    assert srv.post("/api/project/create", {"name": "Table"})[0] == 200
    nodes, wires = table()
    data = {"format": 3, "description": "", "diagram": {"nodes": nodes, "wires": wires}}
    assert srv.post("/api/vi/save", {"project": "Table", "vi": "Main", "data": data})[0] == 200
    page.reload()
    page.wait_for_selector(".tree-row.vi")
    open_vi(page, "Main", project="Table")
    expect_no_error(page)

    # Un trait double pour le tableau à deux dimensions, un fil épais pour chaque rangée.
    expect(page.locator(".wire.arr2 .core")).to_have_count(1)
    assert page.locator(".wire.arr:not(.arr2)").count() == 1
    expect(page.locator('.node[data-id="n6"]')).to_have_class("node k-var t-i32 arr arr2 write s-out")
    expect(brackets(page, "n6")).to_have_count(2)     # deux dimensions : deux paires de crochets
    assert "table = [[0, 0, 0], [0, 1, 2], [0, 2, 4]]" in run(page)

    # Une entrée à deux dimensions se saisit rangée par rangée.
    place(page, "Entrée du VI", 160, 420, "grille")
    inspector(page, "shape").select_option("2")
    inspector(page, "var-default").fill("1 2 3\n4; 5,5")
    inspector(page, "var-default").press("Tab")
    inspector(page, "dataType").select_option("i32")                                 # les valeurs sont converties
    save(page)
    vi = saved_vi(srv, "Table", "Main")
    grid = [v for v in vi["variables"] if v["name"] == "grille"][0]
    assert grid["type"] == "i32[][]" and grid["default"] == [[1, 2, 3], [4, 6]] and grid["scope"] == "in"
    # Revenir à une valeur simple remet la valeur initiale à zéro.
    page.locator('.node.k-var.read .nt-var', has_text="grille").click()
    inspector(page, "shape").select_option("0")
    expect(inspector(page, "var-default")).to_have_value("0")


def test_fil_tire_depuis_un_tunnel_d_entree(app):
    """Depuis la face intérieure d'un tunnel d'entrée vers l'extérieur de la boucle."""
    srv, page = app
    new_project(page, "Depuis")
    place(page, "Constante tableau", 100, 130)        # n1
    set_value(page, "n1", "1 2 3")
    place(page, "Boucle For", 260, 80)                # n2
    place(page, "Incrémenter", 360, 130)              # n3, dedans
    place(page, "Sortie du VI", 620, 100)             # n4
    place(page, "Racine carrée", 620, 190)            # n5
    wire(page, ("n1", "out"), ("n3", "x"))
    t_in = tunnel(page, "n2", "in")
    expect(page.locator(".term.tunnel.indexed")).to_have_count(1)

    # Tunnel indexé : dedans il donne un élément. Tiré dehors, l'élément ressort par un tunnel de
    # sortie : réuni en tableau vers une variable, dernière valeur vers une entrée numérique.
    drag(page, spot(page, "n2", t_in, "inner"), spot(page, "n4", "in"))
    expect(page.locator(".term.tunnel")).to_have_count(2)
    expect(page.locator(".term.tunnel.indexed")).to_have_count(2)
    drag(page, spot(page, "n2", t_in, "inner"), spot(page, "n5", "x"))
    expect(page.locator(".term.tunnel")).to_have_count(3)
    expect(page.locator(".term.tunnel.indexed")).to_have_count(2)
    pin(page, "n5", "out").click(button="right")
    choose(page, "Créer une sortie du VI")                                           # n6
    expect_no_error(page)
    out = run(page)
    assert "Sortie = [1, 2, 3]" in out and "√x = 1.73205080756888" in out

    # Tunnel ordinaire : la même valeur des deux côtés. Tiré vers une autre boucle, le fil se pose tel
    # qu'il est tiré : le tableau ressort de la boucle While par un tunnel de sortie, qui ne l'indexe
    # pas, et le tunnel créé sur l'autre boucle indexe puisque l'entrée visée attend un nombre.
    place(page, "Boucle While", 260, 290)             # n7
    place(page, "Taille du tableau", 330, 340)        # n8, dedans
    wire(page, ("n1", "out"), ("n8", "a"))
    w_in = tunnel(page, "n7", "in")
    expect(page.locator('.node[data-id="n7"] > .term.tunnel.indexed')).to_have_count(0)
    place(page, "Boucle For", 560, 270)               # n9
    place(page, "Décrémenter", 640, 320)              # n10, dedans
    drag(page, spot(page, "n7", w_in, "inner"), spot(page, "n10", "x"))
    expect(page.locator('.node[data-id="n9"] > .term.tunnel.indexed')).to_have_count(1)
    expect(page.locator('.node[data-id="n7"] > .term.tunnel')).to_have_count(2)        # le tableau traverse la boucle While
    expect(page.locator('.node[data-id="n7"] > .term.tunnel.indexed')).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Depuis", "Main")
    w_out = [t["id"] for t in [n for n in vi["diagram"]["nodes"] if n["id"] == "n7"][0]["tunnels"] if t["kind"] == "out"]
    assert [w["from"] for w in vi["diagram"]["wires"] if w["to"][0] == "n9"] == [["n7", w_out[0]]]
