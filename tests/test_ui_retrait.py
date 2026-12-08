"""Retirer une structure en gardant son contenu (Playwright + Chromium) : le contenu reste à sa
place sur la feuille et les fils qui passaient par les bords sont refaits en direct.

    python3 -m pytest tests/test_ui_retrait.py
"""
from playwright.sync_api import expect

from test_ui import app, box_of, browser, center, choose, new_project, pin, place, run, saved_vi, wire, wrap_in  # noqa: F401
from test_ui_structures import border, drag, expect_no_error, save, selected, set_value, spot
from test_ui_execution import frame_menu, links, program_lines, put, shown_frame


# --- aides ------------------------------------------------------------------------------------

def where(page, node):
    """Coin haut gauche d'un bloc sur la page, arrondi."""
    box = box_of(page.locator(f'.node[data-id="{node}"]'))
    return round(box["x"]), round(box["y"])


def unwrap(page, node, label):
    """Clic droit sur le bord bas de la structure (aucune borne n'y loge en son milieu), puis l'entrée
    « Retirer …, garder … »."""
    frame_menu(page, node, 0, label)


def ids(diagram):
    return sorted(n["id"] for n in diagram["nodes"])


def undo(page):
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    page.wait_for_timeout(80)


# --- tests ------------------------------------------------------------------------------------

def test_retirer_une_boucle_garde_son_contenu(app):
    """Une boucle While traversée par deux tunnels : retirée, ses blocs restent où ils étaient et se
    relient directement à ce qui se trouvait de l'autre côté des tunnels."""
    srv, page = app
    new_project(page, "Retrait")
    place(page, "Boucle While", 300, 120)             # n1
    place(page, "Constante numérique", 150, 160)      # n2, dehors
    place(page, "Multiplier", 400, 160)               # n3, dedans
    place(page, "Sortie du VI", 650, 180)             # n4, dehors
    place(page, "Constante booléenne", 420, 230)      # n5, dedans
    set_value(page, "n2", "3")
    page.locator('.node[data-id="n5"]').dblclick()
    expect(page.locator('.node[data-id="n5"] .nt-value')).to_have_text("VRAI")
    wire(page, ("n2", "out"), ("n3", "x"))
    wire(page, ("n2", "out"), ("n3", "y"))
    wire(page, ("n3", "out"), ("n4", "in"))
    drag(page, spot(page, "n5", "out"), spot(page, "n1", "stop", "inner"))
    expect_no_error(page)
    assert "Sortie = 9" in run(page)
    places = {n: where(page, n) for n in ("n2", "n3", "n4", "n5")}

    # Le menu de la structure distingue les deux suppressions.
    page.mouse.click(*border(page, "n1"), button="right")
    labels = page.locator(".menu-item").all_inner_texts()
    assert "Retirer la boucle, garder son contenu" in labels
    assert any(text.startswith("Supprimer avec son contenu") for text in labels)
    page.locator(".menu-item", has_text="Retirer la boucle, garder son contenu").click()

    expect(page.locator('.node[data-id="n1"]')).to_have_count(0)
    expect(page.locator(".term.tunnel")).to_have_count(0)
    assert {n: where(page, n) for n in places} == places           # rien n'a bougé sur la feuille
    assert selected(page) == (["n3", "n5"], [])                     # ce qui vient de sortir est sélectionné
    # Le fil de la condition d'arrêt n'a plus d'objet : l'éditeur le dit.
    expect(page.locator(".toast.info")).to_contain_text("Un fil relié aux bornes de la structure a été supprimé avec elle.")
    expect_no_error(page)
    assert "Sortie = 9" in run(page)

    vi = saved_vi(srv, "Retrait", "Main")
    assert ids(vi["diagram"]) == ["n2", "n3", "n4", "n5"]
    assert sorted(links(vi["diagram"])) == [(("n2", "out"), ("n3", "x")), (("n2", "out"), ("n3", "y")), (("n3", "out"), ("n4", "in"))]

    # Une seule annulation rend la boucle, ses tunnels et ses fils.
    undo(page)
    expect(page.locator('.node[data-id="n1"] .node')).to_have_count(2)
    expect(page.locator(".term.tunnel")).to_have_count(2)
    expect(page.locator(".wire")).to_have_count(6)
    assert "Sortie = 9" in run(page)


