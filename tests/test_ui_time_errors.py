"""Tests de la boucle cadencée et de la gestion d'erreur dans l'éditeur (Playwright + Chromium).

    python3 -m pytest tests/test_ui_time_errors.py
"""
import re

from playwright.sync_api import expect

from test_ui import app, box_of, browser, center, choose, new_project, pin, place, run, saved_vi, wire, wrap_in  # noqa: F401
from test_ui_execution import errors_tab, program_lines, put, select_structure, shown_frame, structure, visible_nodes
from test_ui_structures import drag, expect_no_error, save, set_value, spot


def right_click(page, point):
    page.mouse.click(*point, button="right")
    page.wait_for_timeout(80)


def run_to_end(page):
    """Comme run, pour un programme qui s'arrête sur une erreur. La ligne « Erreur … » qu'il écrit suffit
    à run pour rendre la main : on attend ici la ligne de fin, qui peut arriver un instant plus tard."""
    run(page)
    expect(page.locator("#console-out .c-line:not([data-old])", has_text="Programme terminé")).to_have_count(1)
    return page.locator("#console-out").inner_text()


def frame_of(vi, node, k):
    return structure(vi, node)["frames"][k]


def types(frame):
    return sorted(n["type"] for n in frame["nodes"])


# --- boucle cadencée --------------------------------------------------------------------------

def test_boucle_cadencee_a_la_souris(app):
    """La boucle se trouve dans la palette sous son nom comme sous « timer ». Ses bornes se câblent à
    l'intérieur ; un fil venu du dehors y entre par un tunnel ; une constante se crée depuis une borne."""
    srv, page = app
    new_project(page, "Cadence")
    page.locator("#palette-search").fill("timer")
    expect(page.locator(".pal-item .pal-name")).to_have_text(["Boucle cadencée"])
    place(page, "Constante numérique", 60, 110)          # n1, hors de la boucle
    set_value(page, "n1", "20")
    place(page, "Boucle cadencée", 180, 60)              # n2
    # Sans période, la boucle ne sait pas à quelle cadence tourner : c'est sa seule borne obligatoire.
    expect(errors_tab(page)).to_have_text(["La période de la boucle cadencée n'est pas câblée : reliez-y une durée en millisecondes."])
    drag(page, center(pin(page, "n1", "out")), spot(page, "n2", "period", "inner"))
    expect_no_error(page)

    right_click(page, spot(page, "n2", "count", "inner"))
    choose(page, "Créer une constante")                  # n3, un entier
    set_value(page, "n3", "3")
    put(page, "Afficher", "n2", 0, 90, 40)               # n4
    drag(page, spot(page, "n2", "i", "inner"), center(pin(page, "n4", "x")))
    expect_no_error(page)
    assert program_lines(run(page)) == ["0", "1", "2"]

    save(page)
    vi = saved_vi(srv, "Cadence", "Main")
    assert vi["format"] == 7
    loop = structure(vi, "n2")
    assert loop["type"] == "timed" and len(loop["frames"]) == 1
    assert [(t["kind"], t.get("mode")) for t in loop["tunnels"]] == [("in", None)]   # le fil venu du dehors
    wires = {(tuple(w["from"]), tuple(w["to"])) for w in loop["frames"][0]["wires"]}
    assert wires == {(("n2", "t1"), ("n2", "period")), (("n3", "out"), ("n2", "count")), (("n2", "i"), ("n4", "x"))}
    assert types(loop["frames"][0]) == ["console.print", "const.i32"]

    # Ses propriétés nomment chaque borne, et disent au survol ce qu'elle est ; c'est une boucle : elle accepte un registre à
    # décalage.
    select_structure(page, "n2")
    panel = page.locator("#inspector")
    for borne, dit in (("Période", "Période : durée d'un tour, en millisecondes"), ("Remise à zéro", "Remise à zéro : vrai à la fin d'un tour")):
        ligne = panel.locator(".insp-pin", has=page.locator(".pin-name").get_by_text(borne, exact=True))
        expect(ligne).to_have_attribute("title", re.compile("^" + dit))
    panel.get_by_role("button", name="Ajouter un registre à décalage").click()
    expect(page.locator('.node[data-id="n2"] > .term.shift')).to_have_count(2)
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n2"] > .term.shift')).to_have_count(0)

    # Ses colonnes de bornes fixent sa hauteur minimale : le coin de redimensionnement s'y arrête.
    handle = center(page.locator('.node[data-id="n2"] > .resize'))
    drag(page, handle, [handle[0], handle[1] - 300])
    frame = box_of(page.locator('.node[data-id="n2"] > .frame'))
    assert 138 <= frame["height"] <= 146, frame


