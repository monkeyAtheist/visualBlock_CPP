"""Agrandir une structure (0.23) : seul ce qu'elle viendrait recouvrir s'écarte, juste assez pour garder
un pas de grille d'écart, et pousse de même ce qui est sur son propre chemin ; le reste ne bouge plus.
Jusqu'à la 0.22, tout ce qui se trouvait à droite ou au-dessous s'écartait d'autant, même au loin.
Aussi : « Placer dans › Une désactivation ».

    python3 -m pytest tests/test_ui_agrandir.py
"""
import re

from playwright.sync_api import expect

from test_core import wire
from test_structures import struct
from test_ui import app, box_of, browser, run, saved_vi, wrap_in  # noqa: F401
from test_ui_execution import frame_menu, program_lines
from test_ui_extraction import prepared
from test_ui_structures import drag, expect_no_error, save
from test_variables import const, show


def places(srv, name):
    return {n["id"]: n for n in saved_vi(srv, name, "Main")["diagram"]["nodes"]}


def corner(page, nid):
    hit = box_of(page.locator(f'.node[data-id="{nid}"] > .resize .hit'))
    return [hit["x"] + hit["width"] / 2, hit["y"] + hit["height"] / 2]


def test_agrandir_n_ecarte_que_ce_qui_serait_recouvert(app):
    srv, page = app
    main = ([struct("d", "disable", 40, 40, 280, 140, frames=[([], []), ([], [])]),
             struct("f", "for", 40, 260, 200, 140, frames=[([], [])]),       # au-dessous, à 80 px
             const("k", "i32", 3, 60, 460),                                  # sous la boucle
             show("s", 380, 60),                                             # à droite, à 60 px
             show("s3", 800, 60),                                            # loin à droite
             show("s2", 380, 460),                                           # en diagonale, au loin
             const("far", "i32", 1, 700, 320)],
            [])
    prepared(srv, page, "Agrandir", {"Main": main})
    before = places(srv, "Agrandir")

    # Un aller-retour dans le même geste : ce qui s'était écarté revient à sa place.
    a = corner(page, "d")
    page.mouse.move(*a)
    page.mouse.down()
    page.mouse.move(a[0] + 60, a[1] + 50, steps=4)
    page.mouse.move(a[0] + 130, a[1] + 110, steps=4)
    page.mouse.move(a[0], a[1], steps=6)
    page.mouse.up()
    save(page)
    back = places(srv, "Agrandir")
    assert all((back[i]["x"], back[i]["y"]) == (before[i]["x"], before[i]["y"]) for i in before)

    # Agrandie de plus de 60 px vers la droite et de plus de 80 px vers le bas.
    a = corner(page, "d")
    drag(page, a, [a[0] + 130, a[1] + 110])
    save(page)
    after = places(srv, "Agrandir")
    d = after["d"]
    right, bottom = d["x"] + d["w"], d["y"] + d["h"]
    assert right > 380 and bottom > 260
    # Ce qu'elle aurait recouvert a glissé juste assez pour garder 10 px d'écart.
    assert (after["s"]["x"], after["s"]["y"]) == (right + 10, 60)
    assert (after["f"]["x"], after["f"]["y"]) == (40, bottom + 10)
    # Le reste n'a pas bougé : la constante sous la boucle, le bloc loin à droite, ceux d'en diagonale.
    for i in ("k", "s3", "s2", "far"):
        assert (after[i]["x"], after[i]["y"]) == (before[i]["x"], before[i]["y"]), i

    # Vers le bas seulement, assez pour atteindre la constante : la boucle la pousse à son tour. Le bloc
    # du bas, désormais dans la largeur de la structure, glisse aussi ; ce qui est à sa droite demeure.
    a = corner(page, "d")
    drag(page, a, [a[0], a[1] + 200])
    save(page)
    pushed = places(srv, "Agrandir")
    bottom = pushed["d"]["y"] + pushed["d"]["h"]
    assert bottom > 460 and pushed["d"]["w"] == d["w"]
    assert pushed["f"]["y"] == bottom + 10
    assert pushed["k"]["y"] == pushed["f"]["y"] + pushed["f"]["h"] + 10 and pushed["k"]["x"] == 60
    assert (pushed["s2"]["x"], pushed["s2"]["y"]) == (380, bottom + 10)
    for i in ("s", "s3", "far"):
        assert (pushed[i]["x"], pushed[i]["y"]) == (after[i]["x"], after[i]["y"]), i


def test_un_cadre_ajoute_n_ecarte_que_son_chemin(app):
    """Une séquence à plat s'élargit d'un cadre de 160 px : ce qui est à sa hauteur glisse, ce qui est
    au-dessous ou loin reste à sa place."""
    srv, page = app
    main = ([struct("q", "sequence", 40, 40, 200, 140, frames=[([], [], {"w": 200})]),
             show("a", 300, 60), show("b", 300, 300), const("c", "i32", 1, 700, 60)],
            [])
    prepared(srv, page, "Cadre", {"Main": main})
    frame_menu(page, "q", 0, "Ajouter un cadre après")
    save(page)
    after = places(srv, "Cadre")
    assert after["q"]["w"] == 360
    assert (after["a"]["x"], after["a"]["y"]) == (40 + 360 + 10, 60)
    assert (after["b"]["x"], after["b"]["y"]) == (300, 300)
    assert (after["c"]["x"], after["c"]["y"]) == (700, 60)


def test_placer_dans_une_desactivation(app):
    srv, page = app
    main = ([const("c1", "string", "trace", 60, 60), show("o1", 200, 60),
             const("c2", "string", "fin", 60, 260), show("o2", 200, 260)],
            [wire(1, ("c1", "out"), ("o1", "x")), wire(2, ("c2", "out"), ("o2", "x"))])
    prepared(srv, page, "Placer", {"Main": main})
    assert program_lines(run(page)) == ["trace", "fin"]
    page.locator('.node[data-id="c1"]').click()
    page.locator('.node[data-id="o1"]').click(modifiers=["Shift"])
    expect(page.locator(".node.selected")).to_have_count(2)
    page.locator('.node[data-id="o1"]').click(button="right")
    wrap_in(page, "Une désactivation")
    structure = page.locator(".node.s-disable")
    expect(structure).to_have_count(1)
    expect(structure).to_have_class(re.compile(r"\bidle\b"))
    expect(structure.locator('.node[data-id="o1"]')).to_have_count(1)
    expect_no_error(page)
    assert program_lines(run(page)) == ["fin"]
