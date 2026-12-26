"""Tâches dans l'éditeur (0.29) : poser une tâche depuis la palette, y placer une sélection, l'exécuter ;
ce que l'inspecteur dit d'une tâche, et d'une variable que des tâches se partagent.

    python3 -m pytest tests/test_ui_taches.py
"""
from playwright.sync_api import expect

from test_ui import aide, app, browser, new_project, place, run, saved_vi, wire, wrap_in  # noqa: F401
from test_ui_execution import program_lines, select_structure, structure
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save, set_value
from test_ui_time_errors import frame_of, types
from test_taches import drapeau


def test_placer_une_selection_dans_une_tache(app):
    """Clic droit sur une sélection, « Placer dans › Une tâche » : elle passe dans la tâche, ses fils
    suivent par des tunnels, et le programme s'exécute comme avant."""
    srv, page = app
    new_project(page, "Taches")
    place(page, "Constante chaîne", 60, 100)             # n1
    set_value(page, "n1", "en même temps")
    place(page, "Afficher", 240, 90)                     # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une tâche")                           # n3
    expect(page.locator('.node[data-id="n3"].s-task')).to_have_count(1)
    expect(page.locator('.node[data-id="n3"] > .task-rail')).to_have_count(1)    # deux traits à gauche
    expect(page.locator('.node[data-id="n3"] > .legend .nt-legend').first).to_have_text("Tâche")
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Taches", "Main")
    assert vi["format"] == 19
    assert types(frame_of(vi, "n3", 0)) == ["console.print"] and [t["kind"] for t in structure(vi, "n3")["tunnels"]] == ["in"]
    assert program_lines(run(page)) == ["en même temps"]

    # Ses propriétés disent quand elle part, quand on l'attend, et ce qu'elle partage.
    select_structure(page, "n3")
    inspector = page.locator("#inspector")
    expect(inspector).to_contain_text("Exécute son contenu dans un fil à lui")
    aide(page, "taches", "au plus tard à la fin du cadre qui la contient")

    # Le menu de la structure la retire en gardant son contenu.
    page.locator('.node[data-id="n3"] > .legend .nt-legend').first.click(button="right")
    expect(page.locator(".menu-item", has_text="Retirer la tâche, garder son contenu")).to_have_count(1)
    page.keyboard.press("Escape")


def test_poser_une_tache_depuis_la_palette(app):
    srv, page = app
    new_project(page, "Palette")
    page.locator("#palette-search").fill("parallèle")                 # un mot-clé de la tâche
    expect(page.locator(".pal-item", has_text="Tâche")).to_have_count(1)
    page.locator("#palette-search").fill("")
    place(page, "Tâche", 120, 80)                                     # n1
    expect(page.locator('.node[data-id="n1"].s-task')).to_have_count(1)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Palette", "Main")
    assert vi["format"] == 19 and vi["diagram"]["nodes"][0]["type"] == "task" and len(vi["diagram"]["nodes"][0]["frames"]) == 1


def test_une_variable_partagee_le_dit(app):
    """« arrêt » est lue par la tâche et écrite par le VI : son inspecteur dit qu'elle passe par un verrou,
    et le programme s'arrête."""
    srv, page = app
    prepared(srv, page, "Drapeau", {"Main": drapeau()})
    expect_no_error(page)
    lines = program_lines(run(page))
    assert len(lines) == 1 and lines[0].startswith("tours = "), lines
    page.locator('.node[data-id="n9"]').click()
    expect(page.locator('#inspector [data-key="var-shared"]')).to_have_text("Partagée entre des tâches : sous verrou.")
    page.locator('.node[data-id="n10"]').click()                     # « tours » : le VI seul l'écrit
    expect(page.locator('#inspector [data-key="var-shared"]')).to_have_count(0)