def test_arreter_et_remettre_a_zero(app):
    """Sans N, la boucle tourne jusqu'à sa condition d'arrêt. Une borne booléenne refuse un nombre."""
    srv, page = app
    new_project(page, "Arret")
    place(page, "Boucle cadencée", 60, 40)               # n1
    right_click(page, spot(page, "n1", "period", "inner"))
    choose(page, "Créer une constante")                  # n2 : 0 ms, la boucle n'attend pas
    put(page, "Supérieur ou égal ?", "n1", 0, 70, 30)    # n3
    put(page, "Constante entière", "n1", 0, 20, 70)      # n4
    set_value(page, "n4", "4")
    put(page, "Afficher", "n1", 0, 70, 90)               # n5
    drag(page, spot(page, "n1", "i", "inner"), center(pin(page, "n3", "x")))
    wire(page, ("n4", "out"), ("n3", "y"))
    drag(page, spot(page, "n1", "i", "inner"), center(pin(page, "n5", "x")))
    drag(page, center(pin(page, "n3", "out")), spot(page, "n1", "stop", "inner"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["0", "1", "2", "3", "4"]

    # La remise à zéro attend un booléen : un entier y est refusé, et le dit.
    drag(page, center(pin(page, "n4", "out")), spot(page, "n1", "reset", "inner"))
    expect(errors_tab(page)).to_have_text(["Types incompatibles sur la remise à zéro de la boucle cadencée : attendu booléen, reçu entier (I32)."])
    page.keyboard.press("Control+z")
    expect_no_error(page)


# --- gestion d'erreur -------------------------------------------------------------------------

def test_gestion_d_erreur_a_la_souris(app):
    """Trois cadres, un seul visible. L'erreur levée dans « Essayer » s'attrape dans « En cas d'erreur »,
    dont les bornes donnent le code et le message ; ce cadre vidé, elle n'est plus attrapée."""
    srv, page = app
    new_project(page, "Essai")
    page.locator("#palette-search").fill("catch")
    expect(page.locator(".pal-item .pal-name")).to_have_text(["Gestion d'erreur"])
    page.locator("#palette-search").fill("throw")
    expect(page.locator(".pal-item .pal-name")).to_have_text(["Lever une erreur", "Lever une erreur si"])
    place(page, "Gestion d'erreur", 60, 40)              # n1
    expect(shown_frame(page, "n1")).to_have_text("Essayer")
    put(page, "Lever une erreur", "n1", 0, 110, 40)      # n2
    right_click(page, center(pin(page, "n2", "message")))
    choose(page, "Créer une constante")                  # n3
    set_value(page, "n3", "capteur muet")
    right_click(page, center(pin(page, "n2", "code")))
    choose(page, "Créer une constante")                  # n4
    set_value(page, "n4", "12")

    # Les bornes du code, du message et « relancer » n'existent que dans le cadre « En cas d'erreur ».
    assert page.locator('.pin[data-node="n1"][data-pin="message"]').count() == 0
    page.locator('.node[data-id="n1"] .frame-switch').click()
    expect(shown_frame(page, "n1")).to_have_text("En cas d'erreur")
    assert visible_nodes(page) == ["n1"]
    put(page, "Afficher", "n1", 0, 120, 30)              # n5
    put(page, "Afficher", "n1", 0, 120, 80)              # n6
    drag(page, spot(page, "n1", "code", "inner"), center(pin(page, "n5", "x")))
    drag(page, spot(page, "n1", "message", "inner"), center(pin(page, "n6", "x")))
    page.locator('.node[data-id="n1"] .frame-switch').click()
    expect(shown_frame(page, "n1")).to_have_text("Dans tous les cas")
    assert page.locator('.pin[data-node="n1"][data-pin="rethrow"]').count() == 0
    put(page, "Afficher", "n1", 0, 200, 40)              # n7
    put(page, "Constante chaîne", "n1", 0, 30, 50)       # n8
    set_value(page, "n8", "alimentation coupée")
    wire(page, ("n8", "out"), ("n7", "x"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["12", "capteur muet", "alimentation coupée"]

    save(page)
    vi = saved_vi(srv, "Essai", "Main")
    assert vi["format"] == 7 and len(structure(vi, "n1")["frames"]) == 3
    assert types(frame_of(vi, "n1", 0)) == ["const.i32", "const.string", "err.raise"]
    assert types(frame_of(vi, "n1", 1)) == ["console.print", "console.print"]
    assert {(tuple(w["from"]), tuple(w["to"])) for w in frame_of(vi, "n1", 1)["wires"]} == {(("n1", "code"), ("n5", "x")), (("n1", "message"), ("n6", "x"))}

    # Relancer : l'erreur reprend son chemin après les deux cadres. Rien d'autre ne l'attrape : le programme s'arrête.
    select_structure(page, "n1")
    page.locator("#inspector select[data-key=shown]").select_option("1")
    expect(page.locator("#inspector")).to_contain_text("L'erreur est attrapée")
    right_click(page, spot(page, "n1", "rethrow", "inner"))
    choose(page, "Créer une constante")                  # n9, Faux : rien ne change
    assert program_lines(run(page)) == ["12", "capteur muet", "alimentation coupée"]
    page.locator('.node[data-id="n9"]').dblclick()       # Vrai
    # Le double-clic agit juste après le clic qui le déclenche : on attend de le voir avant de lancer.
    expect(page.locator('.node[data-id="n9"]')).to_contain_text("VRAI")
    out = run_to_end(page)
    assert program_lines(out)[:3] == ["12", "capteur muet", "alimentation coupée"]
    assert "Erreur 12 : capteur muet (VI « Main », bloc n2)" in out and "code 1" in out

    # Le cadre vidé de son contenu n'attrape plus rien, et les propriétés le disent.
    page.keyboard.press("Control+a")
    page.keyboard.press("Delete")
    select_structure(page, "n1")
    expect(page.locator("#inspector")).to_contain_text("Le cadre « En cas d'erreur » est vide : l'erreur n'est pas attrapée.")
    out = run_to_end(page)
    assert program_lines(out)[0] == "alimentation coupée" and "Erreur 12 : capteur muet" in out


def test_tunnel_de_sortie_d_une_gestion_d_erreur(app):
    """Une valeur sort de « Essayer » par un tunnel. Dès que « En cas d'erreur » attrape, il doit donner
    la sienne aussi ; « Dans tous les cas » n'en donne pas."""
    srv, page = app
    new_project(page, "Tunnel")
    place(page, "Gestion d'erreur", 60, 40)              # n1
    put(page, "Constante numérique", "n1", 0, 40, 50)    # n2
    set_value(page, "n2", "4,5")
    place(page, "Afficher", 420, 70)                     # n3, dehors
    wire(page, ("n2", "out"), ("n3", "x"))               # traverse le bord droit : tunnel de sortie
    expect_no_error(page)
    assert program_lines(run(page)) == ["4.5"]

    page.locator('.node[data-id="n1"] .frame-switch').click()
    put(page, "Constante numérique", "n1", 0, 40, 100)   # n4 : le cadre a un contenu, il attrape
    expect(errors_tab(page)).to_have_text([
        "Un tunnel de sortie de la gestion d'erreur doit être câblé aussi dans le cadre « En cas d'erreur » : c'est la valeur "
        "qu'il donne quand une erreur est attrapée."])
    drag(page, center(pin(page, "n4", "out")), spot(page, "n1", "t1", "inner"))
    expect_no_error(page)

    page.locator('.node[data-id="n1"] .frame-switch').click()
    put(page, "Constante numérique", "n1", 0, 40, 100)   # n5, dans « Dans tous les cas »
    drag(page, center(pin(page, "n5", "out")), spot(page, "n1", "t1", "inner"))
    expect(errors_tab(page)).to_contain_text(["ne se câble pas dans le cadre « Dans tous les cas »"])
    page.keyboard.press("Control+z")
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Tunnel", "Main")
    assert [len(frame_of(vi, "n1", k)["wires"]) for k in range(3)] == [1, 1, 0]


def test_entourer_d_une_gestion_d_erreur_ou_d_une_boucle_cadencee(app):
    """Clic droit sur une sélection : elle passe dans le cadre « Essayer » d'une gestion d'erreur, ou
    dans une boucle cadencée, et ses fils suivent par des tunnels."""
    srv, page = app
    new_project(page, "Entourer")
    place(page, "Constante chaîne", 60, 100)             # n1
    set_value(page, "n1", "mesure")
    place(page, "Afficher", 240, 90)                     # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une gestion d'erreur")     # n3
    expect(shown_frame(page, "n3")).to_have_text("Essayer")
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Entourer", "Main")
    assert types(frame_of(vi, "n3", 0)) == ["console.print"] and [t["kind"] for t in structure(vi, "n3")["tunnels"]] == ["in"]
    assert program_lines(run(page)) == ["mesure"]

    page.keyboard.press("Control+z")
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une boucle cadencée")      # n3 de nouveau
    expect(page.locator('.node[data-id="n3"].s-timed')).to_have_count(1)
    # La boucle a pris la place qu'il faut à ses colonnes de bornes : le bloc ne les recouvre pas.
    block = box_of(page.locator('.node[data-id="n2"]'))
    for name in ("period", "count", "reset", "stop"):
        x, y = spot(page, "n3", name, "inner")
        assert not (block["x"] - 4 <= x <= block["x"] + block["width"] + 4 and block["y"] - 4 <= y <= block["y"] + block["height"] + 4), name
    right_click(page, spot(page, "n3", "period", "inner"))
    choose(page, "Créer une constante")                  # n4
    right_click(page, spot(page, "n3", "count", "inner"))
    choose(page, "Créer une constante")                  # n5
    set_value(page, "n5", "2")
    expect_no_error(page)
    assert program_lines(run(page)) == ["mesure", "mesure"]
