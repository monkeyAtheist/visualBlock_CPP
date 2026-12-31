"""Synchronisation dans l'éditeur (0.33) : la famille de blocs, la section exclusive et sa borne de verrou,
la borne de jeton d'une tâche, les fils des références, « Obtenir » proposé sur une broche qui attend une
référence, le type des éléments d'une file d'attente.

    python3 -m pytest tests/test_ui_synchro.py
"""
import re

from playwright.sync_api import Error, expect

from test_ui import aide, app, browser, center, new_project, pin, place, run, saved_vi, wire, wrap_in  # noqa: F401
from test_ui_execution import program_lines, select_structure, structure
from test_ui_extraction import prepared
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import drag, expect_no_error, save, set_value, spot
from test_ui_time_errors import frame_of, types
from test_ui_variables import add_global, expect_globals, gfield, inspector, open_globals, saved_after, select
from test_core import node, wire as wire_
from test_variables import const, rd, var, wr
from test_synchro import compteur_exclusif, producteur_consommateur


def into_view(locator):
    """Fait défiler jusqu'à l'élément. Le diagramme se redessine un instant après chaque changement, quand la
    vérification a répondu : si l'élément est remplacé pendant le défilement, on recommence avec le nouveau."""
    for _ in range(20):
        try:
            locator.scroll_into_view_if_needed(timeout=3000)
            return
        except Error as e:
            if "not attached" not in str(e) and "not stable" not in str(e) and "Timeout" not in str(e):
                raise
            locator.page.wait_for_timeout(100)
    locator.scroll_into_view_if_needed()