def test_retirer_une_boucle_for_et_son_registre(app):
    """Registre à décalage : ce qui lisait la valeur précédente lit la valeur de départ, et ce qui
    lisait la valeur finale lit ce que la boucle y écrivait. Les bornes N et i disparaissent."""
    srv, page = app
    new_project(page, "Registre")
    place(page, "Boucle For", 300, 120)               # n1
    place(page, "Constante entière", 150, 150)        # n2, dehors : N
    place(page, "Incrémenter", 360, 200)              # n3, dedans
    place(page, "Additionner", 440, 160)              # n4, dedans
    place(page, "Sortie du VI", 640, 180)             # n5, dehors
    place(page, "Constante entière", 150, 220)        # n6, dehors : valeur de départ
    set_value(page, "n2", "5")
    set_value(page, "n6", "100")
    drag(page, spot(page, "n2", "out"), spot(page, "n1", "n"))
    drag(page, spot(page, "n1", "i", "inner"), spot(page, "n3", "x"))
    wire(page, ("n3", "out"), ("n4", "y"))
    page.mouse.click(*border(page, "n1"), button="right")
    page.locator(".menu-item", has_text="Ajouter un registre à décalage").click()
    drag(page, spot(page, "n6", "out"), spot(page, "n1", "t1", "outer", "in"))       # valeur de départ
    drag(page, spot(page, "n1", "t1", "inner", "out"), spot(page, "n4", "x"))
    drag(page, spot(page, "n4", "out"), spot(page, "n1", "t1", "inner", "in"))
    drag(page, spot(page, "n1", "t1", "outer", "out"), spot(page, "n5", "in"))
    expect_no_error(page)
    assert "Sortie = 115" in run(page)                # 100 + 1 + 2 + 3 + 4 + 5

    unwrap(page, "n1", "Retirer la boucle, garder son contenu")
    expect(page.locator(".node.k-structure")).to_have_count(0)
    expect(page.locator(".toast.info")).to_contain_text("2 fils reliés aux bornes de la structure ont été supprimés avec elle.")
    save(page)
    vi = saved_vi(srv, "Registre", "Main")
    assert ids(vi["diagram"]) == ["n2", "n3", "n4", "n5", "n6"]
    assert sorted(links(vi["diagram"])) == [(("n3", "out"), ("n4", "y")), (("n4", "out"), ("n5", "in")), (("n6", "out"), ("n4", "x"))]

    # L'entrée que lisait la borne i attend un fil : la constante qui donnait N fait l'affaire.
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("n'est pas câblée")
    wire(page, ("n2", "out"), ("n3", "x"))
    expect_no_error(page)
    assert "Sortie = 106" in run(page)                # 100 + (5 + 1)

    # Un registre que rien n'écrit rend sa valeur de départ : dehors, le lecteur la reçoit en direct.
    undo(page)                                        # le fil n2 -> n3
    undo(page)                                        # le retrait
    expect(page.locator(".node.k-structure")).to_have_count(1)
    drag(page, spot(page, "n1", "t1", "inner", "in"), [box_of(page.locator("#canvas"))["x"] + 420, box_of(page.locator("#canvas"))["y"] + 320])
    unwrap(page, "n1", "Retirer la boucle, garder son contenu")
    save(page)
    vi = saved_vi(srv, "Registre", "Main")
    assert (("n6", "out"), ("n5", "in")) in links(vi["diagram"]) and (("n6", "out"), ("n4", "x")) in links(vi["diagram"])


def test_retirer_une_condition_garde_le_cas_affiche(app):
    """Une condition ne garde que le cas affiché ; l'éditeur prévient avant de supprimer les autres."""
    srv, page = app
    new_project(page, "Cas")
    place(page, "Condition", 300, 120)                # n1
    place(page, "Entrée du VI", 120, 150, "actif")    # n2
    page.locator('#inspector [data-key="dataType"]').select_option("bool")
    drag(page, spot(page, "n2", "out"), spot(page, "n1", "sel"))
    place(page, "Constante chaîne", 360, 190)         # n3, cas Vrai
    set_value(page, "n3", "oui")
    place(page, "Sortie du VI", 660, 190)             # n4, dehors
    wire(page, ("n3", "out"), ("n4", "in"))
    page.locator('.node[data-id="n1"] .frame-switch').click()
    expect(shown_frame(page, "n1")).to_have_text("Faux")
    place(page, "Constante chaîne", 360, 190)         # n5, cas Faux
    set_value(page, "n5", "non")
    drag(page, spot(page, "n5", "out"), spot(page, "n1", "t1", "inner"))
    expect_no_error(page)
    assert "Sortie = non" in run(page)

    # L'autre cas n'est pas vide : confirmation. Annuler ne change rien.
    unwrap(page, "n1", "Retirer la condition, garder ce cas")
    expect(page.locator(".dialog h3")).to_have_text("Retirer la condition ?")
    expect(page.locator(".dialog .dialog-text")).to_contain_text("Seul le cas affiché (« Faux ») est conservé : le contenu des autres cas sera supprimé.")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator(".node.k-structure")).to_have_count(1)

    unwrap(page, "n1", "Retirer la condition, garder ce cas")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".node.k-structure")).to_have_count(0)
    expect(page.locator(".toast.info")).to_contain_text("Un fil relié aux bornes de la structure")     # celui du sélecteur
    expect_no_error(page)
    page.locator(".field.args").fill("--actif=true")
    assert "Sortie = non" in run(page)                # le cas Vrai n'existe plus
    vi = saved_vi(srv, "Cas", "Main")
    assert ids(vi["diagram"]) == ["n2", "n4", "n5"]
    assert links(vi["diagram"]) == [(("n5", "out"), ("n4", "in"))]

    # Un cas vide à côté : pas de question.
    undo(page)
    page.locator('.node[data-id="n1"] .frame-switch').click()
    expect(shown_frame(page, "n1")).to_have_text("Vrai")
    page.locator('.node[data-id="n3"]').click()
    page.keyboard.press("Delete")
    page.locator('.node[data-id="n1"] .frame-switch').click()
    unwrap(page, "n1", "Retirer la condition, garder ce cas")
    expect(page.locator(".dialog")).to_have_count(0)
    expect(page.locator(".node.k-structure")).to_have_count(0)