def test_la_famille_synchronisation(app):
    """Une tuile à elle dans le menu de pose, ses sous-groupes ; la recherche trouve un verrou par « mutex »."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    names = pose.locator(".pose-tile-name").all_inner_texts()
    assert names.index("Synchronisation") == names.index("Temps") + 1
    tile(page, "Synchronisation").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Synchronisation")
    expect(plate(page).locator(".pose-head")).to_have_text(["Files d'attente", "Notificateurs", "Verrous", "Verrous lecteurs-écrivain", "Sémaphores",
                                                            "Barrières", "Compteurs atomiques", "Arrêt des tâches"])
    expect(plate(page).locator(".pose-count")).to_have_text("37")
    page.keyboard.press("Escape")
    # L'aide a une rubrique à elle.
    page.locator("#btn-help").click()   # l'aide, une fenêtre à sujets (0.44)
    page.locator('.help-topic[data-topic="synchro"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text("Synchronisation")
    expect(page.locator(".help-window")).to_contain_text("« Obtenir… » pose le bloc qui crée l'objet")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    page.locator("#palette-search").fill("mutex")
    expect(page.locator(".pal-item", has_text=re.compile(r"Obtenir un verrou$"))).to_have_count(1)
    page.locator("#palette-search").fill("section critique")
    expect(page.locator(".pal-item", has_text="Section exclusive")).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_obtenir_depuis_une_broche(app):
    """Sur la broche « file d'attente » de « Retirer de la file », le menu propose de l'obtenir : le bloc se
    pose et se câble. Le fil d'une référence est un trait double fin, à la couleur de son type."""
    srv, page = app
    new_project(page, "Files")
    place(page, "Retirer de la file", 420, 160)                 # n1
    pin(page, "n1", "queue").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    page.locator(".menu-item", has_text="Obtenir une file d'attente").click()   # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    place(page, "Constante numérique", 120, 120)                # n3 : le type des éléments
    into_view(pin(page, "n2", "element"))
    wire(page, ("n3", "out"), ("n2", "element"))
    expect_no_error(page)
    wire_el = page.locator(".wire.t-queue")
    expect(wire_el).to_have_count(1)
    expect(wire_el).to_have_class(re.compile(r"\bref\b"))
    expect(wire_el.locator(".core")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Files", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["const.f64", "sync.queue_obtain", "sync.queue_take"]
    assert vi["format"] == 19 or vi["format"] < 20     # des blocs, pas de section ni de variable de référence

    # La broche du bloc qui la retire dit ce qu'elle porte.
    tip = page.locator('.pin[data-node="n1"][data-pin="queue"] title').text_content()
    assert tip == "file d'attente : file d'attente de flottants (DBL)", tip


def test_section_exclusive_a_la_souris(app):
    """« Placer dans › Une section exclusive » : un second bord, la borne de verrou en haut à gauche ; ses
    propriétés disent sous quel verrou elle s'exécute. Un verrou câblé sur la borne change ce qu'elles disent."""
    srv, page = app
    new_project(page, "Section")
    place(page, "Constante entière", 60, 120)                    # n1
    set_value(page, "n1", "3")
    place(page, "Afficher", 240, 110)                            # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une section exclusive")                       # n3
    expect(page.locator('.node[data-id="n3"].s-exclusive')).to_have_count(1)
    expect(page.locator('.node[data-id="n3"] > .exclusive-rim')).to_have_count(1)
    expect(page.locator('.node[data-id="n3"] .term.lock')).to_have_count(1)
    expect(page.locator('.node[data-id="n3"] > .legend .nt-legend').first).to_have_text("Section exclusive")
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Section", "Main")
    assert vi["format"] == 20
    assert types(frame_of(vi, "n3", 0)) == ["console.print"]
    assert program_lines(run(page)) == ["3"]

    select_structure(page, "n3")
    inspector = page.locator("#inspector")
    aide(page, "synchro", "Gardez-la courte")   # ce qu'elle garantit, dans l'aide (0.44)
    expect(page.locator('#inspector [data-key="exclusive-lock"]')).to_contain_text("Sous le verrou des variables partagées")

    # Un verrou sur sa borne : obtenu depuis le menu de la borne.
    page.mouse.click(*spot(page, "n3", "lock"), button="right")
    page.get_by_role("menuitem", name="Obtenir un verrou", exact=True).click()       # n4
    expect(page.locator('.node[data-id="n4"]')).to_have_count(1)
    expect_no_error(page)
    expect(page.locator(".wire.t-mutex")).to_have_count(1)
    page.wait_for_timeout(300)                                   # le diagramme redessiné après la vérification
    select_structure(page, "n3")
    expect(page.locator("#inspector .insp-title")).to_have_text("Section exclusive")
    expect(page.locator('#inspector [data-key="exclusive-lock"]')).to_contain_text("Sous le verrou câblé sur sa borne")
    assert program_lines(run(page)) == ["3"]

    # Le menu de la structure la retire en gardant son contenu.
    page.locator('.node[data-id="n3"] > .legend .nt-legend').first.click(button="right")
    expect(page.locator(".menu-item", has_text="Retirer la section exclusive, garder son contenu")).to_have_count(1)
    page.keyboard.press("Escape")


def test_jeton_d_une_tache(app):
    """La borne ■ d'une tâche prend un jeton d'arrêt ; un nombre y est refusé, avec un message clair."""
    srv, page = app
    new_project(page, "Jeton")
    place(page, "Afficher", 240, 120)                            # n1
    page.locator('.node[data-id="n1"]').click(button="right")
    wrap_in(page, "Une tâche")                                   # n2
    expect(page.locator('.node[data-id="n2"] .term.token')).to_have_count(1)
    place(page, "Constante entière", 40, 60)                     # n3
    drag(page, center_of(page, "n3", "out"), spot(page, "n2", "token"))
    expect(page.locator(".wire.broken")).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text(
        "Types incompatibles sur le jeton d'arrêt de la tâche : attendu un jeton d'arrêt (« Obtenir un jeton d'arrêt »), reçu entier (I32).")
    page.locator(".dock-tabs button", has_text="Console").click()


def center_of(page, node, name):
    return center(pin(page, node, name))


def test_un_programme_qui_se_synchronise(app):
    """Le producteur et le consommateur : il s'exécute depuis l'éditeur, et la fiche de la tâche nomme son jeton d'arrêt,
    ce qu'il fait derrière un « ? »."""
    srv, page = app
    prepared(srv, page, "Synchro", {"Main": producteur_consommateur()})
    expect_no_error(page)
    assert program_lines(run(page)) == ["somme = 45"]
    select_structure(page, "c1")
    jeton = page.locator("#inspector .insp-pin", has=page.locator(".pin-name", has_text="Jeton d'arrêt"))
    expect(jeton.locator(".pin-name")).to_have_text("Jeton d'arrêt")
    expect(jeton).to_have_attribute("title", re.compile("^Jeton d'arrêt : « Demander l'arrêt » arrête la tâche"))
    page.locator("#inspector .sec", has=page.locator(".sec-title", has_text="Bord gauche")).locator(".sec-head .ask").click()
    expect(page.locator(".ask-bubble")).to_contain_text("Jeton d'arrêt : « Demander l'arrêt » arrête la tâche ; non câblé, elle s'arrête avec la tâche qui la lance")
    page.keyboard.press("Escape")
    aide(page, "taches", "La borne ■ prend un jeton d'arrêt")


def test_section_garde_le_compteur(app):
    """Deux tâches qui incrémentent un compteur dans une section exclusive : pas d'avertissement."""
    srv, page = app
    prepared(srv, page, "Compteur", {"Main": compteur_exclusif(n=500)})
    expect_no_error(page)
    expect(page.locator(".cart-cell .cart-val", has_text="avertissement")).to_have_count(0)
    assert program_lines(run(page)) == ["total = 1000"]


def test_types_de_reference(app):
    """Sur la page des globales, une file d'attente choisit le type de ses éléments ; elle ne peut pas être
    une constante. Dans l'inspecteur d'une variable, de même."""
    srv, page = app
    new_project(page, "Types")
    open_globals(page, "Types")
    g1 = add_global(page, "mesures", "queue")
    expect_globals(srv, "Types", [{"id": "g1", "name": "mesures", "type": "queue<f64>"}])
    expect(gfield(page, "item", g1)).to_have_value("f64")
    expect(gfield(page, "const", g1)).to_have_count(0)
    gfield(page, "item", g1).select_option("string")
    expect_globals(srv, "Types", [{"id": "g1", "name": "mesures", "type": "queue<string>"}])
    gfield(page, "item-shape", g1).select_option("1")
    expect_globals(srv, "Types", [{"id": "g1", "name": "mesures", "type": "queue<string[]>"}])
    gfield(page, "type", g1).select_option("notifier")
    expect_globals(srv, "Types", [{"id": "g1", "name": "mesures", "type": "notifier<string[]>"}])
    gfield(page, "type", g1).select_option("mutex")
    expect_globals(srv, "Types", [{"id": "g1", "name": "mesures", "type": "mutex"}])
    expect(gfield(page, "item", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Mutex mesures;")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_variable_de_reference(app):
    """Dans les propriétés d'une variable, une file d'attente choisit le type de ses éléments ; sa valeur
    initiale n'en est pas une : elle part non créée."""
    srv, page = app
    nodes = [node("n1", "sync.queue_obtain", 40, 40), const("n2", "string", "", 0, 40), wr("n3", "v1", 260, 40), rd("n4", "v1", 40, 160),
             node("n5", "sync.queue_status", 200, 150)]
    wires = [wire_(1, ("n2", "out"), ("n1", "element")), wire_(2, ("n1", "out"), ("n3", "in")), wire_(3, ("n4", "out"), ("n5", "queue"))]
    prepared(srv, page, "Variable", {"Main": (nodes, wires, [var("v1", "canal", "queue<string>")])})
    expect_no_error(page)
    select(page, "n4")
    expect(inspector(page, "dataType")).to_have_value("queue")
    expect(inspector(page, "itemType")).to_have_value("string")
    expect(inspector(page, "itemShape")).to_have_value("0")
    expect(page.locator("#inspector")).to_contain_text("file non créée")
    inspector(page, "itemShape").select_option("1")
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "queue<string[]>", vi["variables"]
    # La file obtenue est de chaînes : écrire dans une file de tableaux de chaînes est une erreur de type.
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "itemShape").select_option("0")
    expect_no_error(page)