def test_retirer_une_sequence_garde_tous_ses_cadres(app):
    """Une séquence garde le contenu de tous ses cadres. Empilée, elle est d'abord mise à plat : les
    blocs de deux cadres ne se retrouvent pas l'un sur l'autre. Un passage devient un fil direct."""
    srv, page = app
    new_project(page, "Pile")
    place(page, "Séquence", 140, 100)                           # n1, à plat, deux cadres
    put(page, "Constante entière", "n1", 0, 30, 60)             # n2, cadre 1
    set_value(page, "n2", "41")
    put(page, "Incrémenter", "n1", 1, 30, 60)                   # n3, cadre 2
    wire(page, ("n2", "out"), ("n3", "x"))                      # par un passage
    place(page, "Sortie du VI", 640, 160)                       # n4, dehors
    wire(page, ("n3", "out"), ("n4", "in"))                     # par un tunnel de sortie
    expect_no_error(page)
    assert "Sortie = 42" in run(page)

    frame_menu(page, "n1", 0, "Présenter empilée")
    expect(shown_frame(page, "n1")).to_have_text("1 / 2")
    expect(page.locator('.node[data-id="n3"]')).to_have_count(0)                     # le cadre 2 est masqué
    unwrap(page, "n1", "Retirer la séquence, garder son contenu")
    expect(page.locator(".dialog")).to_have_count(0)                                 # rien n'est supprimé : pas de question
    expect(page.locator(".node.k-structure")).to_have_count(0)
    expect(page.locator(".toast")).to_have_count(0)                                  # aucun fil perdu
    a = box_of(page.locator('.node[data-id="n2"]'))
    b = box_of(page.locator('.node[data-id="n3"]'))
    assert b["x"] >= a["x"] + a["width"]                                             # côte à côte, pas superposés
    expect_no_error(page)
    assert "Sortie = 42" in run(page)
    vi = saved_vi(srv, "Pile", "Main")
    assert ids(vi["diagram"]) == ["n2", "n3", "n4"]
    assert sorted(links(vi["diagram"])) == [(("n2", "out"), ("n3", "x")), (("n3", "out"), ("n4", "in"))]


def test_entourer_puis_retirer_rend_le_diagramme_de_depart(app):
    """Placer un bloc dans une boucle, puis cette boucle dans une autre, puis retirer les deux :
    les fils reviennent tels qu'ils étaient. La boucle du dedans se retire dans le cadre de l'autre."""
    srv, page = app
    new_project(page, "AllerRetour")
    place(page, "Constante numérique", 150, 150)      # n1
    place(page, "Multiplier", 330, 150)               # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    wire(page, ("n1", "out"), ("n2", "y"))
    pin(page, "n2", "out").click(button="right")
    choose(page, "Créer une sortie du VI")            # n3
    set_value(page, "n1", "3")
    expect_no_error(page)
    assert "x × y = 9" in run(page)
    start = sorted(links(saved_vi(srv, "AllerRetour", "Main")["diagram"]))
    at_start = where(page, "n2")

    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une gestion d'erreur")  # n4
    page.mouse.click(*border(page, "n4"), button="right")
    wrap_in(page, "Une boucle cadencée")   # n5
    expect(page.locator('.node[data-id="n5"] .node[data-id="n4"] .node[data-id="n2"]')).to_have_count(1)
    expect(page.locator(".term.tunnel")).to_have_count(4)

    # La gestion d'erreur, dans le cadre de la boucle : ses blocs se relient aux tunnels de la boucle.
    unwrap(page, "n4", "Retirer la gestion d'erreur, garder ce cadre")
    expect(page.locator('.node[data-id="n5"] > g > g > .node[data-id="n2"]')).to_have_count(1)
    expect(page.locator(".term.tunnel")).to_have_count(2)
    save(page)
    loop = [n for n in saved_vi(srv, "AllerRetour", "Main")["diagram"]["nodes"] if n["id"] == "n5"][0]
    assert sorted(links(loop["frames"][0])) == [(("n2", "out"), ("n5", "t2")), (("n5", "t1"), ("n2", "x")), (("n5", "t1"), ("n2", "y"))]

    unwrap(page, "n5", "Retirer la boucle, garder son contenu")
    expect(page.locator(".node.k-structure")).to_have_count(0)
    expect(page.locator(".toast")).to_have_count(0)
    expect_no_error(page)
    assert "x × y = 9" in run(page)
    assert sorted(links(saved_vi(srv, "AllerRetour", "Main")["diagram"])) == start
    assert where(page, "n2") == at_start              # le bloc n'a pas quitté sa place (les structures ont écarté leurs voisins, pas lui)
